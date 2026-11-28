# LakeRover — Stage 2 AI System Architecture (Prototype)

> **This is the prototype architecture that is being built and demonstrated in the challenge** (RDK X5 + Raspberry Pi Pico 2 controller). The full target system with an ArduPilot Rover autopilot is described in [ARCHITECTURE_FULL.md](ARCHITECTURE_FULL.md).

Related documents: [Full architecture (ArduPilot)](ARCHITECTURE_FULL.md) · [Proposal](PROPOSAL.md) · [Engineering plan](ENGINEERING_PLAN.md) · [Roadmap](../../ROADMAP.md) · [App API](../APP_API.md)

**Design rule: the RDK X5 thinks, the Pico 2 acts, and the Pico 2 keeps the boat safe if the RDK X5 stops talking.**

- **RDK X5** (8× Cortex-A55, 10 TOPS BPU, ROS 2 Humble / TogetheROS) runs perception, mission logic and logging.
- **Raspberry Pi Pico 2 on a Cytron Robo Pico** is the real-time controller: thruster PWM, RC receiver, sampling pump, flow sensor and every failsafe. It talks to the RDK X5 over a UART link with a checksummed text protocol.
- **Nothing off-board is needed to drive or stop the boat.** Wi-Fi is used only for the operator app, monitoring and development.

---

## 1. Data flow

```mermaid
flowchart LR
    subgraph SENS[Sensors]
        CAM["RDK Stereo Camera<br/>2× SC230AI, MIPI CSI"]
        RC["2.4 GHz RC receiver<br/>PWM channels"]
        FLOW["YF-S201 flow sensor"]
        BATT["Battery voltage + current<br/>(power module)"]
        ESTOP["E-stop switch (NC)"]
        GPS["GPS module<br/>NMEA"]
        PH["pH probe + amplifier<br/>analog"]
        CLIM["Climate sensors<br/>3× DS18B20 + SHT31"]
    end

    subgraph X5[RDK X5 — ROS 2 Humble]
        MIPI["mipi_cam"]
        STEREO["hobot_stereonet<br/>StereoNet v2.1 — BPU"]
        YOLO["dnn_node (YOLO) — BPU"]
        OBS["obstacle_monitor<br/>CPU"]
        FUSE["target_fusion<br/>detections + depth, CPU"]
        GW["app_gateway<br/>WebSocket JSON"]
        GPSN["gps_node<br/>CPU, USB serial"]
        MISSION["mission_manager<br/>CPU"]
        HEALTH["health_monitor<br/>CPU"]
        BRIDGE["pico_bridge<br/>CPU, UART"]
        LOG["data_logger<br/>rosbag2 + CSV"]
        WEB["websocket viewer<br/>:8000"]
    end

    subgraph PICO[Pico 2 on Robo Pico — real time]
        PROTO["protocol + watchdog"]
        MODES["mode state machine<br/>HOLD / MANUAL / AUTO / FAILSAFE"]
        MIX["mixer + slew limit"]
        PUMPC["pump controller"]
        CLIMC["climate controller<br/>fan + thermal limit"]
    end

    subgraph ACT[Actuators]
        ESC["2× bidirectional ESC<br/>→ thrusters"]
        PUMP["12V sampling pump"]
        BUZ["buzzer + status tower light<br/>(green / yellow / red)"]
        FAN["enclosure fan 5V"]
    end

    CAM --> MIPI --> STEREO --> OBS
    MIPI --> YOLO --> FUSE
    STEREO --> FUSE --> MISSION
    STEREO -.-> WEB
    YOLO -.-> WEB
    OBS --> MISSION
    HEALTH --> MISSION
    MISSION -->|"thrust + pump commands"| BRIDGE
    BRIDGE <-->|"UART 115200<br/>$DRV / $STA / $SMP / $CLM"| PROTO
    RC --> MODES
    ESTOP --> MODES
    PH --> WQ["pH read<br/>ADC + filter"] --> PROTO
    CLIM --> CLIMC --> FAN
    CLIMC -->|"thermal limit"| MODES
    CLIMC -->|"$CLM"| PROTO
    GPS --> GPSN --> LOG
    GPSN --> GW
    BATT --> MODES
    FLOW --> PUMPC
    PROTO --> MODES --> MIX --> ESC
    MODES --> PUMPC --> PUMP
    MODES --> BUZ
    BRIDGE --> LOG
    MISSION --> LOG
    MISSION --> GW
    BRIDGE --> GW
    HEALTH --> GW
    FUSE --> GW
    GW <-->|"Wi-Fi · status out,<br/>mission commands in"| APP["Operator tablet app<br/>(off-board UI only)"]
```

