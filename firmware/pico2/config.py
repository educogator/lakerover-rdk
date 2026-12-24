# config.py - ALL tunable values for the Pico firmware live here.
# Anything marked VERIFY is an assumption that must be checked on the bench
# (see docs/QUICKSTART.md and Schematic v5, page 4).

# ---- Safety limits -------------------------------------------------------
THRUST_CAP = 60            # % max thruster output (pool tests)
RC_TIMEOUT_MS = 500        # no valid RC pulse for this long = RC lost
HB_TIMEOUT_MS = 1000       # no X5 heartbeat for this long in AUTO = failsafe
CMD_TIMEOUT_MS = 500       # stale $CMD in AUTO -> thrusters neutral (no failsafe)
BOOT_MS = 2000             # ESCs held at neutral this long after power-on
NEUTRAL_BAND = 5           # % throttle that counts as "neutral" to enter MANUAL
SLEW_PCT_PER_S = 150       # max change of thruster output per second (failsafe is instant)
WDT_TIMEOUT_MS = 4000      # hardware watchdog (RP2 max ~8300 ms)

VBAT_MIN = 11.5            # V, LiFePO4 4S nominal 12.8 V. VERIFY pack/BMS limits.
VBAT_DEBOUNCE_MS = 2000
TEMP_LIMITS = {            # degC. VERIFY against battery datasheet and CLIMATE_CONTROL.md
    'tbat': 55.0,
    'tbox': 70.0,
    'thot': 85.0,
}

# ---- Pins (Schematic v5 page 4) -----------------------------------------
PIN_UART_TX = 0
PIN_UART_RX = 1
PIN_I2C_SDA = 2
PIN_I2C_SCL = 3
PIN_RC_STEER = 4
PIN_RC_THROTTLE = 5
PIN_FLOW = 6
PIN_ESTOP = 7
PIN_REEL_A = 8             # Robo Pico M1A
PIN_REEL_B = 9             # Robo Pico M1B
PIN_TOWER_AMBER = 10
PIN_TOWER_GREEN = 11
PIN_ESC_L = 12
PIN_ESC_R = 13
PIN_PUMP = 14
PIN_RC_MODE = 15
PIN_ONEWIRE = 17
PIN_FAN = 16
PIN_TOWER_RED = 19
PIN_BTN_RESET = 20         # Robo Pico user button. VERIFY: assumed active-low
PIN_REEL_LIMIT_UP = 21     # optional hose-up limit switch (None to disable)
PIN_BUZZER = 22
PIN_ADC_VBAT = 26
PIN_ADC_IBAT = 27
PIN_ADC_PH = 28

UART_ID = 0
UART_BAUD = 115200

# ---- ESC / RC -------------------------------------------------------------
ESC_FREQ = 50
ESC_NEUTRAL_US = 1500
ESC_SPAN_US = 500          # +/-500 us = +/-100 %
ESC_BIDIRECTIONAL = True   # VERIFY with ESC datasheet. If False: 0..100 -> 1000..2000 us, no reverse
RC_MIN_US = 1000
RC_MAX_US = 2000
RC_CENTER_US = 1500
RC_DEADBAND_US = 25
# Measured on bench 2026-12-20 (RC4GS: TH=NOR, ST=REV; R4FGM receiver)
RC_THR_CENTER_US = 1525
RC_THR_DEADBAND_US = 50
RC_THR_REVERSE = True       # trigger pull gives LOW pulse -> flip so pull = forward
RC_STR_CENTER_US = 1511
RC_STR_DEADBAND_US = 15
RC_STR_SPAN_US = 150        # wheel only reaches about +/-150 us -> full lock = 100 %
RC_STR_REVERSE = True       # wheel right gives LOW pulse -> flip so right = +
RC_FILTER_N = 5             # median of last N pulses rejects IRQ-latency glitches
RC_MODE_HIGH_US = 1700     # RC mode switch above this = AUTO requested
STEER_MIX_GAIN = 1.0

# ---- Tower light (ULN2003 board; VERIFY driver and polarity) -------------
TOWER_ACTIVE_HIGH = True   # True: pin HIGH lights the lamp

# ---- Reel (time based, no encoder) ---------------------------------------
REEL_DEPLOY_DIR = 1        # +1 / -1. VERIFY which direction lowers the hose
REEL_DUTY_PCT = 100
REEL_DEPLOY_S = 14.0       # ~1.3 m hose on 10 cm drum at 20 RPM = ~13 s. Measure and update.
REEL_RETRACT_S = 16.0
REEL_COOLDOWN_MS = 500     # pause between direction changes

# ---- Pump ----------------------------------------------------------------
PUMP_MAX_S = 60

# ---- Flow sensor ----------------------------------------------------------
FLOW_PULSES_PER_LITRE = 5880.0   # YF-S401 (F = 98 x Q), VERIFY with 1 L test

# ---- Sensors -------------------------------------------------------------
SHT31_ADDR = 0x44
# Map DS18B20 ROM (hex string, see bench.a2_ds18b20) -> telemetry name.
# Names: 'twater' (hose head), 'tbat' (battery), 'tbox' (box air), 'thot' (on step-down)
DS18_ROMS = {
    '283bd00754250b28': 'twater',   # probe B, hose head (water)
    # '28ff1234567890ab': 'twater',
}

# ADC calibration. None = not calibrated -> field stays EMPTY in telemetry (never a fake number).
VBAT_GAIN = 10.86
IBAT_OFFSET_V = 0.004
IBAT_A_PER_V = None        # amps per ADC-pin-volt
PH_V_AT_4 = None           # pin volts in pH 4.00 buffer
PH_V_AT_7 = None           # pin volts in pH 7.00 buffer
ADC_VREF = 3.3
PH_DIVIDER = 1.0           # set to 28/18 if a 10k/18k divider is fitted on GP28 (VERIFY)

# ---- Climate fan (align with docs/CLIMATE_CONTROL.md) --------------------
FAN_50_ON_C = 40.0         # box air or hot spot above this -> 50 %
FAN_100_ON_C = 50.0
FAN_HOT_50_ON_C = 60.0
FAN_HOT_100_ON_C = 75.0
FAN_HYST_C = 3.0

# ---- Telemetry ------------------------------------------------------------
TLM_PERIOD_MS = 200
EVT_REPEAT_MS = 2000
LOOP_SLEEP_MS = 5
