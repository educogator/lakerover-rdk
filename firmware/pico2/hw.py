# hw.py - Pico 2 / Robo Pico hardware drivers (MicroPython). Not importable on a PC.
import time
from machine import Pin, PWM, ADC, I2C
import config as cfg

try:
    import onewire
    import ds18x20
except ImportError:      # firmware still runs without temperature probes
    onewire = None
    ds18x20 = None


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


# ---------------------------------------------------------------- RC input
class PulseIn:
    """Measures RC pulse width (us) on a pin using edge interrupts."""

    def __init__(self, pin_no):
        self.pin = Pin(pin_no, Pin.IN, Pin.PULL_DOWN)
        self._rise = 0
        self.width = None
        self._t_ms = None
        self._buf = [None] * cfg.RC_FILTER_N
        self._i = 0
        self.pin.irq(trigger=Pin.IRQ_RISING | Pin.IRQ_FALLING, handler=self._irq)

    def _irq(self, p):
        now = time.ticks_us()
        if p.value():
            self._rise = now
        else:
            w = time.ticks_diff(now, self._rise)
            if 800 <= w <= 2200:
                self.width = w
                self._buf[self._i] = w
                self._i = (self._i + 1) % len(self._buf)
                self._t_ms = time.ticks_ms()

    def filtered(self):
        b = [x for x in self._buf if x is not None]
        if not b:
            return None
        b.sort()
        return b[len(b) // 2]

    def age_ms(self):
        if self._t_ms is None:
            return None
        return time.ticks_diff(time.ticks_ms(), self._t_ms)


def pulse_to_pct(us, center=None, deadband=None, span=None, reverse=False):
    """RC pulse width -> -100..100 with deadband."""
    if us is None:
        return 0.0
    d = us - (cfg.RC_CENTER_US if center is None else center)
    if reverse:
        d = -d
    if abs(d) <= (cfg.RC_DEADBAND_US if deadband is None else deadband):
        return 0.0
    if span is None:
        span = (cfg.RC_MAX_US - cfg.RC_MIN_US) / 2.0
    return _clamp(d / span * 100.0, -100.0, 100.0)


# ---------------------------------------------------------------- ESC
class Esc:
    def __init__(self, pin_no):
        self.pwm = PWM(Pin(pin_no))
        self.pwm.freq(cfg.ESC_FREQ)
        self.set(0.0)

    def set(self, pct):
        pct = _clamp(pct, -cfg.THRUST_CAP, cfg.THRUST_CAP)   # last line of defence
        if cfg.ESC_BIDIRECTIONAL:
            us = cfg.ESC_NEUTRAL_US + pct / 100.0 * cfg.ESC_SPAN_US
        else:
            us = 1000 + _clamp(pct, 0, 100) * 10.0
        self.pwm.duty_ns(int(us * 1000))


# ---------------------------------------------------------------- Tower light
class Tower:
    def __init__(self):
        self.pins = {
            'R': Pin(cfg.PIN_TOWER_RED, Pin.OUT),
            'A': Pin(cfg.PIN_TOWER_AMBER, Pin.OUT),
            'G': Pin(cfg.PIN_TOWER_GREEN, Pin.OUT),
        }
        self.set('R')       # red until firmware says otherwise

    def set(self, which):
        for k, p in self.pins.items():
            on = (k == which)
            p.value(1 if (on == cfg.TOWER_ACTIVE_HIGH) else 0)
        self.current = which


# ---------------------------------------------------------------- Pump / fan
class Pump:
    def __init__(self):
        self.pin = Pin(cfg.PIN_PUMP, Pin.OUT, value=0)
        self._until = None

    def start(self, now, sec):
        sec = min(sec, cfg.PUMP_MAX_S)
        self.pin.value(1)
        self._until = time.ticks_add(now, int(sec * 1000))

    def stop(self):
        self.pin.value(0)
        self._until = None

    def poll(self, now):
        if self._until is not None and time.ticks_diff(now, self._until) >= 0:
            self.stop()

    @property
    def running(self):
        return self._until is not None


class Fan:
    def __init__(self):
        self.pwm = PWM(Pin(cfg.PIN_FAN))
        self.pwm.freq(1000)
        self.duty = 0
        self.set(0)

    def set(self, pct):
        self.duty = pct
        self.pwm.duty_u16(int(65535 * pct / 100))


# ---------------------------------------------------------------- Reel
class Reel:
    """Time-based hose reel on Robo Pico M1. Stops on timeout, limit switch or failsafe."""

    def __init__(self):
        self.a = PWM(Pin(cfg.PIN_REEL_A))
        self.b = PWM(Pin(cfg.PIN_REEL_B))
        self.a.freq(1000)
        self.b.freq(1000)
        self.limit = None
        if cfg.PIN_REEL_LIMIT_UP is not None:
            self.limit = Pin(cfg.PIN_REEL_LIMIT_UP, Pin.IN, Pin.PULL_UP)   # closed to GND = hose up
        self.status = 'UP'          # UP DOWN MOVING_D MOVING_U FAULT (position assumed UP at boot)
        self._until = None
        self._cool_until = 0
        self._drive(0)

    def _drive(self, direction):
        duty = int(65535 * cfg.REEL_DUTY_PCT / 100)
        if direction == 0:
            self.a.duty_u16(0)
            self.b.duty_u16(0)
        elif direction > 0:
            self.a.duty_u16(duty)
            self.b.duty_u16(0)
        else:
            self.a.duty_u16(0)
            self.b.duty_u16(duty)

    def command(self, now, c):
        """c: 'D' deploy, 'U' retract, 'S' stop. Returns (ok, reason)."""
        if c == 'S':
            self.stop('STOP')
            return True, ''
        if time.ticks_diff(now, self._cool_until) < 0:
            return False, 'COOLDOWN'
        if c == 'D':
            if self.status in ('DOWN', 'MOVING_D'):
                return True, 'ALREADY'
            self._drive(cfg.REEL_DEPLOY_DIR)
            self.status = 'MOVING_D'
            self._until = time.ticks_add(now, int(cfg.REEL_DEPLOY_S * 1000))
            return True, ''
        if c == 'U':
            if self.status in ('UP', 'MOVING_U'):
                return True, 'ALREADY'
            self._drive(-cfg.REEL_DEPLOY_DIR)
            self.status = 'MOVING_U'
            self._until = time.ticks_add(now, int(cfg.REEL_RETRACT_S * 1000))
            return True, ''
        return False, 'BAD_ARG'

    def stop(self, reason='STOP'):
        was = self.status
        self._drive(0)
        self._until = None
        self._cool_until = time.ticks_add(time.ticks_ms(), cfg.REEL_COOLDOWN_MS)
        if was == 'MOVING_D':
            self.status = 'DOWN' if reason == 'TIMEOUT' else 'FAULT'
        elif was == 'MOVING_U':
            self.status = 'UP' if reason in ('TIMEOUT', 'LIMIT') else 'FAULT'
        return was

    def poll(self, now):
        """Returns an event tuple when something noteworthy happens, else None."""
        if self.status == 'MOVING_U' and self.limit is not None and self.limit.value() == 0:
            self.stop('LIMIT')
            return ('REEL_LIMIT', 'up')
        if self._until is not None and time.ticks_diff(now, self._until) >= 0:
            self.stop('TIMEOUT')
            return ('REEL_TIMEOUT', self.status)
        return None


# ---------------------------------------------------------------- Flow sensor
class Flow:
    def __init__(self):
        self.pin = Pin(cfg.PIN_FLOW, Pin.IN, Pin.PULL_DOWN)
        self.count = 0
        self._last_count = 0
        self._last_ms = time.ticks_ms()
        self.lpm = 0.0
        self.pin.irq(trigger=Pin.IRQ_RISING, handler=self._irq)

    def _irq(self, p):
        self.count += 1

    def poll(self, now):
        dt = time.ticks_diff(now, self._last_ms)
        if dt >= 1000:
            n = self.count - self._last_count
            self.lpm = (n / cfg.FLOW_PULSES_PER_LITRE) / (dt / 60000.0)
            self._last_count = self.count
            self._last_ms = now
        return self.lpm


# ---------------------------------------------------------------- Sensors
class Adc:
    def __init__(self, pin_no):
        self.adc = ADC(Pin(pin_no))

    def volts(self, n=8):
        s = 0
        for _ in range(n):
            s += self.adc.read_u16()
        return s / n / 65535.0 * cfg.ADC_VREF


class Analog:
    """Battery V / I and pH with calibration. Returns None when not calibrated."""

    def __init__(self):
        self.v = Adc(cfg.PIN_ADC_VBAT)
        self.i = Adc(cfg.PIN_ADC_IBAT)
        self.ph = Adc(cfg.PIN_ADC_PH)

    def vbat(self):
        if cfg.VBAT_GAIN is None:
            return None
        return self.v.volts() * cfg.VBAT_GAIN

    def ibat(self):
        if cfg.IBAT_OFFSET_V is None or cfg.IBAT_A_PER_V is None:
            return None
        return (self.i.volts() - cfg.IBAT_OFFSET_V) * cfg.IBAT_A_PER_V

    def ph_value(self):
        if cfg.PH_V_AT_4 is None or cfg.PH_V_AT_7 is None:
            return None
        v = self.ph.volts() * cfg.PH_DIVIDER
        slope = (7.0 - 4.0) / (cfg.PH_V_AT_7 - cfg.PH_V_AT_4)
        return 7.0 + (v - cfg.PH_V_AT_7) * slope


class Sht31:
    """Non-blocking SHT31: start a measurement, read it >=20 ms later."""

    def __init__(self, i2c):
        self.i2c = i2c
        self.t = None
        self.rh = None
        self._started = None

    def poll(self, now):
        try:
            if self._started is None:
                self.i2c.writeto(cfg.SHT31_ADDR, b'\x24\x00')
                self._started = now
            elif time.ticks_diff(now, self._started) >= 25:
                d = self.i2c.readfrom(cfg.SHT31_ADDR, 6)
                raw_t = d[0] << 8 | d[1]
                raw_h = d[3] << 8 | d[4]
                self.t = -45 + 175 * raw_t / 65535.0
                self.rh = 100 * raw_h / 65535.0
                self._started = None
        except OSError:
            self.t = None
            self.rh = None
            self._started = None
        return self.rh


class Probes:
    """DS18B20 x4 on one 1-Wire bus. Non-blocking: convert, wait 800 ms, read."""

    def __init__(self):
        self.ds = None
        self.roms = []
        self.values = {}     # name -> degC
        self._conv_at = None
        self._next_at = 0
        if onewire is None:
            return
        self.ds = ds18x20.DS18X20(onewire.OneWire(Pin(cfg.PIN_ONEWIRE)))
        try:
            self.roms = self.ds.scan()
        except Exception:
            self.roms = []

    @staticmethod
    def rom_hex(rom):
        return ''.join('%02x' % b for b in rom)

    def poll(self, now):
        if self.ds is None or not self.roms:
            return
        try:
            if self._conv_at is None:
                if time.ticks_diff(now, self._next_at) >= 0:
                    self.ds.convert_temp()
                    self._conv_at = now
            elif time.ticks_diff(now, self._conv_at) >= 800:
                for rom in self.roms:
                    name = cfg.DS18_ROMS.get(self.rom_hex(rom))
                    if name:
                        try:
                            self.values[name] = self.ds.read_temp(rom)
                        except Exception:
                            self.values[name] = None
                self._conv_at = None
                self._next_at = time.ticks_add(now, 1000)
        except Exception:
            self._conv_at = None
            self._next_at = time.ticks_add(now, 2000)


def make_i2c():
    return I2C(1, sda=Pin(cfg.PIN_I2C_SDA), scl=Pin(cfg.PIN_I2C_SCL), freq=100000)