**Control loop timing (budget, to be measured in Stage 3):**

| Step | Rate | Expected latency |
| --- | --- | --- |
| Stereo camera → depth image (BPU) | ~16 FPS at 640×352 (Stage 1 measured) | ~63 ms per frame |
| Depth → obstacle zones | 10 Hz | < 20 ms |
| Mission decision → `DRV` command | 20 Hz | < 50 ms |
| UART → Pico → ESC pulse | 50 Hz Pico loop | < 25 ms |
| **Obstacle seen → thrust changes** | — | **target < 250 ms** |

At pool speed (about 0.5 m/s), 250 ms equals roughly 0.13 m of travel, which leaves margin inside the 2 m stop zone.

---

## 2. Module table

| Module | Runs on | Inputs | Outputs | Failure modes | Response |
| --- | --- | --- | --- | --- | --- |
| `mipi_cam` | RDK X5 (CPU + ISP) | Stereo MIPI frames | Combined stereo image (shared memory) | Camera cable loose, sensor not detected | `health_monitor` sees no frames for 1 s → mission pauses, boat holds |
| `hobot_stereonet` | RDK X5 (BPU) | Stereo image | Depth image, point cloud | Glare or water reflection gives false depth; FPS drops under heat | Only the region above the waterline is used; frame age is checked |
| `dnn_node` (YOLO) | RDK X5 (BPU) | Left camera image | Detected boxes + classes (`ai_msgs/PerceptionTargets`) | Misses small debris, false positives on reflections | Detections are logged and shown, never the only reason to move |
| `obstacle_monitor` | RDK X5 (CPU) | Depth image | Obstacle zones: left / centre / right minimum distance, zone state | Stale depth, all-invalid depth | Publishes `UNKNOWN` → mission treats it as `STOP` |
| `mission_manager` | RDK X5 (CPU) | Obstacle zones, detections, controller status, sample status, health | Thrust command, pump command, mission state | Logic bug, node crash | Pico watchdog: no command for 500 ms → neutral |
| `pico_bridge` | RDK X5 (CPU) | Thrust and pump commands | UART `$DRV`, `$PUMP`, `$ARM`, `$STOP`; ROS topics from `$STA`, `$SMP`, `$EVT` | Serial port lost, checksum errors | Reconnects; publishes link state; Pico stops on its own |
| `health_monitor` | RDK X5 (CPU) | SoC temperature, CPU/BPU load, node heartbeats, battery from `$STA`, box, hot-spot and battery temperature and humidity from `$CLM` | Health status (OK / WARN / CRITICAL) | `$CLM` missing for 3 s | WARN → slow down; CRITICAL → return to HOLD and finish logging; missing climate data → WARN, never OK |
| `target_fusion` | RDK X5 (CPU) | YOLO detections, depth image | Targets with label, range and bearing | Detection and depth frames too far apart in time; no valid depth inside the box | Target published without range and flagged; mission does not approach a target with unknown range |
| `app_gateway` | RDK X5 (CPU) | Mission state, controller and sample status, health, targets; commands from the app | WebSocket JSON telemetry and events ([App API](../APP_API.md)); mission-level requests to `mission_manager` | Wi-Fi drops, app closes, malformed command | No effect on control: the boat never depends on the app; bad commands are rejected with an error |
| `gps_node` | RDK X5 (CPU) | NMEA sentences from the GPS module (USB serial) | Position fix and UTC time | No fix (indoors, start-up), poor geometry | Sample records are still written and marked "no fix"; navigation never depends on GPS in the pool phase |
| Water quality (pH) | Pico 2 ADC → `pico_bridge` | pH amplifier voltage | Raw millivolts at 1 Hz; calibrated pH on the RDK X5 | Uncalibrated or dry probe; electrical noise from the thrusters in the water | Raw value always logged; pH is taken as the median while the thrusters are neutral during sampling and flagged invalid outside the calibrated range |
| `data_logger` | RDK X5 (CPU, microSD) | All key topics | rosbag2 files + `samples.csv` (station, UTC time, latitude, longitude, fix quality, volume, flow, pH, mode) | Disk full | Log rotation, free-space check before a mission |
| Pico firmware | Pico 2 (RP2350) | UART commands, RC PWM channels, flow pulses, e-stop, battery voltage and current (ADC) | ESC PWM, pump MOSFET, buzzer, tower-light MOSFETs, telemetry | Main loop stall, RC lost, RDK X5 link lost, e-stop open | Hardware watchdog reset into HOLD; neutral within 300 ms (RC) / 500 ms (RDK X5) |
| Climate control | Pico 2 (1-Wire, I2C, one MOSFET output) | Three DS18B20 probes (box air, hot spot, battery case), one SHT31 (humidity), fan state | Fan output, thermal thrust limit, `$CLM` at 1 Hz, fault bits `BOX_TEMP_HIGH` and `BATT_TEMP_HIGH` | Probe unplugged or +85 °C power-on value, humidity sensor wet, fan stalled | Unreadable probe → `NA` and fan forced to 100 %; a temperature fault caps thrust at 30 % and refuses pump and `ARM`; everything works with the RDK X5 off |

