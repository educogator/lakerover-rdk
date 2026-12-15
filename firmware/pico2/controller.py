# controller.py - hardware-free safety state machine (testable on a PC).
# Spec: docs/PICO_X5_PROTOCOL.md section 4.
import config as cfg


class Inputs:
    def __init__(self):
        self.estop_open = False
        self.rc_age = None        # ms since last valid RC throttle pulse (None = never)
        self.rc_thr = 0.0         # -100..100
        self.rc_str = 0.0
        self.rc_mode_high = False
        self.hb_age = None        # ms since last X5 heartbeat (None = never)
        self.cmd_thr = 0.0
        self.cmd_str = 0.0
        self.cmd_age = None
        self.vbat = None
        self.temps = {}           # name -> degC or None
        self.wdt_reset = False
        self.rst_request = False


class Outputs:
    def __init__(self):
        self.state = 'BOOT'
        self.auth = 'RC'
        self.thr_l = 0.0
        self.thr_r = 0.0
        self.tower = 'A'
        self.triggers = []        # list of (code, detail) currently active
        self.events = []          # list of (code, detail) NEW this step
        self.rst_result = None    # None, or (ok:bool, reason:str) when a reset was requested
        self.allow_reel = False
        self.allow_pump = False


def mix(thr, steer):
    l = thr + steer * cfg.STEER_MIX_GAIN
    r = thr - steer * cfg.STEER_MIX_GAIN
    m = max(abs(l), abs(r))
    if m > 100.0:
        l = l * 100.0 / m
        r = r * 100.0 / m
    return l, r


def clamp(v, lim):
    return max(-lim, min(lim, v))


class Controller:
    def __init__(self):
        self.state = 'BOOT'
        self.auth = 'RC'
        self._t0 = None
        self._last = None
        self._out_l = 0.0
        self._out_r = 0.0
        self._lowbat_since = None
        self._known = set()       # trigger codes already reported

    # ---- triggers --------------------------------------------------------
    def _triggers(self, now, inp):
        t = []
        if inp.estop_open:
            t.append(('ESTOP', 'open'))
        rc_ok = inp.rc_age is not None and inp.rc_age <= cfg.RC_TIMEOUT_MS
        if self.state in ('MANUAL', 'AUTO') and not rc_ok:
            t.append(('RC_LOST', 'age=%s' % inp.rc_age))
        if self.state == 'AUTO' and (inp.hb_age is None or inp.hb_age > cfg.HB_TIMEOUT_MS):
            t.append(('HB_LOST', 'age=%s' % inp.hb_age))
        if inp.vbat is not None and inp.vbat < cfg.VBAT_MIN:
            if self._lowbat_since is None:
                self._lowbat_since = now
            if now - self._lowbat_since >= cfg.VBAT_DEBOUNCE_MS:
                t.append(('LOW_BAT', '%.2f' % inp.vbat))
        else:
            self._lowbat_since = None
        for name, lim in cfg.TEMP_LIMITS.items():
            v = inp.temps.get(name)
            if v is not None and v > lim:
                t.append(('OVER_TEMP', '%s=%.1f' % (name, v)))
        return t

    def _enter(self, new, out, code=None, detail=''):
        if new != self.state:
            self.state = new
        if code:
            out.events.append((code, detail))

    # ---- main step ---------------------------------------------------------
    def step(self, now, inp):
        out = Outputs()
        dt = 0 if self._last is None else max(0, now - self._last)
        self._last = now
        if self._t0 is None:
            self._t0 = now
            if inp.wdt_reset:
                self._enter('FAILSAFE', out, 'WDT_RESET', 'boot')
                self._known.add('WDT_RESET')

        active = self._triggers(now, inp)
        codes = set(c for c, _ in active)

        # Boot -> standby
        if self.state == 'BOOT' and now - self._t0 >= cfg.BOOT_MS:
            self._enter('STANDBY', out)

        # Failsafe latch
        if self.state != 'FAILSAFE' and active:
            self._enter('FAILSAFE', out)
        if self.state == 'FAILSAFE':
            for code, detail in active:
                if code not in self._known:
                    out.events.append((code, detail))
            self._known = self._known | codes
        else:
            self._known = set()

        # Reset request
        if inp.rst_request:
            if self.state != 'FAILSAFE':
                out.rst_result = (True, 'not_in_failsafe')
            elif active:
                out.rst_result = (False, ','.join(sorted(codes)))
            elif abs(inp.rc_thr) > cfg.NEUTRAL_BAND and inp.rc_age is not None \
                    and inp.rc_age <= cfg.RC_TIMEOUT_MS:
                out.rst_result = (False, 'THROTTLE_NOT_NEUTRAL')
            else:
                self._enter('STANDBY', out, 'RST_OK', '')
                self._known = set()
                out.rst_result = (True, '')

        rc_ok = inp.rc_age is not None and inp.rc_age <= cfg.RC_TIMEOUT_MS
        hb_ok = inp.hb_age is not None and inp.hb_age <= cfg.HB_TIMEOUT_MS

        # Mode transitions
        if self.state == 'STANDBY':
            if rc_ok and abs(inp.rc_thr) <= cfg.NEUTRAL_BAND:
                self._enter('MANUAL', out)
        elif self.state == 'MANUAL':
            if inp.rc_mode_high and hb_ok and rc_ok:
                self._enter('AUTO', out)
        elif self.state == 'AUTO':
            if not inp.rc_mode_high:
                self._enter('MANUAL', out)

        self.auth = 'X5' if self.state == 'AUTO' else 'RC'

        # Targets
        tl = tr = 0.0
        if self.state == 'MANUAL':
            tl, tr = mix(inp.rc_thr, inp.rc_str)
        elif self.state == 'AUTO':
            if inp.cmd_age is not None and inp.cmd_age <= cfg.CMD_TIMEOUT_MS:
                tl, tr = mix(inp.cmd_thr, inp.cmd_str)
        tl = clamp(tl, cfg.THRUST_CAP)
        tr = clamp(tr, cfg.THRUST_CAP)

        if self.state in ('MANUAL', 'AUTO'):
            step = cfg.SLEW_PCT_PER_S * dt / 1000.0
            self._out_l += clamp(tl - self._out_l, step)
            self._out_r += clamp(tr - self._out_r, step)
        else:
            self._out_l = 0.0
            self._out_r = 0.0

        out.state = self.state
        out.auth = self.auth
        out.thr_l = self._out_l
        out.thr_r = self._out_r
        out.triggers = active
        out.tower = {'FAILSAFE': 'R', 'AUTO': 'G'}.get(self.state, 'A')
        out.allow_reel = self.state in ('STANDBY', 'MANUAL', 'AUTO')
        out.allow_pump = out.allow_reel
        return out


def _level(prev, v, on50, on100, h):
    if v is None:
        return 0
    if v >= on100:
        return 100
    if prev == 100 and v > on100 - h:
        return 100
    if v >= on50:
        return 50
    if prev >= 50 and v > on50 - h:
        return 50
    return 0


def fan_duty(prev, tbox, thot):
    """Fan duty 0/50/100 with hysteresis. prev = previous duty."""
    h = cfg.FAN_HYST_C
    a = _level(prev, tbox, cfg.FAN_50_ON_C, cfg.FAN_100_ON_C, h)
    b = _level(prev, thot, cfg.FAN_HOT_50_ON_C, cfg.FAN_HOT_100_ON_C, h)
    return max(a, b)
