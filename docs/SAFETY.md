# LakeRover safety design

Principle: silence means stop. No command is required to stop; every safety path ends in neutral thrust.

| Layer | What | Where |
|---|---|---|
| 1. Hardware e-stop | SB1 block B opens relay coils K1/K2 -> both ESC power feeds cut | Schematic v5 p.3 |
| 2. Pico e-stop input | SB1 block A on GP7 (NC to GND). Open or **wire broken** = stop, latched FAILSAFE | `main.py`, `controller.py` |
| 3. RC dead-man | RC pulses lost >500 ms in MANUAL or AUTO -> FAILSAFE | `controller.py` |
| 4. X5 heartbeat | no `$HB` for 1000 ms in AUTO -> FAILSAFE | `controller.py` |
| 5. Human override | RC mode switch low returns control to the human at any time | `controller.py` |
| 6. Output limits | `THRUST_CAP` 60 % (applied in controller and again in the ESC driver), slew limit | `config.py`, `hw.py` |
| 7. Watchdog | hardware WDT 4 s; a watchdog reset boots into FAILSAFE | `main.py` |
| 8. Battery / temperature | low voltage (only when calibrated) and over-temperature -> FAILSAFE | `controller.py` |
| 9. Mission | motion only while Pico state is AUTO; stale perception = STOP; hose not confirmed up = ABORT, never drives | `nav.py` |
| 10. Reel / pump | time-limited, stopped in FAILSAFE, retract before moving | `hw.py`, `nav.py` |

Tested without hardware: `tests/test_controller.py`, `tests/test_fake_pico_integration.py` (e-stop latch, RC loss, heartbeat loss, reset rules, cap, slew, battery debounce, over-temperature, watchdog boot).
NOT yet tested on the real rover: relay cut-off, ESC arming, RC input timing, reel direction/time, sensor calibration.