### Thermal and climate management

The electronics box is sealed (IP67), so the heat of the RDK X5, the 5V buck converter and the ESCs can only leave through the box walls. Three things follow: measure inside the box, move the air so the heat reaches the walls, and act when it gets too hot. The Pico 2 does all three, so the protection still works if the RDK X5 overheats or hangs. The RDK X5 reads its own chip temperature; the app only displays.

**What is measured**

| Reading | Sensor and place | Interface | Why it matters |
| --- | --- | --- | --- |
| `box_air` | DS18B20 probe, mid-height in the box, away from heat sources and out of the direct fan stream | 1-Wire, GP16 (4.7 kΩ pull-up to 3.3V) | The air the RDK X5 breathes |
| `hot_spot` | DS18B20 probe taped to the 5V buck converter | Same 1-Wire bus | The hottest power part next to the RDK X5 |
| `battery` | DS18B20 probe on the battery case, in the battery bay | Same 1-Wire bus | LiFePO4 should not be charged above about 45 °C or discharged above about 60 °C (typical values, to confirm on the battery datasheet) |
| `humidity` | SHT31 module at the far end of the box, on a short cable | I2C1, GP2 (SDA) and GP3 (SCL) | Condensation or a slow leak. It also gives a second air temperature to cross-check `box_air` |
| `soc_temp_c` | RDK X5 chip sensors (`/sys/class/hwmon/hwmon0`: DDR, BPU, CPU) read by `health_monitor` | — | Throttling starts at 95 °C and shutdown at 105 °C by default |

The three DS18B20 probes share one wire and each has a unique 64-bit ID. The roles are fixed once in `config.py` with labelled probes. The pins above are proposed and are confirmed against the Robo Pico Grove ports before wiring.

**What the Pico 2 does, once per second** (thresholds are template values, tuned after the 30-minute thermal test)

| Reading | Fan | Warning (shown in the app) | Fault bit |
| --- | --- | --- | --- |
| Box air | 50 % from 40 °C, 100 % from 50 °C; back down 4 °C lower | From 55 °C | `BOX_TEMP_HIGH` from 65 °C |
| Hot spot | 50 % from 55 °C, 100 % from 65 °C | From 70 °C | `BOX_TEMP_HIGH` from 85 °C |
| Battery case | — | From 45 °C | `BATT_TEMP_HIGH` from 55 °C |
| Humidity | — | From 80 % RH | none |
| RDK X5 chip (`health_monitor`) | — | WARN from 80 °C | `TEMP_HIGH` from 90 °C, below the 95 °C throttle point |

- **Fan:** three steps (off, 50 %, 100 %) with hysteresis and a minimum run time of 30 s. A probe that cannot be read forces the fan to 100 %, because the Pico 2 would otherwise be flying blind. The fan is a 5V 40 mm fan on the 5.3V rail, switched by a MOSFET module; the PWM frequency is tried on the bench and the fan falls back to on/off if it whines or stalls.
- **Fault response:** `BOX_TEMP_HIGH` or `BATT_TEMP_HIGH` caps thrust at 30 %, refuses new pump runs and `ARM,1`, and clears 5 °C below its limit after 30 s. The RDK X5 pauses the mission and the operator brings the boat back by RC. The boat is never stopped dead in the water by a temperature reading alone.
- **Unreadable data:** a DS18B20 reports +85.0 °C after a power-on reset, and a bad CRC means a wiring fault. Both become `NA`, never a reading. `NA` shows as "no data" in the app.
- **Limit of the prototype:** the Pico 2 cannot switch off the solar charge controller. If `BATT_TEMP_HIGH` appears while the panels charge in full sun, the operator shades the battery or disconnects the panels. A relay on the panel line is a possible later change.

