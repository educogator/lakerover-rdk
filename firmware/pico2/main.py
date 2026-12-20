# main.py - LakeRover Pico 2 firmware main loop (MicroPython).
# Copy this folder to the Pico (Thonny / mpremote). main.py runs on boot.
import time
from machine import Pin, UART, WDT, reset_cause, WDT_RESET

import config as cfg
import proto
import hw
from controller import Controller, Inputs, fan_duty


def log(*a):
    print('[lr]', *a)


def main():
    # --- safe outputs first (before anything can fail) ---
    tower = hw.Tower()
    esc_l = hw.Esc(cfg.PIN_ESC_L)
    esc_r = hw.Esc(cfg.PIN_ESC_R)
    pump = hw.Pump()
    reel = hw.Reel()
    fan = hw.Fan()

    wdt_reset = (reset_cause() == WDT_RESET)
    wdt = WDT(timeout=cfg.WDT_TIMEOUT_MS)

    uart = UART(cfg.UART_ID, baudrate=cfg.UART_BAUD, tx=Pin(cfg.PIN_UART_TX),
                rx=Pin(cfg.PIN_UART_RX), timeout=0)
    parser = proto.LineParser()

    estop = Pin(cfg.PIN_ESTOP, Pin.IN, Pin.PULL_UP)          # LOW = closed = normal
    btn = Pin(cfg.PIN_BTN_RESET, Pin.IN, Pin.PULL_UP)        # LOW = pressed (VERIFY)
    rc_thr = hw.PulseIn(cfg.PIN_RC_THROTTLE)
    rc_str = hw.PulseIn(cfg.PIN_RC_STEER)
    rc_mode = hw.PulseIn(cfg.PIN_RC_MODE)

    analog = hw.Analog()
    flow = hw.Flow()
    probes = hw.Probes()
    try:
        sht = hw.Sht31(hw.make_i2c())
    except Exception:
        sht = None
    log('roms', [hw.Probes.rom_hex(r) for r in probes.roms])

    ctl = Controller()
    inp = Inputs()
    inp.wdt_reset = wdt_reset

    hb_t = None
    cmd_t = None
    seq = 0
    tlm_t = 0
    evt_t = 0
    btn_since = None
    estop_bad = 0
    fan_pct = 0
    pending_rst = False
    last_state = None

    def send(line):
        try:
            uart.write(line)
        except Exception:
            pass

    def ack(typ, ok, reason=''):
        send(proto.build('ACK', typ, 1 if ok else 0, reason) if reason else
             proto.build('ACK', typ, 1 if ok else 0))

    send(proto.build('EVT', 'BOOT', 'wdt' if wdt_reset else 'power'))

    while True:
        now = time.ticks_ms()

        # ---- serial in ----
        try:
            data = uart.read()
        except Exception:
            data = None
        for typ, f in parser.feed(data):
            try:
                if typ == 'HB':
                    hb_t = now
                elif typ == 'CMD' and len(f) == 2:
                    inp.cmd_thr = float(max(-100, min(100, int(f[0]))))
                    inp.cmd_str = float(max(-100, min(100, int(f[1]))))
                    cmd_t = now
                elif typ == 'REEL' and len(f) == 1:
                    if last_state == 'FAILSAFE':
                        ack('REEL', False, 'FAILSAFE')
                    else:
                        ok, why = reel.command(now, f[0])
                        ack('REEL', ok, why)
                elif typ == 'PUMP' and len(f) == 2:
                    if last_state == 'FAILSAFE':
                        ack('PUMP', False, 'FAILSAFE')
                    elif f[0] == '1':
                        pump.start(now, float(f[1]))
                        ack('PUMP', True)
                    else:
                        pump.stop()
                        ack('PUMP', True)
                elif typ == 'RST':
                    pending_rst = True
                elif typ == 'PING':
                    ack('PING', True)
            except (ValueError, IndexError):
                ack(typ, False, 'BAD_ARG')

        # ---- inputs ----
        raw_open = estop.value() == 1
        estop_bad = estop_bad + 1 if raw_open else 0
        inp.estop_open = estop_bad >= 3           # ~15 ms debounce; wire break reads as open
        inp.rc_age = rc_thr.age_ms()
        inp.rc_thr = hw.pulse_to_pct(rc_thr.filtered(), cfg.RC_THR_CENTER_US, cfg.RC_THR_DEADBAND_US, None, cfg.RC_THR_REVERSE)
        inp.rc_str = hw.pulse_to_pct(rc_str.filtered(), cfg.RC_STR_CENTER_US, cfg.RC_STR_DEADBAND_US, cfg.RC_STR_SPAN_US, cfg.RC_STR_REVERSE)
        mode_age = rc_mode.age_ms()
        inp.rc_mode_high = (mode_age is not None and mode_age <= cfg.RC_TIMEOUT_MS
                            and rc_mode.width is not None and rc_mode.width >= cfg.RC_MODE_HIGH_US)
        inp.hb_age = None if hb_t is None else time.ticks_diff(now, hb_t)
        inp.cmd_age = None if cmd_t is None else time.ticks_diff(now, cmd_t)

        # local reset button: hold 1 s
        if btn.value() == 0:
            if btn_since is None:
                btn_since = now
            elif time.ticks_diff(now, btn_since) >= 1000:
                pending_rst = True
                btn_since = None
        else:
            btn_since = None

        vb = analog.vbat()
        inp.vbat = vb
        sht_rh = sht.poll(now) if sht else None
        probes.poll(now)
        lpm = flow.poll(now)
        temps = dict(probes.values)
        if temps.get('tbox') is None and sht and sht.t is not None:
            temps['tbox'] = round(sht.t, 1)  # SHT31 stands in for box-air probe
        inp.temps = temps
        inp.rst_request = pending_rst

        # ---- state machine ----
        out = ctl.step(now, inp)
        last_state = out.state
        if pending_rst:
            if out.rst_result is not None:
                ack('RST', out.rst_result[0], out.rst_result[1])
            pending_rst = False

        # ---- outputs ----
        esc_l.set(out.thr_l)
        esc_r.set(out.thr_r)
        tower.set(out.tower)
        if not out.allow_reel and reel.status in ('MOVING_D', 'MOVING_U'):
            reel.stop('FAILSAFE')
        if not out.allow_pump and pump.running:
            pump.stop()
        ev = reel.poll(now)
        pump.poll(now)
        fan_pct = fan_duty(fan_pct, temps.get('tbox'), temps.get('thot'))
        if fan_pct != fan.duty:
            fan.set(fan_pct)

        # ---- events ----
        for code, detail in out.events:
            send(proto.build('EVT', code, detail))
        if ev:
            send(proto.build('EVT', ev[0], ev[1]))
        if out.state == 'FAILSAFE' and out.triggers and time.ticks_diff(now, evt_t) >= cfg.EVT_REPEAT_MS:
            evt_t = now
            for code, detail in out.triggers:
                send(proto.build('EVT', code, detail))

        # ---- telemetry ----
        if time.ticks_diff(now, tlm_t) >= cfg.TLM_PERIOD_MS:
            tlm_t = now
            seq = (seq + 1) & 0xFFFF
            send(proto.telemetry(
                seq, out.state, out.auth, vb, analog.ibat(), temps.get('twater'),
                temps.get('tbat'), temps.get('tbox'), temps.get('thot'), sht_rh,
                analog.ph_value(), lpm, out.tower, reel.status, inp.estop_open,
                out.thr_l, out.thr_r, inp.rc_age, inp.hb_age))

        wdt.feed()
        time.sleep_ms(cfg.LOOP_SLEEP_MS)


try:
    main()
except KeyboardInterrupt:
    # Thonny stop button: make sure everything is off
    import machine
    machine.reset()
