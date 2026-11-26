# LakeRover — Full System Architecture (with ArduPilot)

> **This is the full target design** for lake deployment: the RDK X5 does the AI and mission planning, and an **ArduPilot Rover autopilot** does navigation, motor control and failsafes. It is the long-term architecture and the upgrade path of the Stage 2 prototype. What is built and demonstrated in the challenge is the simpler [prototype architecture](ARCHITECTURE.md) (RDK X5 + Raspberry Pi Pico 2).

Related documents: [Prototype architecture](ARCHITECTURE.md) · [Proposal](PROPOSAL.md) · [Engineering plan](ENGINEERING_PLAN.md) · [Roadmap](../../ROADMAP.md) · [App API](../APP_API.md)

**Design rule: the RDK X5 sees and decides what to do, ArduPilot decides how to move and keeps the boat safe, and neither depends on the network.**

- **RDK X5** (8× Cortex-A55, 10 TOPS BPU, ROS 2 Humble / TogetheROS) runs stereo depth, YOLO detection, mission logic, logging and the app gateway.
- **ArduPilot Rover** on a flight controller (Pixhawk-class, to be selected) handles GPS/compass state estimation, waypoint navigation, motor mixing, RC input, geofence and every vehicle failsafe.
- **Sampling module (Raspberry Pi Pico 2)** keeps the pump, flow sensor and pH front end. These are not vehicle functions, so they stay outside the autopilot, behind the same checksummed UART protocol used in the prototype.
- **Nothing off-board is needed to drive or stop the boat.** Cellular and LoRa links are for monitoring and mission-level commands.

> Status: design only. Items marked *(to verify)* depend on ArduPilot parameters or message support that must be confirmed on real hardware before they are claimed.

---

## 1. Data flow

```mermaid
flowchart LR
    subgraph SENS[Sensors]
        CAM["RDK Stereo Camera<br/>MIPI CSI"]
        GPS["GPS + compass<br/>on the flight controller"]
        RC["Long-range RC receiver<br/>CRSF / SBUS"]
        BATT["Battery voltage + current<br/>power module"]
        ESTOP["E-stop switch NC"]
        FLOW["YF-S201 flow sensor"]
        PH["pH probe + amplifier"]
    end

    subgraph X5[RDK X5 — ROS 2 Humble]
        STEREO["hobot_stereonet<br/>BPU"]
        YOLO["dnn_node YOLO<br/>BPU"]
        OBS["obstacle_monitor<br/>to OBSTACLE_DISTANCE"]
        FUSE["target_fusion"]
        MISSION["mission_manager<br/>waypoints + stations"]
        MAV["MAVROS<br/>MAVLink bridge"]
        SB["sampler_bridge<br/>UART"]
        HEALTH["health_monitor"]
        LOG["data_logger<br/>rosbag2 + CSV"]
        GW["app_gateway<br/>WebSocket JSON"]
    end

    subgraph AP[ArduPilot Rover — flight controller]
        EKF["EKF state estimation<br/>GPS + compass + IMU"]
        NAV["Auto / Guided navigation<br/>waypoints, loiter, RTL"]
        AVOID["Object avoidance<br/>proximity input"]
        FS["Failsafes<br/>RC, GCS, battery, geofence"]
        MIXER["Skid-steer mixer"]
    end

    subgraph SAMP[Sampling module — Pico 2]
        PUMPC["pump controller<br/>flow, timeout"]
        WQ["pH read + filter"]
    end

    subgraph ACT[Actuators]
        ESC["2x bidirectional ESC<br/>thrusters"]
        PUMP["12V sampling pump"]
    end

    CAM --> STEREO --> OBS
    CAM --> YOLO --> FUSE
    STEREO --> FUSE
    OBS --> MISSION
    FUSE --> MISSION
    HEALTH --> MISSION
    MISSION --> MAV
    MAV <-->|"MAVLink serial 921600"| NAV
    OBS -->|"OBSTACLE_DISTANCE"| MAV --> AVOID
    GPS --> EKF --> NAV
    RC --> FS
    ESTOP --> FS
    BATT --> FS
    NAV --> AVOID --> MIXER --> ESC
    FS --> MIXER
    MISSION --> SB
    SB <-->|"UART 115200 $PUMP / $SMP / $ENV"| PUMPC
    FLOW --> PUMPC --> PUMP
    PH --> WQ --> SB
    MAV --> LOG
    SB --> LOG
    MISSION --> LOG
    MISSION --> GW
    MAV --> GW
    GW <-->|"Wi-Fi · 4G · status out,<br/>mission commands in"| APP["Operator tablet app"]
    AP -.->|"telemetry"| LORA["LoRa / 4G modem<br/>ground station"]
```