**Why a fan alone is not enough (estimate).** The 250×200×100 mm box has about 0.19 m² of wall. With natural convection and radiation of roughly 8–12 W/m²K, each degree of air temperature above the outside air removes about 1.5–2.3 W. Inside heat of 15–30 W (RDK X5 10–25 W, buck converter losses, ESCs) then holds the box air about 7–20 °C above the outside air, even in shade. On a 35 °C day that is 42–55 °C before any direct sunlight. The official RDK X5 thermal guide reports a chip junction of 88.5 °C at 38 °C ambient with a passive heatsink, against a 95 °C default throttle point, and recommends active cooling above 40 °C ambient or in a sealed enclosure. So the design adds an aluminium heat spreader between the RDK X5 heatsink and a box wall, a fan that moves air across the heatsink toward that wall, a sun shade over the box, and sensors that show what actually happens. The estimate is replaced by measurements in the 30-minute thermal test (box air, hot spot, battery and chip temperature logged with the fan on).

A breather vent and a desiccant pack keep the box from pulling moist air in through the cable glands as it heats and cools. They are cheap insurance, not a substitute for the splash test.

References: D-Robotics, *RDK X5 Module Thermal Design Guide*, Rev. 1.0 (Feb 2026), sections 2.2 and 4.1 and appendices A and B; RDK documentation, *Thermal System* (trip points and sensor paths for the X5).

### Safety layers (from strongest to weakest)

1. **Physical e-stop** (normally closed, so a broken wire also stops) → Pico cuts thrust and pump.
2. **RC override:** the operator's sticks always win over the RDK X5; RC loss forces FAILSAFE.
3. **Pico watchdogs:** RDK X5 link timeout (500 ms) and hardware watchdog (~1 s).
4. **RDK X5 health and obstacle logic:** slow, steer, stop, reverse.

### RC link and modes

The RC link reuses a 2.4 GHz hobby radio set I already own (from a mini sumo robot). Its receiver outputs standard servo PWM (1000–2000 µs, neutral 1500 µs), which the Pico 2 measures with pin interrupts, so the 50 Hz control loop is never blocked.

| Mode | How it is entered | Thrust source |
| --- | --- | --- |
| **HOLD** | Default at boot, and after any fault is cleared | Neutral |
| **MANUAL** | RC sticks moved beyond the deadband (or mode channel in the MANUAL position) | RC throttle + steering through the mixer |
| **AUTO** | Armed by the RDK X5 (`$ARM`) while the RC link is healthy; mode channel in AUTO where the transmitter has a third channel | `$DRV` commands from the RDK X5 |
| **FAILSAFE** | RC lost for 300 ms, RDK X5 silent for 500 ms in AUTO, e-stop, `$STOP` | Neutral, latched until cleared in HOLD |

- **Stick override:** in AUTO, any stick movement beyond the deadband returns control to the operator immediately.
- **RC loss detection:** no valid pulse (800–2200 µs) on the throttle channel for 300 ms. Some hobby receivers keep sending the last value when the transmitter is lost, so the receiver's own failsafe is set to neutral throttle and the behaviour is verified on the bench with the propellers removed (see [engineering plan, risk 5](ENGINEERING_PLAN.md#3-top-five-risks)).
- The number of usable channels on this transmitter is confirmed during the bench tests; the firmware keeps the mode channel optional in `config.py`.

---

## 3. Compute allocation

| Unit | Workload | Why here | Expected load |
| --- | --- | --- | --- |
| **BPU** | StereoNet v2.1 depth (640×352) | Heaviest model; Stage 1 measured 15.98 FPS on the BPU | Stage 1: BPU 100% with stereo alone |
| **BPU** | YOLO detector (YOLOv8n or YOLOv5s from the RDK Model Zoo, 640 input) | Quantized `.bin` models run on the BPU; CPU inference would be too slow | Shares the BPU with StereoNet; target ≥ 10 FPS each at the same time |
| **BPU (stretch)** | CLIP RN50 image encoder (quantized) | ~15 ms per frame reported by the workshop | Run at low rate (1 Hz) only if the two main models keep their targets |
| **CPU (A55 cores)** | Depth post-processing, obstacle zones, mission state machine, `pico_bridge`, health, logging | Light, branchy logic; needs Python/C++ flexibility | Target < 50% total CPU while both models run |
| **ISP / codec** | Camera pipeline, JPEG for the web viewer | Hardware blocks, frees the CPU | Web viewer is off during benchmark runs |
| **Pico 2 (RP2350)** | 50 Hz control loop, ESC PWM, RC pulse capture, flow counting, failsafes | Deterministic timing, independent of Linux | < 30% of the loop period |
| **Off-board** | None in the control loop and no off-board AI. A tablet app is the operator interface: it shows telemetry and sends mission-level commands (start, pause, take sample, stop) over Wi-Fi | Control and safety must work with no network; the app adds interaction, not compute | Telemetry at 5 Hz |

