# LakeRover — RDK X5 ↔ Pico 2 UART protocol

Related documents: [Architecture](stage2/ARCHITECTURE.md) · [Full architecture (design target)](stage2/ARCHITECTURE_FULL.md) · [Engineering plan](stage2/ENGINEERING_PLAN.md)

**Status:** specification for the prototype, written in Stage 2 before the firmware exists. Stage 3 implements it exactly. If the firmware work finds a problem, this file is changed first and the change is noted in the version table at the end.

The RDK X5 decides, the Pico 2 acts and owns every safety rule. This protocol is the only link between them: the RDK X5 can ask, the Pico can refuse.

## 1. Physical link

| Item | Value |
| --- | --- |
| Interface | UART, 115200 baud, 8 data bits, no parity, 1 stop bit |
| Pico 2 pins | GP0 (TX) and GP1 (RX), 3.3V logic |
| RDK X5 side | A UART on the 40-pin header at 3.3V logic |
| Wiring | TX to RX crossed, common ground, no other connection between the boards |

## 2. Framing

One message per line, NMEA style:

```text
$TYPE,field1,field2,...*CS\n
```

- `CS` is the XOR of every character between `$` and `*`, written as two uppercase hex digits.
- Lines end with `\n`; `\r\n` is also accepted.
- A line is at most 120 characters. Fields never contain `,`, `*`, `$` or a line break.
- The receiver rejects a line with a bad checksum, an unknown type, the wrong number of fields or an out-of-range value. It never clamps a value into range.
- Each side counts rejected lines. The Pico reports its count in `STA` as `uart_err_count`.
- `seq` is a per-sender counter, 0 to 65535, wrapping to 0. A reply (`ACK`) repeats the `seq` of the command it answers.

## 3. RDK X5 to Pico

| Message | Fields | Rate | Meaning |
| --- | --- | --- | --- |
| `DRV` | `seq,left,right` | 20 Hz in AUTO | Thrust per side in permille, -1000 to 1000. Also counts as a heartbeat. |
| `HB` | `seq` | 5 Hz when no `DRV` is sent | Heartbeat only. |
| `ARM` | `seq,0\|1` | On change | 1 asks to enter AUTO, 0 returns to HOLD. |
| `STOP` | `seq` | On demand | Soft stop. Outputs go neutral, the pump stops and the fault `SOFT_STOP` is latched. |
| `PUMP` | `seq,START\|STOP,target_ml` | On demand | Start sampling to a target volume (1 to 1000 ml), or stop. `target_ml` is 0 for `STOP`. |
| `CLR` | `seq` | On demand | Clear latched faults. |

Rules:

- `DRV` is ignored outside AUTO. `DRV` and `HB` are not acknowledged, because of their rate.
- `ARM`, `STOP`, `PUMP` and `CLR` are always answered with an `ACK`.
- `ARM,1` is accepted only when the RC link is healthy, both sticks are neutral, no fault is active and, if a mode channel is configured, it allows AUTO.
- `CLR` works only when the cause of the fault is gone, the RC link is healthy and both sticks are neutral.
- Stick movement on the RC transmitter always overrides AUTO. The Pico leaves AUTO, disarms and reports the new mode in `STA`.

## 4. Pico to RDK X5

| Message | Rate | Fields |
| --- | --- | --- |
| `STA` | 10 Hz | `seq,mode,armed,fault_flags,left_us,right_us,batt_mv,batt_ma,rc_ok,rc_thr,rc_str,uart_err_count` |
| `SMP` | 5 Hz | `seq,pump_state,pulses,ml,flow_mlpm` |
| `ENV` | 1 Hz | `seq,ph_mv,thrust_neutral_ms` |
| `ACK` | Per command | `seq,type,OK\|ERR,reason` |
| `EVT` | On change | `code,text` |

### STA fields

| Field | Unit and range | Meaning |
| --- | --- | --- |
| `mode` | 0 to 3 | 0 HOLD, 1 MANUAL, 2 AUTO, 3 FAILSAFE |
| `armed` | 0 or 1 | 1 only in AUTO |
| `fault_flags` | 4 hex digits | Bit mask, see section 5 |
| `left_us`, `right_us` | 1000 to 2000 µs | ESC pulse width actually being output (neutral 1500) |
| `batt_mv` | mV, 0 to 30000 | Filtered battery voltage from the power module |
| `batt_ma` | mA, 0 to 90000 | Filtered battery current. Low currents are noisy on the Pico ADC. |
| `rc_ok` | 0 or 1 | 1 when the RC link is healthy |
| `rc_thr`, `rc_str` | -1000 to 1000 | Throttle and steering stick positions in permille |
| `uart_err_count` | 0 to 65535 | Lines the Pico has rejected since boot |

