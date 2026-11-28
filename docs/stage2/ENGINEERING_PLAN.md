# LakeRover — Stage 2 Engineering Plan

Related documents: [Proposal](PROPOSAL.md) · [Architecture](ARCHITECTURE.md) · [3D design](DESIGN_3D.md) · [Roadmap](../../ROADMAP.md)

## 1. Bill of materials

Status: ✅ owned · 📦 ordered or paid, not yet received · 🛒 to buy. Costs are in MYR; figures marked "est." are estimates and will be replaced with receipts. Statuses were synced from the live purchase checklist on 28 Nov.

### Compute and sensing

| # | Item | Qty | Supplier / SKU | Voltage / interface | Status | Cost (MYR) |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | D-Robotics RDK X5, 8GB | 1 | D-Robotics (challenge kit) | 5V/5A USB-C | ✅ | — |
| 2 | RDK Stereo Camera (dual SC230AI) | 2 | D-Robotics (one is a spare, won in the office-hour lucky draw) | MIPI CSI ×2 per camera | ✅ | — |
| 3 | microSD card 64 GB A2 | 1 | MakerDisk | — | ✅ | — |
| 4 | Raspberry Pi Pico 2 (RP2350) | 1 + 1 spare | Cytron | 3.3V logic | ✅ | 30 est. |
| 5 | Cytron Robo Pico carrier board | 1 | Cytron | VIN 3.6–6V; servo headers GP12–15; Grove ports | ✅ | — |
| 6 | YF-S201 Hall-effect flow sensor, G1/2 | 1 | Local | 5V supply, pulse output through a 10k/20k divider to 3.3V | ✅ | — |
| 7 | Power module, 30V 90A, XT60 (APM/Pixhawk type) | 1 | Shopee (local seller) | Battery voltage and current as analog signals to the Pico ADC; 5.3V BEC for the controller | ✅ | 26.40 |
| 8 | GPS module (NMEA output) | 1 | Owned | USB to the RDK X5 (direct or through a USB-to-serial adapter); geotag and UTC time for samples | ✅ | — |
| 9 | pH sensor: probe + analog amplifier board | 1 | Owned | 5V supply; analog output to Pico ADC GP28 (divider if above 3.3V) | ✅ | — |
| 10 | pH buffer solutions (pH 4 and pH 7) | 1 set | Shopee / aquarium shop | Two-point calibration | 🛒 | 10 est. |

### Propulsion, control and sampling

| # | Item | Qty | Supplier / SKU | Voltage / interface | Status | Cost (MYR) |
| --- | --- | --- | --- | --- | --- | --- |
| 11 | Underwater thruster 2838 350KV, 1 CW + 1 CCW, with 2× 30A bidirectional ESC | 1 set | AliExpress (U-Angel-1988 store) | 3S/4S; servo PWM, neutral 1500 µs; no BEC; max 6A per thruster at 12V (supplier-confirmed); ordered, expected about 3 Dec | 📦 | 245 est. |
| 12 | 2.4 GHz hobby RC transmitter + PWM receiver | 1 set | Reused from a mini sumo robot | 5V; servo PWM channels to Pico GPIO | ✅ | — |
| 13 | 12V DC diaphragm pump, R385 class (about 1.6 L/min, 0.5A) | 1 | Cytron | 12V; flow rate inside the YF-S201 measuring range | ✅ | 55 est. |
| 14 | Logic-level MOSFET module (D4184) + Schottky flyback diode (1N5822) | 1 | Shopee (TechMakers) + Cytron | 3.3V gate signal, 12V load; diode across the pump | ✅ | 8.50 |
| 15 | Silicone hose (8 mm ID planned; confirmed against the pump nozzle outer diameter before cutting), 2× brass G1/2 female hose-barb adapters, hose clips, PTFE tape, 4× 500 ml bottles | 1 set | Shopee + local hardware store | Adapters fit the YF-S201 G1/2 male threads | ✅ | 40 est. |
| 16 | Emergency stop button, 22 mm, IP65, 1NC (ATOMS LA115) | 1 | Shopee (local seller) | Normally closed to Pico GP7 | ✅ | 8.80 |

### Power and safety