**Plan if the BPU cannot hold both models:** lower YOLO to 5 Hz (debris logging only) and keep StereoNet at full rate, because depth is the safety-critical input. This trade-off will be documented with measurements.

---

## 4. ROS 2 node graph

```mermaid
flowchart TB
    mipi["/mipi_cam"] -->|"stereo image (hbmem)"| stereo["/StereoNetNode"]
    mipi -->|"left image (hbmem)"| yolo["/dnn_node (YOLO)"]
    stereo -->|"/StereoNetNode/stereonet_depth<br/>sensor_msgs/Image · ~16 Hz"| obs["/obstacle_monitor"]
    yolo -->|"/hobot_dnn_detection<br/>ai_msgs/PerceptionTargets · ≥10 Hz"| fusion["/target_fusion"]
    stereo -->|"depth"| fusion
    fusion -->|"/lakerover/targets<br/>lakerover_msgs/TargetArray · 5–10 Hz"| mission["/mission_manager"]
    obs -->|"/lakerover/obstacles<br/>lakerover_msgs/ObstacleZones · 10 Hz"| mission
    health["/health_monitor"] -->|"/lakerover/health<br/>lakerover_msgs/Health · 1 Hz"| mission
    mission -->|"/lakerover/cmd_thrust<br/>lakerover_msgs/Thrust · 20 Hz"| bridge["/pico_bridge"]
    bridge -->|"/lakerover/controller_status<br/>lakerover_msgs/ControllerStatus · 10 Hz"| mission
    bridge -->|"/lakerover/sample_status<br/>lakerover_msgs/SampleStatus · 5 Hz"| mission
    bridge -->|"/lakerover/controller_status"| health
    mission -.->|"action /lakerover/take_sample<br/>lakerover_msgs/action/TakeSample"| bridge
    bridge -.->|"services /lakerover/arm, /lakerover/estop<br/>std_srvs/SetBool, std_srvs/Trigger"| bridge
    mission -->|"/lakerover/mission_state · 1 Hz"| logger["/data_logger"]
    bridge --> logger
    stereo -.-> web["/websocket"]
    yolo -.-> web
    mission --> gw["/app_gateway"]
    bridge --> gw
    health --> gw
    fusion --> gw
    gw -.->|"services /lakerover/start_mission, /lakerover/estop<br/>action /lakerover/take_sample"| mission
```

### Topics

| Topic | Type | Publisher → subscriber | Rate |
| --- | --- | --- | --- |
| `/StereoNetNode/stereonet_depth` ¹ | `sensor_msgs/Image` | StereoNet → obstacle_monitor | ~16 Hz |
| `/hobot_dnn_detection` ¹ | `ai_msgs/PerceptionTargets` | YOLO → target_fusion, logger | ≥ 10 Hz |
| `/lakerover/targets` | `lakerover_msgs/TargetArray` (label, confidence, range m, bearing °, frame age) | target_fusion → mission_manager, app_gateway | 5–10 Hz |
| `/lakerover/obstacles` | `lakerover_msgs/ObstacleZones` (left/centre/right min distance, zone `CLEAR/SLOW/STOP/UNKNOWN`, frame age) | obstacle_monitor → mission_manager | 10 Hz |
| `/lakerover/cmd_thrust` | `lakerover_msgs/Thrust` (left, right in -1000…1000) | mission_manager → pico_bridge | 20 Hz |
| `/lakerover/controller_status` | `lakerover_msgs/ControllerStatus` (mode, armed, fault flags, PWM, battery mV, RC link %) | pico_bridge → mission, health, logger | 10 Hz |
| `/lakerover/sample_status` | `lakerover_msgs/SampleStatus` (pump state, ml, L/min) | pico_bridge → mission, logger | 5 Hz |
| `/lakerover/health` | `lakerover_msgs/Health` (SoC °C, CPU %, level; level also reflects `/lakerover/climate`) | health_monitor → mission | 1 Hz |
| `/lakerover/mission_state` | `lakerover_msgs/MissionState` (state, station, reason) | mission_manager → logger | 1 Hz + on change |
| `/lakerover/fix` | `sensor_msgs/NavSatFix` | gps_node → logger, app_gateway | 1 Hz |
| `/lakerover/water_quality` | `lakerover_msgs/WaterQuality` (pH, raw mV, valid) | pico_bridge → mission, logger, app_gateway | 1 Hz |
| `/lakerover/climate` | `lakerover_msgs/Climate` (box, hot-spot and battery temperature, humidity, fan %, sensor flags; unreadable values are NaN) | pico_bridge → health_monitor, logger, app_gateway | 1 Hz |

