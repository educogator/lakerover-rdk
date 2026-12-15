# Architecture

```mermaid
flowchart LR
  CAM[SC230AI stereo camera] --> SN[StereoNet depth (BPU)]
  CAM --> YOLO[YOLO detector (BPU)]
  SN -->|stereonet_depth| PER[lakerover_perception]
  YOLO -->|hobot_dnn_detection| PER
  PER -->|/lakerover/perception| MIS[lakerover_mission]
  GPS[NEO-6M USB-serial] --> GNODE[lakerover_gps] -->|/lakerover/gps| MIS
  MIS -->|/lakerover/cmd, /lakerover/action| BR[lakerover_bridge]
  BR <-->|UART 115200, line protocol| PICO[Pico 2 firmware]
  PICO --> ESC[ESC + thrusters]
  PICO --> SENS[pH, temps, RH, flow, battery V/I]
  PICO --> ACT[reel, pump, fan, tower]
  RC[RC receiver] --> PICO
  ESTOP[E-stop SB1] --> PICO
  ESTOP -->|relay coils| ESC
  BR -->|/lakerover/telemetry| MIS
```

## ROS 2 node graph

| Node | Subscribes | Publishes | Rate |
|---|---|---|---|
| lakerover_bridge | `/lakerover/cmd` (Twist), `/lakerover/action` (String) | `/lakerover/telemetry`, `/lakerover/events` (String JSON) | telemetry 5 Hz, heartbeat 5 Hz, cmd 10 Hz |
| lakerover_gps | - | `/lakerover/gps` (String JSON) | 2 Hz |
| lakerover_perception | depth Image, `hobot_dnn_detection` (ai_msgs/PerceptionTargets) | `/lakerover/perception` (String JSON) | depth frame rate |
| lakerover_mission | telemetry, gps, perception, `/lakerover/mission_cmd` | `/lakerover/cmd`, `/lakerover/action`, `/lakerover/mission_status` | 5 Hz |

Compute allocation: StereoNet and YOLO on the BPU (TROS `hobot_stereonet`, `dnn_node_example`); fusion, mission and bridge on the CPU (Python); real-time control on the Pico.
Messages are JSON in `std_msgs/String` to avoid custom interface packages (faster to build and debug); typed messages are a candidate for a later version.
