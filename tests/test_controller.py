import config as cfg
from controller import Controller, Inputs, mix, fan_duty


def run(ctl, inp, t0, t1, step=20):
    out = None
    t = t0
    while t <= t1:
        out = ctl.step(t, inp)
        t += step
    return out, t


def healthy():
    i = Inputs()
    i.rc_age = 20
    i.hb_age = 100
    i.cmd_age = 100
    return i


def to_manual(ctl, inp):
    out, t = run(ctl, inp, 0, cfg.BOOT_MS + 200)
    assert out.state == 'MANUAL'
    return t


def test_boot_then_manual_only_when_throttle_neutral():
    ctl = Controller()
    inp = healthy()
    inp.rc_thr = 50
    out, t = run(ctl, inp, 0, 3000)
    assert out.state == 'STANDBY'          # throttle not neutral -> stays STANDBY
    assert out.thr_l == 0 and out.tower == 'A'
    inp.rc_thr = 0
    out, t = run(ctl, inp, t, t + 100)
    assert out.state == 'MANUAL'


def test_estop_latches_failsafe_and_needs_reset():
    ctl = Controller()
    inp = healthy()
    t = to_manual(ctl, inp)
    inp.rc_thr = 40
    out, t = run(ctl, inp, t, t + 1000)
    assert out.thr_l > 0
    inp.estop_open = True
    out = ctl.step(t, inp)
    assert out.state == 'FAILSAFE' and out.thr_l == 0 and out.thr_r == 0
    assert out.tower == 'R' and ('ESTOP', 'open') in out.events
    assert not out.allow_reel
    inp.estop_open = False                   # release: still latched
    out, t = run(ctl, inp, t + 20, t + 500)
    assert out.state == 'FAILSAFE' and out.thr_l == 0
    inp.rst_request = True                   # throttle still high -> refused
    out = ctl.step(t, inp)
    assert out.rst_result == (False, 'THROTTLE_NOT_NEUTRAL') and out.state == 'FAILSAFE'
    inp.rc_thr = 0
    out = ctl.step(t + 20, inp)
    assert out.rst_result == (True, '') and out.state in ('STANDBY', 'MANUAL') and out.thr_l == 0


def test_reset_refused_while_trigger_active():
    ctl = Controller()
    inp = healthy()
    t = to_manual(ctl, inp)
    inp.estop_open = True
    ctl.step(t, inp)
    inp.rst_request = True
    out = ctl.step(t + 20, inp)
    assert out.rst_result == (False, 'ESTOP')


def test_rc_lost_in_manual():
    ctl = Controller()
    inp = healthy()
    t = to_manual(ctl, inp)
    inp.rc_age = cfg.RC_TIMEOUT_MS + 1
    out = ctl.step(t, inp)
    assert out.state == 'FAILSAFE'
    assert out.events[0][0] == 'RC_LOST'


def test_rc_never_seen_in_standby_is_not_failsafe():
    ctl = Controller()
    inp = Inputs()
    out, t = run(ctl, inp, 0, 5000)
    assert out.state == 'STANDBY'            # transmitter off at power-on is fine


def test_auto_requires_mode_switch_and_heartbeat_and_follows_cmd_with_cap_and_slew():
    ctl = Controller()
    inp = healthy()
    t = to_manual(ctl, inp)
    inp.cmd_thr = 100
    inp.cmd_str = 0
    out = ctl.step(t, inp)
    assert out.state == 'MANUAL'             # switch low: ignore X5
    inp.rc_mode_high = True
    inp.hb_age = None
    out = ctl.step(t + 20, inp)
    assert out.state == 'MANUAL'             # no heartbeat
    inp.hb_age = 100
    out = ctl.step(t + 40, inp)
    assert out.state == 'AUTO' and out.auth == 'X5' and out.tower == 'G'
    assert out.thr_l <= cfg.SLEW_PCT_PER_S * 0.02 + 1e-6   # slew-limited first step
    out, t = run(ctl, inp, t + 60, t + 3000)
    assert abs(out.thr_l - cfg.THRUST_CAP) < 1e-6 and abs(out.thr_r - cfg.THRUST_CAP) < 1e-6