¹ Names from the official demos; final names will be confirmed with `ros2 topic list` on the board.

### Services and actions

| Name | Type | Server | Purpose |
| --- | --- | --- | --- |
| `/lakerover/take_sample` | action `lakerover_msgs/action/TakeSample` (goal: target ml; feedback: ml so far; result: ml, duration, OK/fault) | pico_bridge | Run the pump to a target volume with progress and cancel |
| `/lakerover/arm` | `std_srvs/SetBool` | pico_bridge | Arm or disarm AUTO output (still gated by the RC switch) |
| `/lakerover/estop` | `std_srvs/Trigger` | pico_bridge | Software e-stop (sends `$STOP`) |
| `/lakerover/start_mission` | `std_srvs/Trigger` | mission_manager | Start the station sequence |

### Mission state machine

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> TRANSIT: start_mission (RC in AUTO, armed)
    TRANSIT --> AVOID: obstacle zone SLOW
    AVOID --> TRANSIT: zone CLEAR
    TRANSIT --> STOPPED: zone STOP or UNKNOWN
    AVOID --> STOPPED: zone STOP
    STOPPED --> TRANSIT: zone CLEAR for 2 s
    TRANSIT --> SAMPLING: station reached
    SAMPLING --> TRANSIT: sample done, next station
    SAMPLING --> FAULT: pump fault
    SAMPLING --> IDLE: last station done
    TRANSIT --> FAULT: health CRITICAL or controller FAILSAFE
    FAULT --> IDLE: operator clears in HOLD
