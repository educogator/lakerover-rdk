# LakeRover Quick Start (RDK X5 + Pico 2)

Everything below is written to be run in order. Items marked **VERIFY** have not been tested on the real rover yet.

## 0. What runs where

| Where | What |
|---|---|
| Pico 2 (Robo Pico) | `firmware/pico2/*` (MicroPython). Safety state machine, RC, ESC, e-stop, sensors, reel, pump, fan, tower |
| RDK X5 | TROS camera + StereoNet + YOLO (BPU), then `lakerover_*` ROS 2 nodes (bridge, gps, perception, mission) |

Link: X5 header pin 8 (TXD) -> Pico GP1, X5 pin 10 (RXD) <- Pico GP0, common GND, 3.3 V, 115200 8N1, `/dev/ttyS1`.

## 1. Pico firmware (once)

1. Install MicroPython for Pico 2 (RP2350) from micropython.org, copy the whole `firmware/pico2/` folder to the board (Thonny or `mpremote cp -r firmware/pico2/. :`). Keep the file names; `main.py` runs at power-on.
2. **Bench tests first** (propellers off, ESCs out of water). In the REPL: `import bench` then run, in this order:
   `bench.a1_tower()`, `a2_ds18b20()`, `a3_sht31()`, `a4_analog()`, `a5_rc()`, `a6_estop()`, `a7_pump_fan()`, `a8_reel('D')`, `a9_esc()`.
3. Fill `config.py` from what the bench printed: `DS18_ROMS` (ROM -> name), `VBAT_GAIN`, `IBAT_*`, `PH_V_AT_4/7`, `TOWER_ACTIVE_HIGH`, `REEL_DEPLOY_DIR`, `FLOW_PULSES_PER_LITRE`. Uncalibrated values stay empty in telemetry; they are never faked.
4. Reboot. With e-stop closed and the RC transmitter on at neutral, the tower goes amber (STANDBY -> MANUAL).

## 2. X5: build

```bash
git clone https://github.com/educogator/lakerover-rdk.git && cd lakerover-rdk
pip3 install -r requirements.txt            # pyserial, numpy
source /opt/tros/humble/setup.bash
./scripts/sync_protocol.sh                  # keeps protocol.py identical to the firmware copy
colcon build --symlink-install
source install/setup.bash
bash scripts/check_system.sh                # versions, serial devices, dialout group, BPU status
```
If `/dev/ttyS1` is not writable: `sudo usermod -aG dialout $USER` and log in again.

## 3. Run without the rover (simulation)

```bash
python3 tools/fake_pico.py                  # prints /dev/pts/N ; keys: a=AUTO, e=e-stop, r=reset
ros2 launch lakerover_bringup lakerover.launch.py pico_port:=/dev/pts/N
ros2 topic echo /lakerover/telemetry
```

## 4. Run on the rover

Terminal 1 (camera + depth on the BPU): `bash scripts/run_perception_stack.sh`
Terminal 2 (YOLO on the BPU): `bash scripts/run_yolo.sh` (reads the left image from StereoNet, so start terminal 1 first)
Terminal 3: `bash scripts/discover_topics.sh` then fix topic names in `src/lakerover_bringup/config/lakerover.yaml` if they differ.
Terminal 4: `ros2 launch lakerover_bringup lakerover.launch.py use_mission:=true waypoints_file:=$PWD/my_waypoints.json`

Start a mission: `ros2 topic pub --once /lakerover/mission_cmd std_msgs/String "{data: start}"`
Abort: `... "{data: abort}"` (or flip the RC mode switch low, which gives control back to the human immediately).
Manual drive: RC transmitter ON, mode switch low. Autonomous: mode switch high AND X5 heartbeat alive.

## 5. Stop, e-stop and recovery

- **E-stop (hardware):** press SB1. Relays K1/K2 cut both thruster feeds and the Pico latches FAILSAFE (tower red). X5, Pico and logging stay powered. Twist to release, then `ros2 topic pub --once /lakerover/action std_msgs/String "{data: rst}"` or hold the Robo Pico button (GP20) for 1 s.
- **Safe shutdown:** flip the RC mode switch low (manual), bring the rover in, retract the hose (`reel:U`), `Ctrl-C` the launch, `sudo shutdown now`, then SW1 off.
- **Anything unexpected (smell, heat, smoke, wrong direction):** SW1 off first, think second.

## 6. Benchmark for Stage 3

With both AI workloads running (steps 4.1 and 4.2) for at least 60 s:
```bash
ros2 run lakerover_perception bench_node --ros-args -p duration_s:=60.0 -p out_dir:=docs/benchmarks
```
It writes a Markdown table (FPS, latency, CPU, temperatures) plus the raw `hrut_somstatus` output (BPU evidence) to `docs/benchmarks/`. Commit it. Latency shows `n/a` with the MIPI camera, because its timestamps use a different clock. Write `60.0`, not `60`: the parameter is a decimal number.

## 7. Tests (no hardware needed)

```bash
python3 -m pytest -q tests                  # 41 tests: protocol, safety state machine, bridge, mission, fusion, simulated Pico
```

## 8. Known limits (be honest in the demo and docs)

- No compass: heading comes from GPS course-over-ground, so the rover must be moving to know its heading.
- Hose reel is time-based (no encoder): `REEL_DEPLOY_S` must be measured; one sample at about 1 m for the demo.
- Obstacle detection uses depth in a horizontal band; water reflections can produce false depth. Stale or missing perception is treated as STOP.
- Stereo depth scale and the SC230AI calibration may need correction **VERIFY**.
