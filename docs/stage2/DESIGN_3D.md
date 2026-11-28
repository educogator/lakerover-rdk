# LakeRover — 3D design (Stage 2)

Related documents: [Proposal](PROPOSAL.md) · [Architecture](ARCHITECTURE.md) · [Engineering plan](ENGINEERING_PLAN.md) · [Roadmap](../../ROADMAP.md)

Two 3D designs of LakeRover were made in **Reality Composer on an iPad**, between 19 and 26 November 2026. One shows the product the project is working toward; the other is the boat being built now, modelled at full scale.

| Design | What it is | Status on 26 Nov |
| --- | --- | --- |
| Dream product | The final product concept: what LakeRover would look like as a finished water-sampling rover | 3D design complete. Not built. No performance figures are claimed for it. |
| Prototype | The boat built for the pool tests and the Stage 3 demo, designed at full scale | 3D design complete. Parts are being collected, see the [engineering plan](ENGINEERING_PLAN.md#1-bill-of-materials). |

## 1. Dream product

The dream product is the design target. It shows where the prototype is heading, and it keeps the prototype honest about what a production rover would need (for example, the prototype's small solar panels are a proof of concept only; see the [architecture](ARCHITECTURE.md)). Its renders will be added to this folder.

## 2. Prototype at full scale

The prototype was modelled at real size so that parts, spacing and cable runs can be checked on screen before anything is cut or assembled. It follows the [engineering plan](ENGINEERING_PLAN.md): a twin-hull frame of 160 mm PVC pipe floats (about 0.9 m long) with sealed end caps, a sealed electronics enclosure, a separate battery bay, two thrusters, a reel and pump box with a sample bottle and a solar panel on a frame above.

![Prototype, overview](design/prototype-01-overview.png)

The enclosure holds the RDK X5 8GB, the Cytron Robo Pico with its Pico 2, and the stereo camera on a bracket at the front wall.

![Prototype, electronics layout](design/prototype-02-layout.png)

### Sampling system

Water samples are taken through a 1 m tube that a small geared motor and spool lower into the water and raise again. The pump draws the sample through the tube into a 1 L bottle mounted outside the electronics box, so a leak cannot reach the electronics and the water can be seen as it fills. The tube has a weighted end so it hangs straight.

![Prototype, sampling system](design/prototype-03-sampling.png)

### Exploded view

The battery (LiFePO4 12.8V 24Ah) sits in its own bay below the enclosure, because the pack is too large to share the electronics enclosure.

![Prototype, exploded view with numbered parts](design/prototype-07-exploded-labelled.png)

1. Solar panel
2. RDK X5 casing
3. RDK X5 board with stereo camera and Pico 2
4. Battery bay (LiFePO4)
5. Sample intake with the reel motor and pump box
6. Sample bottle, 1 L, outside the box
7. pH and water-temperature sensor pipe
8. Twin PVC floats with sealed end caps
9. Thrusters (under the stern frame, hidden from this angle)
10. Passive cooling fins

This is a concept model, not the as-built boat. The status tower light is not yet in the model and is added after the build (see [engineering plan, status indication](ENGINEERING_PLAN.md)).

### Climate sensors and fan (to add to the model)

The prototype model is updated with the climate parts before the build starts. Positions: one DS18B20 probe at mid-height in the electronics box, away from heat sources and out of the fan stream (`box_air`); one taped to the 5V buck converter (`hot_spot`); one on the battery case in the battery bay (`battery`); the SHT31 humidity module at the far end of the box from the RDK X5; the 40 mm fan next to the RDK X5 heatsink blowing toward an aluminium heat spreader on a box wall; a sun shade above the box; and a breather vent in a side wall. See [architecture, thermal and climate management](ARCHITECTURE.md#thermal-and-climate-management).

**About the 3D models.** The board and battery models were generated with an AI 3D tool (Meshy AI) from photographs of the real parts, then placed in Reality Composer. They are close approximations of shape and layout, not engineering-accurate meshes. Real dimensions are measured on the physical parts before anything is cut, drilled or printed.

## 3. Power and electronics schematics

Two schematics were prepared alongside the prototype model, as the reference for building the physical boat. Pin numbers and wire colours are confirmed on the actual boards before wiring.

**Power distribution.** Solar panels, charge controller, battery, main fuse, disconnect switch, power module, fuse box, then one fuse per circuit. The 5.3V output of the power module feeds the controller (and through it the tube reel motor), the RC receiver and the flow sensor; the RDK X5 has its own 5V/5A buck converter. All grounds meet at one common point.

![Power distribution schematic](design/prototype-05-power.png)

**Signals and sensors.** The Pico 2 pin plan, the UART link to the RDK X5 (115200 baud, 3.3V, `$TYPE,...*CS` messages), the GPS through a USB-to-serial adapter, the tube reel motor and the other sensor and actuator connections.

![Signal and sensor schematic](design/prototype-06-signals.png)

The text version of the power chain and the pin plan is in the [architecture](ARCHITECTURE.md) and the [UART protocol](../PROTOCOL.md). Items still to be confirmed on the hardware: the tube reel motor stall current, the charge controller's lithium setting and the USB-to-serial adapter.

## 4. Companion tablet apps

Two tablet apps belong to the project. They are separate, and the boat does not need either of them to stay safe: every failsafe stays on the Pico 2 (see the [architecture](ARCHITECTURE.md)).

| App | Purpose | Status on 27 Nov |
| --- | --- | --- |
| Companion app (dream product) | The operator interface of the final product. It will be presented with the final project. | Planned. Not shown in this repository. |
| Prototype health-check app | A simple app for bench and pool tests. It shows whether the prototype and each of its systems are healthy. | Planned for Stage 3. |

**Prototype health-check app.** It reads the same telemetry as the operator interface through the [App API](../APP_API.md), so it needs no extra code on the boat. It shows:

- Battery voltage, current and estimated charge, and the solar input when it is measured.
- Whether the Pico 2 link, the RC link, GPS and Wi-Fi are up.
- Thruster output, pump flow and pH validity.
- RDK X5 temperature, CPU and BPU load, and the frame rate of the depth and detection models.
- Temperature of the box air, the hot spot and the battery case, humidity inside the box, and what the fan is doing.
- Every active fault code, such as `BATT_LOW` or `PUMP_NO_FLOW`.

A value the boat cannot measure is shown as "no data", never as OK ([App API](../APP_API.md), design rule 5). The app is read-only: it does not drive the boat or clear faults. Its purpose is to check each wiring step and each component during the Stage 3 build before the next step is taken.

## 5. How the designs are used

- Check that every part fits inside the enclosure and the hull before building.
- Plan cable routing, fuse placement and the position of heavy parts (the battery and the solar panel) before assembly.
- Compare the prototype with the dream product, so each Stage 3 build decision can be traced to the final design.

## 6. Versions

| Version | Date | Change |
| --- | --- | --- |
| 1.0 | 2026-11-25 | Both 3D designs complete; first publication of the renders |
| 1.1 | 2026-11-26 | Final prototype views with the sampling system, power and signal schematics, note on AI-generated models |
| 1.2 | 2026-11-27 | Added the companion tablet apps (dream product app and prototype health-check app) |
| 1.3 | 2026-11-27 | Added the climate sensor and fan positions and the climate readings of the health-check app |
| 1.4 | 2026-11-28 | Labelled exploded view, 160 mm hulls, 1 L sample bottle outside the box, reel and pump box, status tower light planned |