```

**Station reached (pool phase):** each station is a floating marker. YOLO detects the marker, `target_fusion` gives its range and bearing from stereo depth, and the rover steers to keep it centred and stops about 1 m away, then samples. If marker tracking is not reliable enough by the test week, the fallback is operator-assisted: the operator drives to the station by RC and the sampling sequence runs automatically. GPS waypoints replace markers in the lake phase.

### Sensor fusion and timing

- **Detection + depth:** for every YOLO box, `target_fusion` takes the median of the valid depth pixels inside the box (above the waterline) to get range, and the box centre to get bearing.
- **Timing:** both streams come from the same stereo camera frames. A detection is fused only with a depth frame whose timestamp is within 100 ms; otherwise the target is published without range.
- **Frame age:** `obstacle_monitor` and `target_fusion` publish the age of the data they used. `mission_manager` treats data older than 300 ms as `UNKNOWN` and stops.
- **Controller data:** flow, battery voltage and current are timestamped on arrival by `pico_bridge` (10 Hz status, 5 Hz sample status).
- **Sample record:** when a sample finishes, `data_logger` joins the flow-sensor volume, the latest GPS fix (if younger than 2 s) and the median pH measured while the thrusters were neutral. GPS also supplies UTC time, so records are correctly timestamped even when the board has no network time.

### Operator interface

The operator tablet app connects to `app_gateway` over the local Wi-Fi using the WebSocket JSON contract in [APP_API.md](../APP_API.md).

- **Shown:** mode, mission state and station, battery, obstacle zones, detected targets, sampling progress, sample records, alerts.
- **Commands:** start, pause, resume or abort a mission, take a sample, soft stop. There is no driving from the app: manual control stays on the RC transmitter.
- **Safety:** the app is not a safety device. Losing the app or the Wi-Fi changes nothing on the boat; every failsafe stays on the Pico 2.
- A mock gateway (`tools/mock_gateway.py`) replays a recorded mission so the app can be developed and tested without the boat.
- **Capabilities:** the gateway tells the app what this rover can do (`hello.capabilities`). The prototype has one pump and a surface draw only, so the app runs single-layer sampling and hides any control with no hardware behind it.
- **Run identity and records:** each `start_mission` creates a `run_id`; sample records carry it, and record ids come from `samples.csv` so they stay unique across restarts.
- **Pool phase:** `position_mode` is `pool`, so the app does not use a lake map or a geofence, and the rover does not enforce one.
- **Stop semantics:** the app's red stop button sends `stop` (soft stop, latched until cleared at the boat or with the RC transmitter); ending a mission is a separate `abort_mission`.

### Companion apps

Two tablet apps use the gateway. Both are clients of the same [App API](../APP_API.md), and neither is a safety device.

- **Operator app (dream product):** the interface of the final product. It is planned for the final project and is described here only through the API above.
- **Prototype health-check app:** a read-only client for bench and pool tests. It shows battery (voltage, current, estimated charge), link status (Pico 2, RC, GPS, Wi-Fi), thruster output, pump flow, pH validity, RDK X5 temperature and load, box, hot-spot and battery temperature, humidity and fan state, and the active fault codes. It sends no commands. A value the boat cannot measure is shown as "no data" ([App API](../APP_API.md), design rule 5). See [3D design, section 4](DESIGN_3D.md#4-companion-tablet-apps).

---

## 5. Power distribution

```mermaid
flowchart LR
    PV["2× small solar panels<br/>(proof of concept)"] --> F5["MC4 fuse 5A"] --> SCC["Solar charge controller<br/>LiFePO4 profile"] --> F10["Fuse 10A"] --> BAT
    BAT["LiFePO4 12.8V<br/>built-in BMS"] --> F20["Main fuse 20A"] --> SW["Battery disconnect<br/>switch"] --> PM["Power module<br/>V/I sense + 5.3V BEC"] --> FB["6-way blade<br/>fuse box"]
    FB -->|"10A"| ESCL["ESC left"] --> TL["Thruster left (CW)"]
    FB -->|"10A"| ESCR["ESC right"] --> TR["Thruster right (CCW)"]
    FB -->|"3A"| MOS["MOSFET switch<br/>+ flyback diode"] --> PUMP["12V sampling pump"]
    FB -->|"5A"| BUCK["Buck 5V / 5A"] --> X5P["RDK X5"]
    FB -->|"1A"| TWR["MOSFET, 3 channels"] --> TOWER["Status tower light<br/>(planned)"]
    PM -->|"5.3V"| PICOP["Robo Pico VIN,<br/>RC receiver, flow sensor,<br/>enclosure fan"]
    PM -.->|"voltage + current (analog)"| PICOP