### SMP fields

| Field | Unit and range | Meaning |
| --- | --- | --- |
| `pump_state` | `IDLE`, `FILLING`, `DONE`, `ERROR` | Sampling state |
| `pulses` | Count | Flow-sensor pulses in the current sample |
| `ml` | ml | Volume computed from pulses |
| `flow_mlpm` | ml per minute | Flow over a sliding window |

### ENV fields

| Field | Unit and range | Meaning |
| --- | --- | --- |
| `ph_mv` | mV, 0 to 3300 | Raw pH amplifier output, median-filtered over 1 s. Converted to pH on the RDK X5, so calibration never needs reflashing. |
| `thrust_neutral_ms` | ms, capped at 600000 | Time since both thrusters were last non-neutral. The RDK X5 ignores readings taken while this is small. |

### ACK reasons

`ACK` carries `OK` with the reason `-`, or `ERR` with one of: `BAD_VALUE`, `NOT_ALLOWED`, `FAULT_ACTIVE`, `BUSY`.

### EVT codes

`BOOT`, `MODE_CHANGED`, `FAILSAFE_ENTER`, `FAILSAFE_CLEAR`, `OVERCURRENT`, `PUMP_DONE`. The `text` field is a short reason or fault name.

## 5. Fault flags

| Bit | Name | Cause |
| --- | --- | --- |
| 0 | `RC_LOST` | RC link not healthy for more than 300 ms |
| 1 | `X5_LINK_LOST` | In AUTO, no valid `DRV` or `HB` for more than 500 ms |
| 2 | `ESTOP` | Physical emergency stop open |
| 3 | `SOFT_STOP` | `STOP` message received |
| 4 | `BATT_LOW` | Battery below the warning level (12.0V default); thrust is limited |
| 5 | `BATT_CRITICAL` | Battery below the critical level (11.2V default) |
| 6 | `OVERCURRENT` | Battery current above the configured limit for more than 1 s |
| 7 | `PUMP_NO_FLOW` | Pump running with no flow for more than 10 s |
| 8 | `PUMP_TIMEOUT` | Pump ran longer than the maximum allowed time |

`TEMP_HIGH` and `PICO_LINK_LOST` are raised on the RDK X5 (health monitor and bridge node) and have no bit here. The app API lists all eleven fault names.

## 6. Link loss and safe behaviour

| Situation | What the Pico does |
| --- | --- |
| RDK X5 silent for more than 500 ms in AUTO | Neutral outputs and FAILSAFE (`X5_LINK_LOST`) |
| RC link lost for more than 300 ms | Neutral outputs and FAILSAFE (`RC_LOST`) |
| Main loop stalls | Hardware watchdog (about 1 s) resets the Pico into HOLD with neutral outputs |
| Pico silent for more than 500 ms | The RDK X5 stops sending `DRV`, raises `PICO_LINK_LOST` and holds the mission |

FAILSAFE is latched. It clears only with `CLR` or the on-board button, and only when the cause is gone.

## 7. Examples

RDK X5 to Pico:

```text
$DRV,1042,350,350*6B
$HB,1043*20
$ARM,1044,1*6E
$STOP,1045*34
$PUMP,1046,START,500*42
$PUMP,1047,STOP,0*1E
$CLR,1048*7C
```

Pico to RDK X5:

```text
$STA,2210,2,1,0000,1650,1650,12840,4300,1,0,0,0*7D
$STA,2211,3,0,0004,1500,1500,12790,150,0,0,0,2*4A
$SMP,310,FILLING,3350,498,1420*28
$ENV,12,2380,8450*72
$ACK,1046,PUMP,OK,-*7B
$ACK,1044,ARM,ERR,NOT_ALLOWED*01
$EVT,FAILSAFE_ENTER,ESTOP*1E
```

The second `STA` line shows FAILSAFE (mode 3) with the `ESTOP` bit set and both outputs at neutral (1500 µs).

## 8. Full architecture

In the [full architecture](stage2/ARCHITECTURE_FULL.md), an ArduPilot flight controller takes over driving and mode logic. This link then carries only the sampling module messages: `PUMP`, `STOP`, `HB`, `SMP`, `ENV`, `ACK` and `EVT`.

## 9. Versions

| Version | Date | Change |
| --- | --- | --- |
| 1.0 | 2026-11-25 | First specification, before firmware |