| # | Item | Qty | Supplier / SKU | Voltage / interface | Status | Cost (MYR) |
| --- | --- | --- | --- | --- | --- | --- |
| 17 | LiFePO4 battery 12.8V 24Ah (308 Wh) with built-in BMS, 24A continuous per seller (QualFull GTB-LT-12.8-24) | 1 | Shopee (Solar Power Shop) | 10–14.6V; about 180×77×170 mm, 2.25 kg; ordered 28 Nov, arrives in about 3 days | 📦 | 225 |
| 18 | Solar panels, 10W each (Vmp 17.5V, Imp 0.58A, Voc 21.24V, Isc 0.68A), wired in parallel; lightweight panels of the same power and size planned | 2 | Owned | Proof of concept only; production would need higher-power panels | ✅ | — |
| 19 | Solar charge controller 10A, 12V/24V (type 10I) | 1 | Owned | Lithium or adjustable setting to confirm; charge limit 14.6V at most, equalize off | ✅ | — |
| 20 | MC4 inline PV fuse connector, 5A, IP67 | 1 | Shopee (SUMRET) | Panel → charge controller | ✅ | 18.73 |
| 21 | Battery disconnect switch, marine type, M10 studs | 1 | Shopee (local seller) | Main on/off after the main fuse | ✅ | 20.89 |
| 22 | Waterproof inline blade fuse holders | 2 | Shopee | 20A main fuse; 10A charge-controller fuse | ✅ | 13.22 |
| 23 | 6-way ATO blade fuse box + fuses | 1 | Shopee (local seller) | ESC 10A ×2, RDK X5 buck 5A, pump 3A, tower light 1A, 1 spare | ✅ | 14.95 |
| 24 | Buck converter 12V/24V → 5V 10A, IP68, input 8–36V (Szwengao), 2 pieces (one spare) + USB-C pigtail 25 cm | 2 + cable | Shopee (Szwengao) + Cytron | Powers the RDK X5 (needs 5V/5A). Output measured at 5.0–5.2V, then under a 2–3A load for 10 minutes, before the RDK X5 is connected; 470–1000 µF and 100 nF at the output; 5A fuse at the input; short cable limits voltage drop | ✅ | 62 est. |
| 25 | Lever connectors (Wago 221, 5-way) for the common ground | 2 | Shopee | — | ✅ | 10 est. |
| 26 | Ring terminals M10, insulated faston 6.3 mm, XT60 pairs | 1 set | Shopee / owned | 14AWG main wiring | ✅ | 17 est. |
| 27 | KUAIQU bench power supply | 1 | — | Bench tests at 5.10V / 5.5A; supervised CC/CV battery charging at 14.4V | ✅ | — |

### Hull and enclosure

| # | Item | Qty | Supplier / SKU | Voltage / interface | Status | Cost (MYR) |
| --- | --- | --- | --- | --- | --- | --- |
| 28 | Twin-hull (catamaran) frame: 2× PVC pipe 160 mm outer diameter × 3 ft (about 0.91 m), a rounded red nose cap and a stern cap on each hull, fasteners | 1 set | Local hardware store | Hull sizing check below | ✅ | 80 est. |
| 29 | IP67 junction box (about 250×200×100 mm) + cable glands | 1 | Local electrical store / Cytron | — | ✅ | 65 est. |
| 30 | 5V fan 40 mm + sun shade | 1 | Cytron | 5V; switched and controlled by the Pico 2 through item 39 | ✅ | — |
| 31 | Grove-to-female cables, resistor kit, silicone wire 14AWG/22AWG, heat shrink, crimp tool | 1 set | Cytron / owned | — | ✅ | 17 est. |
| 32 | DC gear motor 6V, 20 RPM, 5 kg·cm (tube reel) + spool | 1 | Owned | 6V rated, run from the 5.3V rail | ✅ | — |
| 33 | Sampling tube, 1 m, with weighted end | 1 | Local | — | ✅ | est. |
| 34 | Sample bottle, 1 L, mounted outside the electronics box | 1 | Local | A leak cannot reach the electronics and the fill can be watched; larger than the 500 ml target so the pump suction can be tested | ✅ | est. |
| 35 | u-blox NEO-6M GPS module with active antenna | 1 | Owned | 3.3V TTL, 9600 baud | ✅ | — |
| 36 | USB-to-serial adapter, 3.3V TTL (for the GPS) | 1 | Local | USB | ✅ | 10 est. |

