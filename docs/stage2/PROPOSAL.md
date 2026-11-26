# LakeRover — Stage 2 Proposal

> *Dari Tasik ke Data. Dari Data ke Tindakan.* — From Lake to Data. From Data to Action.

**Participant:** Mohd Razif (Cikgu Siber, EDUCOGATOR) · **Board:** D-Robotics RDK X5 8GB · **Challenge:** Robotics Dream Keeper Challenge 2026 Winter, Stage 2 (Build)

Related documents: [Architecture](ARCHITECTURE.md) · [Engineering plan](ENGINEERING_PLAN.md) · [3D design](DESIGN_3D.md) · [Roadmap](../../ROADMAP.md) · [Stage 1 evidence](../stage1/)

---

## 1. Problem

Freshwater pollution increasingly threatens Malaysian lakes and reservoirs, yet **location-specific pollution data is scarce**. Most local studies report concentrations at a handful of fixed stations, which makes it hard to pinpoint hotspots, compare dry and wet seasons, or decide where to act.

Perak shows why this matters:

- Freshwater fisheries and aquaculture are a major part of the state's agricultural economy, and reservoirs such as Bukit Merah, Chenderoh and Raban support both fishing communities and drinking water.
- Microplastics have been found at a drinking-water intake on the Perak River [1], and Malaysia has been reported among the countries with the highest estimated dietary microplastic intake, much of it from fish [2].
- A raw-water transfer from the Perak River to Bukit Merah is being planned, and the national Water Sector Transformation 2040 (AIR 2040) plan calls for better water-resource data and technology [3].

From the literature I reviewed, the gaps a field robot can actually help close are **spatial coverage** (samples tied to an exact location) and **repeatable, long-term monitoring** (the same route, sampled again across seasons). Laboratory analysis remains essential: LakeRover does not replace the lab; it feeds the lab better-located samples.

## 2. Concept

**LakeRover** is a small autonomous surface vessel that travels to sampling stations on a lake, avoids obstacles with on-board AI, collects a 500 ml water sample at each station, measures pH on the spot, and logs where and when every sample was taken (GPS position and UTC time). Samples go to a university laboratory partner for analysis, so each lab result comes with a location and a timestamp.

## 3. Operating scenario and constraints

**Development and test site:** the school swimming pool, with Wi-Fi from the pump house, a strong water pump to simulate current and floating objects to simulate debris. **Target site after the challenge:** freshwater reservoirs in Perak.

| Constraint | Impact on the design |
| --- | --- |
| Heat and direct sun (SoC reached 64.5 °C on the desk in Stage 1) | Sealed IP67 enclosure with fan and sun shade; temperature in telemetry; stop the mission above a threshold |
| Water around electronics | Splash-proof layout, rinse after pool tests, spare stereo camera available |
| Reflective water surface | Stereo depth is used only for objects above the water; readings on the surface are filtered out |
| Limited network on site | Control never depends on Wi-Fi: RC link and on-board failsafes keep the boat safe |
| GPS is not precise enough to navigate a 25 m pool | GPS geotags and timestamps every sample; navigation in the pool is vision-based; GPS waypoint navigation is the lake-phase upgrade |
| Limited energy on the water | 12.8V LiFePO4 battery with a built-in BMS; two small solar panels demonstrate, as a proof of concept, that solar charging can feed the battery (a full-scale rover would need higher-power panels) |
| Time (final demo by 15 Dec 2026) and a school budget | Reuse owned parts (RDK X5, stereo camera, Robo Pico, Pico 2, flow sensor, GPS module, pH sensor, hobby RC set, two small solar panels); clear stretch goals |

## 4. Users and interaction

| User | Need | How they interact |
| --- | --- | --- |
| Researchers and laboratory partners | Samples with reliable location, time and volume | Receive labelled cartridges and a sample log (CSV) |
| Teachers and STEM students | A hands-on, understandable robotics and environmental platform | Run pool missions, read the open-source code, extend the sensors |
| Water and environmental agencies (future) | Hotspot maps and repeat surveys | Read mission reports and maps |

**Operator interaction:** the operator plans the stations, starts the mission, monitors live status (mode, battery, sample progress, alerts) and can take over at any time with the RC transmitter. A companion tablet app shows the live status and sends mission-level commands (start, pause, take sample, stop) through a documented WebSocket API ([APP_API.md](../APP_API.md)); driving always stays on the RC transmitter, and the boat stays safe if the app disconnects.

## 5. Core capabilities

**Perception (RDK X5, BPU-accelerated)**

- Stereo depth (StereoNet) to measure the distance to objects above the water, such as branches, floating debris, pool walls and other boats
- YOLO object detection for visible floating debris and people near the work area
- Fusion of detections with stereo depth, so each detected object has a range and bearing (used for obstacles and for floating station markers)
- Flow-sensor feedback to confirm the sampled volume
- GPS position and UTC time for every sample, and an in-situ pH reading taken while the rover holds station

**Decision (RDK X5)**

- Mission manager: station sequence, when to stop and when to sample
- Obstacle monitor with distance zones: continue, slow and steer away, or stop and reverse
- Health monitor: battery, SoC temperature, link status, sample faults