**What each side owns:**

| Function | Owner | Why |
| --- | --- | --- |
| Depth, detection, target range and bearing | RDK X5 | Needs the BPU |
| Mission plan (stations, order, what to do on arrival) | RDK X5 | Application logic, changes often |
| Position, heading, waypoint following, speed control | ArduPilot | Mature EKF and navigation; GPS-based |
| Motor mixing, slew limits, arming checks | ArduPilot | Tested vehicle code |
| RC input, mode switching, RC and battery failsafes, geofence | ArduPilot | Must work with the RDK X5 off |
| Obstacle stop and avoidance | RDK X5 supplies distances, ArduPilot acts *(to verify: proximity-based avoidance behaviour on Rover)* | The autopilot keeps the final say on motion |
| Pump, flow volume, pH front end | Pico 2 sampler | Not vehicle functions; keeps the prototype firmware |

---

## 2. Interfaces

| Link | Physical | Protocol | Notes |
| --- | --- | --- | --- |
| RDK X5 ↔ flight controller | UART or USB | MAVLink 2 through MAVROS | Heartbeat monitored in both directions; companion link failsafe configured on the autopilot *(to verify)* |
| RDK X5 → flight controller | same link | `OBSTACLE_DISTANCE` (zone distances from stereo depth), `SET_POSITION_TARGET_GLOBAL_INT` or mission items for Guided mode | Rate and frame conventions checked on the bench |
| Flight controller → ESCs | Main outputs | 50 Hz servo PWM, 1000–2000 µs, neutral 1500 µs | Skid-steer: left and right throttle outputs |
| RC receiver → flight controller | Dedicated RC input | CRSF or SBUS | Link-quality telemetry and a true receiver failsafe |
| Power module → flight controller | Analog V/I input | Battery monitor | Battery failsafe: low = warn, critical = return to launch or hold |
| E-stop → flight controller | Auxiliary input / relay | Normally closed | Cuts the motor power rail or disarms; a broken wire also stops |
| RDK X5 ↔ sampler | UART on the 40-pin header ↔ Pico 2 | `$TYPE,...*CS` ASCII, 115200 baud | Same protocol as the prototype ([protocol spec](../PROTOCOL.md)) |
| Telemetry radio | Flight controller telemetry port | MAVLink over LoRa or 4G | Monitoring link only |
| RDK X5 ↔ operator app | Wi-Fi at the shore, 4G in the field | WebSocket JSON ([APP_API.md](../APP_API.md)) | Mission-level commands; the app is not a safety device |

---

## 3. Modes and failsafes

| Mode | Who moves the boat | Entry |
| --- | --- | --- |
| **MANUAL / HOLD** | Operator sticks, or neutral | RC switch; default after boot |
| **GUIDED** | RDK X5 requests targets and speeds; ArduPilot navigates | Armed from the app and RC switch |
| **AUTO** | ArduPilot follows an uploaded waypoint mission; the RDK X5 handles sampling at each station | RC switch + operator start |
| **RTL / HOLD (failsafe)** | ArduPilot | Triggered by a failsafe below |