**Hull sizing check (28 Nov, estimate).** Two 160 mm PVC pipes of 0.91 m give about 37 kg of buoyancy when fully submerged. The boat is estimated at 16–17 kg (battery 2.25 kg, electronics box and electronics 2.2 kg, bottles and tube about 2.4 kg, hulls and caps about 5.5 kg, the rest frame, panel, pump and wiring), so it floats about 46 % submerged with a draft near 75 mm and about 20 kg of reserve buoyancy. 4" (110 mm) pipes would be more than 80 % submerged and are not used; 2.5 ft hulls would be 53 % submerged. A rounded nose matters: a flat end cap roughly triples the drag at 0.5 m/s (about 2.5 N against 0.8 N). With hulls 0.55 m apart and 3–7 N per thruster, a turn on the spot takes roughly 4–7 s per full circle. All of these are replaced by a weighing and a float test in Stage 3.

### Climate control (box temperature, humidity and fan)

Added 27 Nov. Design in [architecture, thermal and climate management](ARCHITECTURE.md#thermal-and-climate-management). Prices are estimates until bought.

| # | Item | Qty | Supplier / SKU | Voltage / interface | Status | Cost (MYR) |
| --- | --- | --- | --- | --- | --- | --- |
| 37 | DS18B20 waterproof temperature probe (stainless tube, about 1 m cable) | 4 (1 spare) | Local / Shopee | 3.3V 1-Wire on one GPIO (GP16) with a 4.7 kΩ pull-up from the resistor kit; box air, hot spot, battery case | 📦 | 27 est. |
| 38 | SHT31 temperature and humidity module (GY-SHT31-D, 12 × 10 mm) | 1 | Owned | 3.3V I2C1 (GP2, GP3), address 0x44; wires soldered to the pads; small 3D-printed case planned | ✅ | — |
| 39 | Logic-level MOSFET module (D4184 type) for the fan | 1 | Shopee (TechMakers) / Cytron | 3.3V gate (GP17), fan on the 5.3V rail | ✅ | 6 est. |
| 40 | IP67 breather vent with PTFE membrane, M12 | 1 | Shopee | One extra gland hole; lets the box breathe through temperature swings without letting water in | ✅ | 10 est. |
| 41 | Silica-gel desiccant packs (rechargeable) | 1 set | Local | Inside the box; dried before each test day | ✅ | 5 est. |
| 42 | Aluminium plate 2 mm, about 100×100 mm, + thermal pads | 1 set | Local hardware store / Shopee | Heat spreader between the RDK X5 heatsink and a box wall | ✅ | 15 est. |
| 43 | RDK X5 heatsink with 5V fan (board fan header) | 1 | Shopee / Tindie | Only if the board has no active cooling yet; optional, not counted in the total | 🛒 | 35 est. |

### Wiring, connectors and consumables

Added 28 Nov from the wire list audit (items 53 and 54 from the purchase audit). Lengths are estimates: measure on the 3D model or the hull before buying. Check what items 22, 23, 26, 29 and 31 already include before ordering these.

| # | Item | Qty | Supplier / SKU | Voltage / interface | Status | Cost (MYR) |
| --- | --- | --- | --- | --- | --- | --- |
| 44 | Silicone wire 12 AWG, red and black, 1 m each | 1 set | Shopee / Cytron | Battery → disconnect switch → power module → fuse box | ✅ | 12 est. |
| 45 | Silicone wire 14 AWG, red and black 2 m each, plus 2 m of 3-colour (thruster leads) | 1 set | Shopee / Cytron | ESCs, thrusters, charge controller → battery | ✅ | 25 est. |
| 46 | Silicone wire 18 AWG, red and black, 1 m each | 1 set | Shopee / Cytron | Buck converter input and output (up to 5A, 5A fuse), pump, 5.3V rail. The 22 AWG 6-colour kit in item 31 covers the signal wires | ✅ | 7 est. |
| 47 | Spare blade fuses (20A, 10A ×3, 5A ×2, 3A ×2) | 1 set | Shopee | For fuse holders and fuse box; keep spares for tests | 📦 | 8 est. |
| 48 | MC4 connector pairs ×2 and 2 m solar cable 4 mm² | 1 set | Shopee | Panel → 5A fuse → charge controller | ✅ | 15 est. |
| 49 | Cable glands assorted PG7 / PG9 / PG11 (about 14) | 1 set | Local electrical store / Shopee | About 11 cable entries (2 thrusters, pump, reel motor, solar, battery, pH probe, GPS antenna, battery temperature probe, e-stop, spare) plus the breather vent; match each cable diameter | ✅ | 16 est. |
| 50 | Ring terminals M6, M8 and M10 for 12–14 AWG | 1 set | Shopee | Battery terminals (size to confirm on the battery), switch studs | ✅ | 6 est. |
| 51 | Zip ties, spiral wrap, marine sealant, double-sided tape | 1 set | Local | Assembly | ✅ | 15 est. |
| 52 | Flexible ETFE solar panel 50W, 18V (optional; replaces the 2× 10W panels) | 1 | Shopee (ECOPower.MY) | About 3A, MC4; only one panel, because two would exceed the 5A fuse; check size and Vmp, Voc and Isc with the seller first | 🛒 | 139 est., optional |
| 53 | Stainless screws, nuts and standoffs (M3, M4), cable clips | 1 set | Local hardware store | Electronics plate, aluminium heat spreader, camera and GPS mounts | ✅ | 15 est. |
| 54 | Floating retrieval rope, 10 m, with a hook | 1 | Local | Pull the boat back if the thrusters fail during a pool test | ✅ | 8 est. |

### Status indication (tower light)

Added 28 Nov. A red / yellow / green light that can be read from across the pond. Blinking shows the obstacle state (green clear, yellow avoiding, red about to hit); a steady light shows a fault (yellow warning, red failure). The Pico 2 drives it, so it keeps working when the RDK X5 is off. The patterns are in the [architecture](ARCHITECTURE.md#status-tower-light-planned).

| # | Item | Qty | Supplier / SKU | Voltage / interface | Status | Cost (MYR) |
| --- | --- | --- | --- | --- | --- | --- |
| 55 | LED tower light, red / yellow / green, 12–24V DC (INRO type, 5 wires; buzzer wire left unconnected, switch set to steady) | 1 | Shopee | 12V from the fuse box through a 1A fuse; one MOSFET channel per colour; IP rating not stated, so joints are sealed and the cable enters through a gland | 🛒 | 55 est. |
| 56 | Logic-level MOSFET module, 4 channels (3 for the tower light, 1 spare) | 1 | Shopee / Cytron | 3.3V gate signals from Pico GPIO; pins confirmed on the Robo Pico before wiring | 🛒 | 8 est. |
| 57 | Blade fuse 1A | 2 | Shopee / auto shop | Tower-light circuit, uses the spare slot of the fuse box | 🛒 | 3 est. |

**New spending so far: about MYR 1,235** (owned parts excluded; about MYR 63 of it is the climate parts, items 37–42, about MYR 104 is wiring and consumables, items 44–51, about MYR 23 is fasteners and a retrieval rope, items 53–54, and about MYR 66 is the status tower light and its driver, items 55–57). Items 43 (heatsink fan) and 52 (50W panel) are optional and not counted. A live purchase checklist with prices is kept outside the repository and synced into this table.

### Power budget (12.8V bus)

| Load | Typical | Peak | Basis |
| --- | --- | --- | --- |
| RDK X5 via 5V/5A buck | 10 W | 25 W | 5V/5A supply rating |
| Robo Pico, RC receiver, GPS, pH and flow sensors, climate sensors and enclosure fan | 3 W | 4.5 W | Estimate; the fan is 5V × 0.2A = 1 W |
| Two thrusters | 40 W | 150 W | Supplier: max 6A each at 12V; firmware caps output at 60% for pool tests |
| Sampling pump | 6 W | 6 W | 12V × 0.5A, runs about 20 s per 500 ml sample |
| **Total** | **about 59 W** | **about 186 W (15A)** | Main fuse 20A |

At the typical load, each 100 Wh of battery gives roughly 1.7 hours, so the 308 Wh battery should give about 4–5 hours of use before the low-voltage shutdown. The two small solar panels are a proof-of-concept model: they demonstrate that solar power can enter the system and charge the battery, but their output (a few watts) is far below the typical load. A production rover would need higher-power panels. Real current draw, runtime and solar contribution will be logged from the power module in Stage 3.

---

## 2. Schedule

Full milestone list in [ROADMAP.md](../../ROADMAP.md).

| Dates (2026) | Stage | Work |
| --- | --- | --- |
| 11–17 Nov | Stage 2 | Proposal, architecture, engineering plan, roadmap; parts ordered (14–15 Nov) |
| 18–25 Nov | Stage 2 | Parts arrive; Pico 2 firmware on the bench (props off); RC failsafe test; `pico_bridge` + `lakerover_msgs`; `app_gateway` + mock gateway; first two-model BPU benchmark; 3D design models (dream product and prototype) with the power and electronics schematic, designed 19–25 Nov; Stage 2 post and showcase PR |
| 27 Nov – 3 Dec | Stage 3 | Build the hull and enclosure following the prototype model; wire power; update the model to as-built; dry-dock tests with the climate sensors and fan; first float test in the pool (RC only) |
| 4–9 Dec | Stage 3 | Obstacle response, failsafe tests and sampling tests in the pool; tune and record measurements |
| 10–15 Dec | Stage 3 | Full mission runs, final benchmarks, demo video, final documentation and PR |

### Operator app integration (gateway, API 1.2)

The tablet app is built separately; the rover side only has to meet [APP_API.md](../APP_API.md) v1.2. Work is split into four steps, each checked before the next.

| Step | Work | Done when |
| --- | --- | --- |
| A | App connects read-only to `tools/mock_gateway.py` (`mission`, then `failsafe` scenarios) | Telemetry, events and records appear; unknown fields and message types are ignored |
| B | App sends commands (start, pause, resume, stop, take sample) with `ack` handling | Each command shows accepted or refused with the reason |
| C | A physical tablet connects to the real RDK X5 on the pool Wi-Fi | Unplugging Wi-Fi greys values within 2 s and reconnects; a gateway restart keeps record ids; a wrong token is refused with code 4401; client isolation on the pool network is checked first |
| D | API 1.1 and 1.2 fields drive the app (`capabilities`, `run_id`, `speed_mps`, `climate`) | The app runs single-layer sampling and hides controls the prototype cannot honour |

### 3D design models (Reality Composer on iPad)

Two real-scale (1:1) models were designed on an iPad in Apple Reality Composer between 19 and 25 November, so every part can be checked for fit before anything is cut, glued or wired.

| Model | What it shows | Used for |
| --- | --- | --- |
| Dream product | The full-scale rover design target: the [full architecture](ARCHITECTURE_FULL.md) with an ArduPilot flight controller and higher-power solar panels | Showing where the project can go after the challenge |
| Prototype | The boat built in Stage 3: catamaran hull, IP67 electronics box, battery bay, two thrusters, pump and flow sensor, GPS, stereo camera and the proof-of-concept solar panels | Build reference: fit checks and wiring |

- Real part dimensions are used wherever the part is known (for example the 250×200×100 mm electronics box and the 180×77×170 mm 24Ah battery). The model is where the battery location is decided.
- The prototype model carries the **power and electronics connection schematic**: the power chain (battery, 20A main fuse, disconnect switch, power module, blade fuse box, ESCs, 5V buck, pump) and the signal links (RC receiver, ESC PWM, UART, GPS, flow sensor, pH). The physical build follows this one schematic. It is drawn from the power section of [ARCHITECTURE.md](ARCHITECTURE.md); if the two differ, both are corrected.
- Deliverables: `.usdz` exports and PNG views of each model in `docs/design/` (a link is used instead if a file is too large for the repository).
- Stage 3: after the wiring is done, the prototype model is updated to as-built and compared with photos of the real wiring in `docs/wiring/`.

---

## 3. Top five risks

| # | Risk | Trigger (how I will know) | Mitigation | Fallback |
| --- | --- | --- | --- | --- |
| 1 | **Parts arrive late** (thrusters and ESCs ship from overseas; ordered on AliExpress, now expected about 3 Dec) | Thrusters not delivered by the expected date | Everything else was bought from local sellers; firmware, RC and pump are tested on the bench first with the owned Robo Pico | Bench demo of the full control and safety chain on a stand; float test moves to the first week of December |
| 2 | **Water ingress or overheating** in the enclosure | Moisture inside after a splash test; humidity reading above 80 %; SoC above 80 °C; box air above 55 °C | IP67 box with cable glands, breather vent and desiccant; splash test before electronics go in; sun shade, fan and aluminium heat spreader; the Pico 2 reads box, hot-spot and battery temperature and humidity and caps thrust above the limits; all readings in telemetry | Thrust capped and mission paused above the temperature limits; spare stereo camera; test in the early morning or shade |
| 3 | **Power brown-out when thrusters start** | RDK X5 reboots, or the Pico resets, when thrust is applied | Separate 5V/5A buck for the RDK X5 and separate 5.3V rail for the controller; one fuse per circuit; ESC slew-rate limit and 60% output cap; short USB-C power lead | Run the RDK X5 from a separate battery for the pool demo |
| 4 | **Stereo depth unreliable on water** (reflections, glare) | Phantom obstacles or missed objects in pool tests | Use only the region above the waterline; minimum valid pixel count; median filtering over 3 frames; camera tilted slightly up | Lower the speed and shrink the stop distance; operator takes over by RC; document limits honestly |
| 5 | **RC link does not fail safe** (a hobby PWM receiver may hold its last output when the transmitter is lost) or UART noise corrupts commands | Bench test: transmitter switched off and the thrust signal does not return to neutral; checksum errors in `$STA` | Set the receiver failsafe to neutral throttle and verify with props removed; 300 ms pulse-timeout on the Pico; checksummed UART protocol with error counters; short twisted UART wires | Physical e-stop and the RDK X5-link watchdog still stop the boat; tether line during pool tests; replace the radio with one that reports link loss |

Other risks I am watching: running two BPU models together may lower FPS (plan in [Architecture §3](ARCHITECTURE.md#3-compute-allocation)); the battery BMS is stated by the seller as 24A continuous, above the 15A peak, and this figure is checked on the bench before the float test; the pH reading can be disturbed by electrical noise in the water, so it is taken while the thrusters are neutral and the raw voltage is always logged; the CLIP stretch goal depends on getting a compiled model in time.

---

## 4. Repository structure

```
lakerover-rdk/
├── README.md
├── ROADMAP.md
├── LICENSE
├── docs/
│   ├── stage1/                 # Stage 1 evidence
│   ├── stage2/                 # PROPOSAL.md, ARCHITECTURE.md, ENGINEERING_PLAN.md
│   ├── stage3/                 # test results, benchmarks, demo media
│   ├── design/                 # 3D models (.usdz) and views: dream product and prototype
│   ├── PROTOCOL.md             # RDK X5 ↔ Pico UART protocol
│   ├── APP_API.md              # RDK X5 ↔ operator app (WebSocket JSON)
│   └── wiring/                 # wiring diagrams and photos
├── src/                        # ROS 2 packages (colcon workspace)
│   ├── lakerover_msgs/         # custom messages, services, actions
│   ├── lakerover_perception/   # obstacle_monitor, target_fusion
│   ├── lakerover_mission/      # mission_manager
│   ├── lakerover_bridge/       # pico_bridge (UART ↔ ROS 2)
│   ├── lakerover_gateway/      # app_gateway (WebSocket JSON for the operator app)
│   └── lakerover_health/       # health_monitor, data_logger
├── launch/                     # lakerover_bringup.launch.py, bench and pool launch files
├── config/                     # zone distances, speeds, stations, topic remaps
├── models/                     # model notes and download scripts (no large binaries in git)
├── firmware/
│   └── pico2/                  # MicroPython controller firmware + tests
├── tools/                      # pico_link.py, mock_gateway.py, benchmark scripts, calibration helpers
└── tests/                      # ROS 2 node tests and recorded test data
```

Rules for the repository: no Wi-Fi passwords, tokens, keys or device serial numbers; model binaries are downloaded by script, not committed; every test result goes in `docs/stage3/` with the date and conditions.
