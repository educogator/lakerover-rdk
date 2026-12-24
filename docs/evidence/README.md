# Hardware evidence, 16 Dec 2026

> Update: two concurrent AI workloads and the 60 s benchmark were completed on 24 Dec 2026. See [2026-12-24](2026-12-24/README.md). The page below is the record from 16 Dec.

All items below were captured on the real rover hardware (RDK X5 + Pico 2 W on a Cytron Robo Pico) on the night of 15-16 Dec 2026. Nothing here is simulated. Private network details were cropped out of the screenshots.

## What was proven

| # | Evidence | What it shows |
|---|----------|---------------|
| 1 | [01_camera_i2c_detect.png](01_camera_i2c_detect.png) | Both stereo camera sensors detected on the RDK X5 over I2C: 0x32 on bus 4 and 0x30 on bus 6 (bus assignment is swapped compared with Stage 1, after the camera cables were re-seated; the depth ordering is still correct, see item 3). |
| 2 | [02_stereonet_live_depth.png](02_stereonet_live_depth.png) | StereoNet (hobot_stereonet, DStereoV2.0) running live on the BPU with the MIPI stereo camera, shown in the TogetheROS web display. On-screen overlay: FPS 9.96, BPU 74%, CPU 86%. |
| 3 | [03_stereonet_live_hand_test.png](03_stereonet_live_hand_test.png) | Same pipeline, hand placed close to the camera. Near regions turn warm (red/yellow) and far regions stay blue, so the left/right orientation is correct. Overlay: FPS 10.20, BPU 70%, CPU 93%, SoC 58.4 C. |
| 4 | [04_uart_telemetry_ping_ack.png](04_uart_telemetry_ping_ack.png) | Real Pico 2 firmware talking to the RDK X5 over UART (115200 8N1, /dev/ttyS1). Telemetry `$TLM` lines at about 5 Hz, a `$PING` sent by the RDK and answered with `$ACK,PING,1` by the Pico. Raw capture: [uart_proof.log](uart_proof.log). |
| 5 | [05_ros2_bridge_nodes_topics_telemetry.png](05_ros2_bridge_nodes_topics_telemetry.png) | The `lakerover_bridge` ROS 2 node running on the RDK X5, publishing `/lakerover/telemetry` and `/lakerover/events`, with `hb_age` of 81 ms and 155 ms (heartbeat from the X5 reaching the Pico). Raw capture: [ros2_proof.log](ros2_proof.log). |

## UART link statistics (item 4, 10 s capture)

- 50 consecutive `$TLM` lines, sequence numbers 1420 to 1469, none missing (about 5 Hz).
- 1 `$ACK,PING,1` reply to the `$PING` from the RDK.
- Pico state `FAILSAFE`, `$EVT,ESTOP,open` repeated every 2 s. This is the expected behaviour because the emergency stop and RC receiver are not wired yet; the Pico keeps thrusters at 0 and the tower light red.

## Measured numbers (read from the on-screen overlay, not from bench_node)

| Model | Input | Camera | FPS | BPU | CPU | SoC temp |
|-------|-------|--------|-----|-----|-----|----------|
| StereoNet DStereoV2.0 | 640x352 NV12 | live MIPI stereo | 9.96 to 10.20 | 70 to 74% | 86 to 93% | 49.6 to 58.4 C |

Stage 1 recorded 15.98 FPS for StereoNet with a lighter setup. The lower figure here has not been investigated; the web visualisation pipeline and high CPU load are suspects. A proper table from `lakerover_perception bench_node` (60 s, two concurrent workloads) is still to do.

## Not yet done or not tested on hardware

- Power system and emergency stop wiring (the Pico is powered from USB for these tests, no thrusters, relays or pump connected).
- RC receiver, thruster control, mission runs, GPS, water-quality sensors (telemetry fields are `null` because nothing is connected or calibrated; the firmware never fakes values).
- Two AI workloads running at the same time (StereoNet plus YOLO) and the 60 s benchmark.
- Camera calibration. Depth values shown on screen look too small in absolute terms, so only the relative depth ordering is claimed.