| Event | Response | Owner |
| --- | --- | --- |
| RC link lost | Hold or return to launch, as configured | ArduPilot |
| RDK X5 link lost (MAVLink heartbeat) | Hold position, then return to launch if configured *(to verify)* | ArduPilot |
| Battery low / critical | Warn, then return to launch or hold | ArduPilot |
| Leaving the geofence | Hold or return to launch | ArduPilot |
| E-stop pressed | Motors off | Hardware + ArduPilot |
| GPS lost or poor accuracy | Stop navigation and hold; operator takes over by RC | ArduPilot |
| Obstacle in the stop zone | Autopilot slows, avoids or stops from the supplied distances | ArduPilot, fed by the RDK X5 |
| Pump no-flow or time limit | Pump off, sample marked failed | Pico 2 sampler |

Safety order from strongest to weakest: physical e-stop, RC override, ArduPilot failsafes, RDK X5 logic.

---

## 4. Compute allocation

| Unit | Workload |
| --- | --- |
| **BPU** | StereoNet v2.1 depth plus YOLO; both must hold their frame-rate targets together (benchmarked in the prototype, see the [engineering plan](ENGINEERING_PLAN.md)) |
| **CPU (A55)** | Obstacle zones, target fusion, mission manager, MAVROS, logging, app gateway |
| **Flight controller** | Estimation at several hundred Hz, navigation, mixing, failsafes |
| **Pico 2** | Pump timing, flow counting, pH ADC |
| **Off-board** | None in the control loop; operator app and optional ground-station software for monitoring |

---

## 5. Power and communications

```mermaid
flowchart LR
    PV["Solar panels"] --> F5["PV fuse"] --> SCC["Charge controller<br/>LiFePO4 profile"] --> F10["Fuse"] --> BAT
    BAT["LiFePO4 12.8V<br/>built-in BMS"] --> F20["Main fuse"] --> SW["Disconnect switch"] --> PM["Power module<br/>V/I sense + 5V BEC"] --> FB["Blade fuse box"]
    FB -->|"10A"| ESCL["ESC left"] --> TL["Thruster left"]
    FB -->|"10A"| ESCR["ESC right"] --> TR["Thruster right"]
    FB -->|"3A"| MOS["MOSFET + flyback diode"] --> PUMP["Sampling pump"]
    FB -->|"5A"| BUCK["Buck 5V 5A"] --> X5P["RDK X5"]
    PM -->|"5V"| FCP["Flight controller,<br/>RC receiver, sampler"]
    PM -.->|"V/I analog"| FCP
    FCP --- TEL["LoRa / 4G telemetry"]
```

- One fuse per circuit; the RDK X5 has its own 5V supply so thruster current spikes cannot brown it out.
- The flight controller measures battery voltage and current from the power module, which drives its battery failsafe.
- Solar panels are sized for the deployed rover (a production rover needs higher-power panels than the prototype's proof-of-concept mini panels).

---

## 6. What changes from the prototype

| Area | Prototype (built in the challenge) | Full system |
| --- | --- | --- |
| Real-time controller | Pico 2 on a Robo Pico | ArduPilot Rover flight controller; Pico 2 remains only as the sampling module |
| Navigation | Marker-following in the pool; GPS only geotags samples | GPS waypoint navigation with EKF, geofence, return to launch |
| RC link | Short-range 2.4 GHz hobby radio, PWM | Long-range link with link-quality telemetry |
| Remote telemetry | Wi-Fi to the tablet app | Wi-Fi, 4G and LoRa |
| Obstacle response | RDK X5 commands the stop to the Pico | RDK X5 supplies distances; the autopilot avoids or stops |
| Software | `pico_bridge` ROS node | MAVROS plus `sampler_bridge`; `mission_manager` sends targets instead of raw thrust |

## 7. Upgrade path

1. Keep the prototype running as the reference and record benchmark data.
2. Add the flight controller on the bench with the motors removed; verify arming, RC and battery failsafes.
3. Bring up MAVROS on the RDK X5 and check the heartbeat and failsafe behaviour in both directions.
4. Feed `OBSTACLE_DISTANCE` from `obstacle_monitor` and verify the stop and avoid behaviour in the pool.
5. Move the mission from raw thrust commands to Guided and Auto missions; keep the sampler protocol unchanged.
6. Add long-range RC, 4G and LoRa telemetry, then lake trials with a safety boat and a geofence.
