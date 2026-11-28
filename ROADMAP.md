# LakeRover Roadmap

Robotics Dream Keeper Challenge 2026 Winter · RDK X5 · Final demo by 15 December 2026

Status: ✅ done · 🔄 in progress · ⬜ planned

## Stage 1: Ignite (1–10 Nov) ✅

- ✅ Flash RDKOS 3.5.0, SSH over Wi-Fi
- ✅ Stereo camera on MIPI CSI, StereoNet at 15.98 FPS on the BPU
- ✅ YOLO object detection live on the board
- ✅ README, Discord check-in, showcase PR

## Stage 2: Build (11–26 Nov) 🔄

**M1: Design documents (by 17 Nov)**

- ✅ [Proposal](docs/stage2/PROPOSAL.md)
- ✅ [Architecture](docs/stage2/ARCHITECTURE.md): data flow, module table, compute allocation, ROS 2 graph
- ✅ [Engineering plan](docs/stage2/ENGINEERING_PLAN.md): BOM, schedule, top five risks, repository structure
- ✅ [3D design](docs/stage2/DESIGN_3D.md): dream product and full-scale prototype modelled in Reality Composer on iPad (19–25 Nov), with a power and electronics schematic for building the prototype
- 🔄 Order parts: thrusters with ESCs, power distribution and pump ordered 14–15 Nov; RC set reused; LiFePO4 battery (24Ah) chosen 25 Nov; 5V/5A buck converter, e-stop button and the climate parts (temperature probes, humidity sensor, fan MOSFET, breather vent, heat spreader) pending

**M2: First working pieces (by 24 Nov)**

- ⬜ Pico 2 firmware: UART protocol, ESC PWM, RC pulse capture and modes, watchdog failsafes, flow counting (bench, props off)
- ⬜ RC failsafe bench test: transmitter off → thrust neutral within 300 ms
- ⬜ GPS fix outdoors and two-point pH calibration on the bench
- ⬜ `lakerover_msgs` and `pico_bridge` on the RDK X5
- ⬜ [App API](docs/APP_API.md) contract, `app_gateway` and a mock gateway for app development
- ⬜ Benchmark: StereoNet and YOLO running together (FPS, BPU %, SoC temperature)
- ✅ 3D design models on iPad (Reality Composer), 19–26 Nov: dream product and prototype at real scale, with the sampling system and the power and signal schematics for the build ([3D design](docs/stage2/DESIGN_3D.md))
- ⬜ Confirm topic names with `ros2 topic list`
- ⬜ Stage 2 Discord post and updated showcase PR

## Stage 3: Launch (27 Nov – 15 Dec) ⬜

**M3: Boat floats (by 3 Dec)**

- ⬜ Hull, enclosure, power wiring, e-stop
- ⬜ Climate control on the Pico 2: box, hot-spot and battery temperature, humidity, fan with hysteresis, thermal thrust limit; fan test with a hair dryer, props off ([architecture](docs/stage2/ARCHITECTURE.md#thermal-and-climate-management))
- ⬜ Prototype health-check tablet app (battery, links, faults, pump flow, box and battery temperature), used to check each wiring step
- ⬜ Update the prototype model to as-built and compare it with photos of the real wiring
- ⬜ Status tower light (obstacle zone by blinking, faults steady) wired through MOSFETs and tested on the bench, including the red-on-hang failsafe and the `LED` message
- ⬜ Splash test of the empty enclosure, then dry-dock test
- ⬜ First pool run on RC only

**M4: Safe autonomy in the pool (by 9 Dec)**

- ⬜ `obstacle_monitor`, `target_fusion` (detections + depth) and `mission_manager`
- ⬜ Obstacle response: 10 trials, ≥ 0.5 m clearance
- ⬜ Failsafe tests: RDK X5 link lost (< 500 ms), RC lost (< 300 ms), e-stop
- ⬜ Flow calibration and sampling: 500 ml ± 5%, 5 trials
- ⬜ Sample records with GPS position, UTC time and pH

**M5: Final demo (by 15 Dec)**

- ⬜ 3-station mission runs (3 runs), 30-minute thermal test (box air, hot spot, battery and chip temperature logged with the fan on)
- ⬜ Tablet operator interface live at the pool
- ⬜ Final benchmark table and demo video
- ⬜ Final documentation and showcase PR

## After the challenge

- GPS waypoint navigation (ArduPilot Rover upgrade path) and a long-range RC link
- Lake trials in Perak reservoirs with a university laboratory partner
- More water-quality probes, 4G and LoRa telemetry
- GPS map view in the tablet app
- Companion tablet app for the final product (dream product), presented with the final project
- Student workshops using the open-source code