def test_hb_lost_in_auto_is_failsafe_and_rc_can_take_over():
    ctl = Controller()
    inp = healthy()
    t = to_manual(ctl, inp)
    inp.rc_mode_high = True
    out, t = run(ctl, inp, t, t + 200)
    assert out.state == 'AUTO'
    inp.rc_mode_high = False                 # human flips switch back
    out = ctl.step(t, inp)
    assert out.state == 'MANUAL' and out.auth == 'RC'
    inp.rc_mode_high = True
    out, t = run(ctl, inp, t + 20, t + 200)
    assert out.state == 'AUTO'
    inp.hb_age = cfg.HB_TIMEOUT_MS + 1
    out = ctl.step(t, inp)
    assert out.state == 'FAILSAFE' and out.thr_l == 0
    assert out.events[0][0] == 'HB_LOST'


def test_stale_cmd_in_auto_goes_neutral_without_failsafe():
    ctl = Controller()
    inp = healthy()
    t = to_manual(ctl, inp)
    inp.rc_mode_high = True
    inp.cmd_thr = 50
    out, t = run(ctl, inp, t, t + 2000)
    assert out.thr_l > 0
    inp.cmd_age = cfg.CMD_TIMEOUT_MS + 1
    out, t = run(ctl, inp, t, t + 2000)
    assert out.state == 'AUTO' and out.thr_l == 0


def test_rc_lost_in_auto_is_failsafe():
    ctl = Controller()
    inp = healthy()
    t = to_manual(ctl, inp)
    inp.rc_mode_high = True
    out, t = run(ctl, inp, t, t + 200)
    assert out.state == 'AUTO'
    inp.rc_age = 2000
    out = ctl.step(t, inp)
    assert out.state == 'FAILSAFE'


def test_low_battery_debounced_and_unknown_voltage_ignored():
    ctl = Controller()
    inp = healthy()
    t = to_manual(ctl, inp)
    inp.vbat = None
    out, t = run(ctl, inp, t, t + 5000)
    assert out.state == 'MANUAL'
    inp.vbat = cfg.VBAT_MIN - 0.5
    out = ctl.step(t, inp)
    assert out.state == 'MANUAL'             # not yet debounced
    out, t = run(ctl, inp, t + 20, t + cfg.VBAT_DEBOUNCE_MS + 100)
    assert out.state == 'FAILSAFE'


def test_over_temperature():
    ctl = Controller()
    inp = healthy()
    t = to_manual(ctl, inp)
    inp.temps = {'tbat': cfg.TEMP_LIMITS['tbat'] + 1, 'tbox': None}
    out = ctl.step(t, inp)
    assert out.state == 'FAILSAFE' and out.events[0][0] == 'OVER_TEMP'


def test_wdt_reset_boots_into_failsafe():
    ctl = Controller()
    inp = healthy()
    inp.wdt_reset = True
    out = ctl.step(0, inp)
    assert out.state == 'FAILSAFE' and ('WDT_RESET', 'boot') in out.events


def test_mix_saturates_proportionally():
    assert mix(0, 0) == (0, 0)
    l, r = mix(100, 100)
    assert l == 100 and r == 0
    l, r = mix(80, 80)
    assert abs(l - 100) < 1e-9 and abs(r) < 1e-9


def test_fan_hysteresis():
    assert fan_duty(0, 30, 30) == 0
    assert fan_duty(0, cfg.FAN_50_ON_C, None) == 50
    assert fan_duty(50, cfg.FAN_50_ON_C - 1, None) == 50          # inside hysteresis
    assert fan_duty(50, cfg.FAN_50_ON_C - cfg.FAN_HYST_C - 1, None) == 0
    assert fan_duty(0, None, cfg.FAN_HOT_100_ON_C) == 100
    assert fan_duty(100, cfg.FAN_100_ON_C - 1, None) == 100
