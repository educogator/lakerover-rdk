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

The prototype was modelled at real size so that parts, spacing and cable runs can be checked on screen before anything is cut or assembled. It follows the [engineering plan](ENGINEERING_PLAN.md): a twin-hull frame of PVC pipe floats with sealed end caps, a sealed electronics enclosure, a separate battery bay, two thrusters, a sample box and a solar panel on a frame above.

![Prototype, overview](design/prototype-01-overview.png)

The enclosure holds the RDK X5 8GB, the Cytron Robo Pico with its Pico 2, and the stereo camera on a bracket at the front wall.

![Prototype, electronics layout](design/prototype-02-layout.png)

### Sampling system

Water samples are taken through a 1 m tube that a small geared motor and spool lower into the water and raise again. The pump draws the sample through the tube into a bottle in the sample box. The tube has a weighted end so it hangs straight.

![Prototype, sampling system](design/prototype-03-sampling.png)

### Exploded view

The battery (LiFePO4 12.8V 24Ah) sits in its own bay below the enclosure, because the pack is too large to share the electronics enclosure.

![Prototype, exploded view](design/prototype-04-exploded.png)

**About the 3D models.** The board and battery models were generated with an AI 3D tool (Meshy AI) from photographs of the real parts, then placed in Reality Composer. They are close approximations of shape and layout, not engineering-accurate meshes. Real dimensions are measured on the physical parts before anything is cut, drilled or printed.

## 3. Power and electronics schematics

Two schematics were prepared alongside the prototype model, as the reference for building the physical boat. Pin numbers and wire colours are confirmed on the actual boards before wiring.

**Power distribution.** Solar panels, charge controller, battery, main fuse, disconnect switch, power module, fuse box, then one fuse per circuit. The 5.3V output of the power module feeds the controller (and through it the tube reel motor), the RC receiver and the flow sensor; the RDK X5 has its own 5V/5A buck converter. All grounds meet at one common point.

![Power distribution schematic](design/prototype-05-power.png)

**Signals and sensors.** The Pico 2 pin plan, the UART link to the RDK X5 (115200 baud, 3.3V, `$TYPE,...*CS` messages), the GPS through a USB-to-serial adapter, the tube reel motor and the other sensor and actuator connections.

![Signal and sensor schematic](design/prototype-06-signals.png)

The text version of the power chain and the pin plan is in the [architecture](ARCHITECTURE.md) and the [UART protocol](../PROTOCOL.md). Items still to be confirmed on the hardware: the tube reel motor stall current, the charge controller's lithium setting and the USB-to-serial adapter.

## 4. How the designs are used

- Check that every part fits inside the enclosure and the hull before building.
- Plan cable routing, fuse placement and the position of heavy parts (the battery and the solar panel) before assembly.
- Compare the prototype with the dream product, so each Stage 3 build decision can be traced to the final design.

## 5. Versions

| Version | Date | Change |
| --- | --- | --- |
| 1.0 | 2026-11-25 | Both 3D designs complete; first publication of the renders |
| 1.1 | 2026-11-26 | Final prototype views with the sampling system, power and signal schematics, note on AI-generated models |
