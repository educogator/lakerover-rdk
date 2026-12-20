# bench.py - one safe bench test per peripheral. Run from the Thonny / mpremote REPL:
#     import bench; bench.a1_tower()
# Every test that drives something returns it to OFF/neutral when done or on Ctrl-C.
# Remove propellers and keep ESCs out of water for A9.
import time
from machine import Pin, PWM, I2C
import config as cfg
import hw


def a1_tower():
    """Cycle tower lamps and buzzer. Confirms ULN2003 polarity (cfg.TOWER_ACTIVE_HIGH)."""
    t = hw.Tower()
    bz = PWM(Pin(cfg.PIN_BUZZER))
    try:
        for c in ('R', 'A', 'G', 'R'):
            t.set(c)
            print('lamp', c, '- which colour lit? (if wrong or inverted, change TOWER_ACTIVE_HIGH / wiring)')
            time.sleep(2)
        bz.freq(2000)
        bz.duty_u16(20000)
        time.sleep_ms(300)
    finally:
        bz.duty_u16(0)
        t.set('R')


def a2_ds18b20():
    """Print ROM ids and temperatures. Warm one probe in your hand to identify it,
    then add its ROM to cfg.DS18_ROMS."""
    import onewire
    import ds18x20
    ds = ds18x20.DS18X20(onewire.OneWire(Pin(cfg.PIN_ONEWIRE)))
    roms = ds.scan()
    print('found', len(roms), 'probe(s)  (expect 4)')
    for _ in range(5):
        ds.convert_temp()
        time.sleep_ms(800)
        for r in roms:
            print(hw.Probes.rom_hex(r), '%.2f C' % ds.read_temp(r))
        print('--')


def a3_sht31():
    i2c = hw.make_i2c()
    print('i2c scan', [hex(a) for a in i2c.scan()], '(expect 0x44)')
    s = hw.Sht31(i2c)
    t0 = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t0) < 5000:
        s.poll(time.ticks_ms())
        if s.rh is not None:
            print('T %.1f C  RH %.1f %%' % (s.t, s.rh))
            time.sleep_ms(500)
        time.sleep_ms(30)


def a4_analog(seconds=20):
    """Print raw ADC pin volts for battery V, battery I and pH.
    Compare GP26 with a multimeter on the battery to get VBAT_GAIN = battery_V / pin_V.
    pH: dip in buffer 4.00 -> note pin V (PH_V_AT_4), buffer 7.00 -> PH_V_AT_7."""
    a = hw.Analog()
    t0 = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t0) < seconds * 1000:
        print('GP26 %.3f V   GP27 %.3f V   GP28 %.3f V' %
              (a.v.volts(), a.i.volts(), a.ph.volts()))
        time.sleep_ms(500)


def a5_rc(seconds=30):
    """Print RC pulse widths (us). Centre sticks ~1500, range ~1000-2000."""
    chans = {'throttle GP5': hw.PulseIn(cfg.PIN_RC_THROTTLE),
             'steer GP4': hw.PulseIn(cfg.PIN_RC_STEER),
             'mode GP15': hw.PulseIn(cfg.PIN_RC_MODE)}
    t0 = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t0) < seconds * 1000:
        print('  '.join('%s=%s' % (k, v.width) for k, v in chans.items()))
        time.sleep_ms(300)


def a5b_rc_pct(seconds=20):
    """Calibrated RC as the firmware sees it: thr% (+ = forward), str% (+ = right)."""
    t = hw.PulseIn(cfg.PIN_RC_THROTTLE)
    s = hw.PulseIn(cfg.PIN_RC_STEER)
    t0 = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t0) < seconds * 1000:
        thr = hw.pulse_to_pct(t.filtered(), cfg.RC_THR_CENTER_US, cfg.RC_THR_DEADBAND_US, None, cfg.RC_THR_REVERSE)
        st = hw.pulse_to_pct(s.filtered(), cfg.RC_STR_CENTER_US, cfg.RC_STR_DEADBAND_US, cfg.RC_STR_SPAN_US, cfg.RC_STR_REVERSE)
        print('thr %4d %%   str %4d %%' % (thr, st))
        time.sleep_ms(300)


def a6_estop(seconds=30):
    """Press / release the e-stop. Expect: closed=0 (normal), open=1 (STOP). Unplug a wire: also 1."""
    p = Pin(cfg.PIN_ESTOP, Pin.IN, Pin.PULL_UP)
    last = None
    t0 = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t0) < seconds * 1000:
        v = p.value()
        if v != last:
            print('GP7 =', v, '-> STOP' if v else '-> normal')
            last = v
        time.sleep_ms(20)


def a7_pump_fan():
    """Pump 3 s (put the hose in a bucket first!) and fan 50 % then 100 %."""
    pump = hw.Pump()
    fan = hw.Fan()
    try:
        print('fan 50 %')
        fan.set(50)
        time.sleep(3)
        print('fan 100 %')
        fan.set(100)
        time.sleep(3)
        fan.set(0)
        print('pump 3 s')
        pump.start(time.ticks_ms(), 3)
        t0 = time.ticks_ms()
        while pump.running and time.ticks_diff(time.ticks_ms(), t0) < 5000:
            pump.poll(time.ticks_ms())
            time.sleep_ms(50)
    finally:
        pump.stop()
        fan.set(0)


def a8_reel(direction='D', seconds=3):
    """Run the reel motor briefly. 'D' = deploy direction. Watch the drum; stop with Ctrl-C.
    If the hose goes the wrong way, flip cfg.REEL_DEPLOY_DIR."""
    r = hw.Reel()
    try:
        ok, why = r.command(time.ticks_ms(), direction)
        print('command', direction, ok, why)
        t0 = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), t0) < seconds * 1000:
            ev = r.poll(time.ticks_ms())
            if ev:
                print(ev)
                break
            time.sleep_ms(20)
    finally:
        r.stop('STOP')
        print('reel stopped, status', r.status)


def a9_esc(seconds=4, pct=10):
    """ESC check with PROPELLERS REMOVED. Neutral 3 s (arming), then +pct, neutral, -pct.
    Confirms arming and bidirectional behaviour (cfg.ESC_BIDIRECTIONAL)."""
    l = hw.Esc(cfg.PIN_ESC_L)
    r = hw.Esc(cfg.PIN_ESC_R)
    try:
        print('neutral (arming) 3 s')
        time.sleep(3)
        for v in (pct, 0, -pct, 0):
            print('thrust', v, '%')
            l.set(v)
            r.set(v)
            time.sleep(seconds / 2)
    finally:
        l.set(0)
        r.set(0)
        print('neutral')