**Actuation (Pico 2 on a Cytron Robo Pico, real-time)**

- Two bidirectional thrusters with skid steering
- 12V sampling pump that stops automatically at 500 ml
- Every failsafe lives on the Pico: if the RDK X5 stops sending commands for 500 ms, or the RC link is lost for 300 ms, the thrusters go to neutral
- The operator can take over at any time: moving the RC sticks overrides autonomous commands

**Use case: a branch in the path.** Stereo depth reports an object above the water 4 m ahead, slightly to the left. LakeRover does not need to know it is a branch: anything above the surface in the travel corridor is an obstacle. Between 2 and 5 m it slows and steers toward the side with more free space; under 2 m it reverses briefly (a boat has no brakes) and stops. If the thrusters' current spikes, as when something is caught in a propeller, the Pico stops them.

## 6. Innovation compared with a stock demo

| Stock RDK demo | LakeRover |
| --- | --- |
| Detects objects on a desk | Uses perception to keep a real vessel safe on water |
| Output is a screenshot | Output is a **physical, located, timestamped water sample** that a laboratory analyses |
| One model at a time | Two BPU workloads running together (stereo depth + YOLO) next to real-time control |
| Safety not considered | Layered safety: RC override, controller watchdog, e-stop, sample-pump faults |

Further points:

- **Low-cost, education-friendly stack:** RDK X5 for AI, a Malaysian-made Cytron Robo Pico with a Pico 2 for real-time control, and open-source firmware written for students to read.
- **Honest scope:** cameras detect visible debris; the on-board pH reading is a field indicator; microplastics and detailed water chemistry are measured by the laboratory.
- **Stretch goal (zero-shot surface classification):** run a quantized CLIP image encoder on the BPU to label frames with text prompts such as "algae bloom on lake surface" or "plastic bottle floating on water", without training a new model. It is attempted only if a compiled model is available in time; its accuracy on water scenes will be tested, not assumed.

## 7. Measurable success targets

Targets build on Stage 1 measurements (StereoNet 640×352 at 15.98 FPS on the BPU; SoC 64.5–65.8 °C on the desk) and will be verified in pool tests.

| Target | Value | How it is measured |
| --- | --- | --- |
| Debris and obstacle detection | YOLO ≥ 15 FPS on the BPU | Node FPS log during the demo |
| Concurrent BPU workloads | Stereo depth and YOLO both ≥ 10 FPS at the same time | Logs of both nodes plus a benchmark table |
| Obstacle response | Stops with ≥ 0.5 m clearance from an object approached at pool speed, 9 of 10 trials | Timed video with a marked object |
| Control-link failsafe | Thrusters neutral within 500 ms of losing the RDK X5 link, and within 300 ms of losing RC | Video with an on-screen timer; Pico event log |
| Sample volume | 500 ml ± 5% | Flow-sensor count checked with a measuring jug, 5 trials |
| Mission success | ≥ 8 of 9 station visits reached and sampled (3 runs of a 3-station pool mission) | Mission log |
| Thermal | SoC < 80 °C after 30 minutes inside the closed enclosure | Temperature telemetry |
| Sample geotag | Every sample record carries a GPS fix and UTC time; measured error is reported (lake-phase target < 3 m) | Sample log compared with a known reference point |
| In-situ pH | Within ± 0.3 pH of a reference after two-point calibration | Comparison with buffer solutions and a pool test kit, 5 readings |

## 8. Phases

| Phase | Where | Scope |
| --- | --- | --- |
| **Competition (to 15 Dec 2026)** | School pool | RC driving, vision-based obstacle response, autonomous approach-and-sample at marked stations, tablet operator interface, full safety layer, benchmarks, demo video |
| **After the challenge** | Perak reservoirs | GPS waypoint navigation (upgrade path: ArduPilot Rover), long-range RC link, more water-quality probes, 4G and LoRa telemetry, laboratory sampling campaigns with students |

## 9. Risks (summary)

The top five risks, with triggers, mitigations and fallbacks, are in the [engineering plan](ENGINEERING_PLAN.md). In short: parts arriving late, water ingress and heat, unstable power when the thrusters start, unreliable stereo depth on the water surface, and loss of the control link.

---

## References

1. Hassan, I., Sethupathi, S., Bashir, M. J. K., Ahmad, A. L., Parthasarathy, P. (2025). *Tracking microplastics at the source: a comparative study of fluorescent and FTIR microscopy at a drinking water intake in the Perak River, Malaysia.* *Environmental Monitoring and Assessment*, published 30 May 2025. https://doi.org/10.1007/s10661-025-14127-x
2. Zhao, X., You, F. (2024). Microplastic human dietary uptake from 1990 to 2018 grew across 109 major developing and industrialized countries but can be halved by plastic debris removal. *Environmental Science & Technology*, 58(20), 8709–8723. https://doi.org/10.1021/acs.est.4c00010
3. Ministry of Energy Transition and Water Transformation (PETRA). *Water Sector Transformation 2040 (AIR 2040)*, launched 29 October 2024. Launch reported by Bernama: https://bernama.com/misc/rss/news.php?id=2357799