```

- **One fuse per circuit:** a jammed thruster blows its own 10A fuse; the RDK X5 stays up and logs the event.
- **Separate 5V supplies:** the RDK X5 has its own 5V/5A buck converter, and the controller runs from the power module's 5.3V output, so thruster current spikes cannot brown out either one.
- **Enclosure fan:** a 5V 40 mm fan (about 0.2A) runs from the 5.3V rail through its own MOSFET module on the Pico 2, so it stays under Pico control and a stalled fan cannot pull the controller supply down far.
- **Measured loads:** the thruster supplier states at most 6A per thruster at 12V; firmware caps output at 60% for pool tests. Expected peak for the whole boat is about 15A, under the 20A main fuse.
- **Solar is a proof of concept, not the main supply:** the prototype uses solar panels of 10W each (about 17.5V at maximum power, 21V open-circuit, 0.68A short-circuit), wired in parallel; lightweight panels of the same power and size will replace the heavy glass-framed ones only to demonstrate that solar power can flow into the battery through the charge controller. A production rover would need higher-power panels. The charge controller connects to the battery ahead of the disconnect switch, so the panel can top up the battery while the rover holds station or is switched off. The prototype panels' real contribution will be measured and reported as a demonstration, not as a runtime claim.
- All grounds (battery, ESCs, Robo Pico, RDK X5) meet at one common point.

### Status tower light (planned)

A red / yellow / green tower light on the boat shows the state from across the pond. Blinking shows what the obstacle logic sees; a steady light shows a fault. The Pico 2 drives it through logic-level MOSFETs, and the RDK X5 only sends the obstacle zone (`LED` message, [protocol 1.2](../PROTOCOL.md)), so the light still works when the RDK X5 is off.

| Light | Meaning | Source |
| --- | --- | --- |
| Green, blinking | Moving smoothly, path clear | Zone `CLEAR` |
| Yellow, blinking | Obstacle detected, the boat is steering around it | Zone `SLOW` |
| Red, fast blink | About to hit an obstacle, thrust stopped | Zone `STOP` |
| Yellow, steady | Warning: low battery, high temperature, weak link, no valid camera data, or no `LED` message for 500 ms | Pico |
| Red, steady | Failure: e-stop, failsafe or a hung Pico | Pico |
| Off | No power | — |

Planned failsafe: the red channel is held on by a pull-up and the green and yellow channels are held off by pull-downs, so steady red shows if the Pico hangs. This is verified on the bench before it is relied on. The tower light's flash/steady switch is set to steady, and its buzzer wire is left unconnected. The pins are chosen after checking the Robo Pico, and the light is sealed against spray (silicone, cable gland, drip loop). It is an indicator only; the Pico 2 failsafes do not depend on it.

## 6. Interfaces

| Link | Physical | Protocol | Notes |
| --- | --- | --- | --- |
| RDK X5 ↔ Pico 2 | UART on the RDK X5 40-pin header ↔ Robo Pico Grove port (GP0/GP1), 3.3V logic, common GND | `$TYPE,...*CS` ASCII, 115200 baud ([protocol spec](../PROTOCOL.md)) | Pin numbers confirmed on the board before wiring |
| RC receiver → Pico 2 | GP4 (steering), GP5 (throttle), GP15 (mode, optional) | Servo PWM, 1000–2000 µs, pulse width measured by pin interrupt | Receiver powered from the 5.3V rail; signal level checked before wiring (divider if 5V) |
| Pico 2 → ESCs | Robo Pico servo headers GP12/GP13 (signal + GND only) | 50 Hz servo PWM, 1000–2000 µs, neutral 1500 µs | Bidirectional ESCs without BEC (confirmed by the supplier) |
| Pico 2 → pump | GP14 → logic-level MOSFET module | On/off | Flyback diode across the pump |
| Power module → Pico 2 | GP26 / GP27 (ADC) | Analog battery voltage and current | Calibrated against a multimeter; current spike = possible jammed propeller |
| E-stop → Pico 2 | GP7, normally closed to GND | Digital, pull-up | Open circuit = stop |
| Pico 2 → tube reel motor | Robo Pico motor terminal M1 (GP8/GP9), powered from the 5.3V rail | PWM, direction by polarity | 6V DC gear motor, 20 RPM, 5 kg·cm; lowers and raises the 1 m sampling tube. Driver limit 1A continuous, so the stall current is measured first. Control messages are added in a later protocol version (1.3) |
| Climate probes → Pico 2 | GP16: three DS18B20 on one 1-Wire bus, 3.3V, 4.7 kΩ pull-up | 1-Wire | Roles set by probe ID in `config.py`; unreadable probe reports `NA` |
| Humidity sensor → Pico 2 | I2C1: GP2 (SDA), GP3 (SCL), SHT31 at address 0x44, 3.3V | I2C | At the far end of the box, away from the buck converter |
| Pico 2 → enclosure fan | GP17 → logic-level MOSFET module on the 5.3V rail | PWM or on/off | Pins confirmed against the Robo Pico Grove ports before wiring |
| Flow sensor → Pico 2 | GP6 via voltage divider (5V → 3.3V) | Pulse count | ~450 pulses/L, calibrated |
| Stereo camera → RDK X5 | Both MIPI CSI ports | — | One stereo camera uses both ports |
| GPS module → RDK X5 | 3.3V TTL serial (u-blox NEO-6M module) through a USB-to-serial adapter into the RDK X5 USB port (the header UART is used by the Pico link) | NMEA 0183, 9600 baud default | Used to geotag and timestamp samples; antenna on top of the enclosure with a clear sky view |
| pH amplifier → Pico 2 | GP28 (ADC) through a divider if the module output can exceed 3.3V | Analog | Two-point calibration with buffer solutions; probe kept wet between tests |
| RDK X5 ↔ operator app | Wi-Fi, same local network | WebSocket JSON, port 8765 ([APP_API.md](../APP_API.md)) | Monitoring and mission-level commands only; pairing token kept out of the repository |

## 7. Future extensions (after the challenge)

- GPS waypoint navigation: upgrade the Pico controller to an ArduPilot Rover autopilot, connected through MAVROS (obstacle data via `obstacle_distance`). The complete design is in [ARCHITECTURE_FULL.md](ARCHITECTURE_FULL.md).
- A long-range RC link with link-quality telemetry, 4G and LoRa telemetry, more water-quality probes (turbidity, conductivity, dissolved oxygen) on isolated front ends.
- A GPS map view in the tablet app for the lake phase.
