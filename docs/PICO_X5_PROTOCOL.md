# Pico 2 <-> RDK X5 serial protocol (v0.2, 14 Dec 2026, implemented)

Status: implemented in firmware/pico2 and src/lakerover_bridge. Change this file first, then both sides.

## 1. Link

- UART, 3.3 V, 115200 baud, 8N1, no flow control.
- X5: `/dev/ttyS1` (header pins 8 TXD, 10 RXD). Pico: GP0 = TX, GP1 = RX. Common GND.
- ASCII lines, NMEA-style: `$TYPE,field1,field2,...*CC\n`
  - `CC` = two hex digits, XOR of all bytes between `$` and `*`.
  - Max line length 120 bytes. Receiver drops any line with a bad checksum (and counts it).
  - Decimals use `.`; unknown/invalid sensor value = empty field (e.g. `,,`), never 0.

## 2. X5 -> Pico

| Line | Meaning | Rate |
|---|---|---|
| `$HB,seq` | heartbeat, seq 0-65535 | 5 Hz, always |
| `$CMD,thr,str` | AUTO setpoints, integers -100..100 (%). Pico caps to `THRUST_CAP` (60). | 5-10 Hz while AUTO |
| `$REEL,x` | x = `D` deploy, `U` retract, `S` stop. Time-based, Pico limits runtime. | on demand |
| `$PUMP,n,sec` | n = 0/1, sec = max run time (Pico enforces) | on demand |
| `$RST` | request leave FAILSAFE. Accepted only if e-stop closed, throttle neutral, no active trigger. | on demand |
| `$PING` | Pico answers `$ACK,PING,1` | any |

Pico answers every non-HB command with `$ACK,<TYPE>,<1|0>[,reason]`.

## 3. Pico -> X5

`$TLM,seq,state,auth,vbat,ibat,twater,tbat,tbox,thot,rh,ph,flow,tl,reel,estop,thr_l,thr_r,rc_age,hb_age` at 5 Hz.

| Field | Unit / values |
|---|---|
| seq | uint16 |
| state | `BOOT` `STANDBY` `MANUAL` `AUTO` `FAILSAFE` |
| auth | `RC` or `X5` (who controls the thrusters) |
| vbat | V, 2 decimals (calibrated) |
| ibat | A, 2 decimals (calibrated) |
| twater / tbat / tbox / thot | degC, 1 decimal (water at hose head, battery, box air, hot spot) |
| rh | % relative humidity (SHT31) |
| ph | pH, 2 decimals (calibrated) |
| flow | L/min, 2 decimals |
| tl | tower light `R` `A` `G` |
| reel | `UP` `DOWN` `MOVING_D` `MOVING_U` `FAULT` |
| estop | 0 = closed (normal), 1 = open (stop) |
| thr_l, thr_r | applied output %, after cap |
| rc_age, hb_age | ms since last valid RC pulse / X5 heartbeat |

`$EVT,code,detail` is sent once on each event, and repeated every 2 s while a FAILSAFE trigger is active.
Codes: `ESTOP` `RC_LOST` `HB_LOST` `LOW_BAT` `OVER_TEMP` `WDT_RESET` `REEL_TIMEOUT` `REEL_OVERCURRENT` `BOOT`.

## 4. State machine (Pico owns it)

- `BOOT` -> `STANDBY` after self-checks (ESC neutral, sensors scanned).
- `STANDBY`: thrusters neutral. RC mode switch low -> `MANUAL`.
- `MANUAL`: thrusters follow RC. Authority = `RC`.
- `AUTO`: only if RC mode switch high AND X5 heartbeat fresh. Thrusters follow `$CMD`. Authority = `X5`. RC mode switch low at any time returns to `MANUAL` immediately (human can always take over).
- `FAILSAFE` (latched): thrusters neutral, tower red, reel and pump stopped (the fan keeps running for cooling). Triggers: e-stop open; RC lost >500 ms in MANUAL **or AUTO** (the RC transmitter is the dead-man link, it must stay on); heartbeat lost >1000 ms in AUTO; battery below `VBAT_MIN` for 2 s (only if the voltage is calibrated); any temperature above its limit; watchdog reset at boot. Leave only with `$RST` or by holding the Robo Pico user button (GP20) for 1 s, and only when all triggers are cleared and the RC throttle is neutral. A stale `$CMD` in AUTO (>500 ms) gives neutral thrust without failsafe.
- Thruster output: `mix(thr, steer)`: left = thr + steer, right = thr - steer (positive steer turns right), scaled to fit, capped at `THRUST_CAP`, slew-limited (`SLEW_PCT_PER_S`). Failsafe output is instant neutral.

## 5. Rules for both sides

1. No command may be required for safety. Silence = stop.
2. X5 sends `$HB` even when idle. Pico never assumes X5 is alive without it.
3. Unknown line types are ignored and counted, never crash the parser.
4. Parsers must be non-blocking: read bytes into a buffer, split on `\n`.
5. Thresholds (`THRUST_CAP`, timeouts, `VBAT_MIN`, temperature limits) live in one config file on the Pico, never hard-coded in the protocol.

## 6. Examples

```
$HB,42*CC
$CMD,35,-10*CC
$REEL,D*CC
$TLM,1207,AUTO,X5,12.94,3.20,28.4,31.0,35.2,41.0,57.0,7.12,0.00,G,UP,0,35,35,18,120*CC
$EVT,HB_LOST,1000*CC
```

(`CC` placeholders: both sides compute the real checksum.)
