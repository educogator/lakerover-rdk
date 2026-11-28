# LakeRover App API (v1.2)

The contract between the RDK X5 gateway node (`app_gateway`, package `lakerover_gateway`) and operator clients: the tablet app, a web dashboard or test tools. Both sides are built against this file. If the code and this file disagree, this file wins until it is changed here first.

Related: [Architecture](stage2/ARCHITECTURE.md) · [UART protocol](PROTOCOL.md)

## 1. Design rules

1. **The app is an operator interface, not a safety device.** Every failsafe lives on the Pico 2 controller. Losing the app or the Wi-Fi changes nothing on the boat.
2. **Mission-level commands only.** The app can start, pause, resume and abort a mission, take a sample and request a stop. It cannot drive the thrusters, arm outputs directly or clear a latched fault. Manual control stays on the RC transmitter.
3. **No AI runs in the app.** All perception runs on the RDK X5 BPU; the app only displays results.
4. **Forward compatible.** Clients ignore unknown message types and unknown fields.
5. **Missing is not zero and not OK.** A value the rover cannot measure is `null` (or `valid: false`), never a default `0`. The app shows "no data".
6. **A command is not an effect.** `ack.ok` means "accepted", not "done". Clients change what they show only from telemetry.
7. **State beats events.** Active faults stay in `telemetry.faults` until cleared. An `event` sent during a Wi-Fi drop is lost, so clients build alerts from state and use events for the log.
8. **Nothing is fabricated.** The rover never sends demo or placeholder values; a client in live mode shows unavailable data as unavailable.

## 2. Transport

| Item | Value |
| --- | --- |
| Protocol | WebSocket, text frames, one UTF-8 JSON object per frame |
| URL | `ws://<RDK_X5_IP>:8765/v1?token=<PAIRING_TOKEN>` |
| Network | Same local Wi-Fi as the RDK X5 (no internet needed) |
| Pairing token | Set in `config/gateway.local.yaml` on the board (git-ignored). Missing or wrong token: the server closes with code `4401` |
| Keep-alive | Server sends a WebSocket ping every 5 s. Clients reconnect with back-off (1 s, 2 s, 5 s, then every 5 s) |
| Clients | Up to 4 at once. All receive telemetry; any may send commands |
| Time | `ts` is Unix time in seconds (float) from the RDK X5 clock |
| Units | Metres, litres per minute, millilitres, volts, amperes, degrees Celsius, degrees (bearing: negative = left) |

## 3. Messages from the rover

Every message has `type` and `ts`.

### `hello` (once, right after connecting)

```json
{
  "type": "hello", "ts": 1796457600.12,
  "api": "1.2",
  "rover": "lakerover-01",
  "position_mode": "pool",
  "sample_target_ml": 500,
  "capabilities": {
    "hose_depth": false,
    "cartridges": false,
    "water_sensors": ["ph"],
    "climate_sensors": ["box_air", "hot_spot", "battery", "humidity"],
    "cooling_fan": true,
    "geofence_on_rover": false,
    "commands": ["start_mission", "pause_mission", "resume_mission", "abort_mission", "take_sample", "cancel_sample", "stop", "get_samples", "ping"]
  },
  "stations": [
    {"id": 1, "name": "Stesen 1"},
    {"id": 2, "name": "Stesen 2"},
    {"id": 3, "name": "Stesen 3"}
  ],
  "video_url": "http://<RDK_X5_IP>:8000"
}
```

- `position_mode`: `"pool"` (stations are floating markers; GPS only tags samples) or `"gps"` (lake phase: stations are GPS waypoints).
- `video_url`: page of the on-board web viewer, or `null` when it is not running. The app may show it in a web view.
- `capabilities` tells a client what this rover can do, so it can hide or disable what has no hardware behind it instead of faking it:
  - `hose_depth`: the rover can sample at more than one depth. `false` means a single surface draw per station.
  - `cartridges`: the rover tracks sample cartridges. `false` in the prototype.
  - `water_sensors`: sensors that report values (`ph` in the prototype). Water temperature, dissolved oxygen, turbidity and similar are absent, and clients show them as "no sensor".
  - `climate_sensors`: sensors inside the boat that report in `telemetry.climate`: `box_air` (air in the electronics box), `hot_spot` (the 5V buck converter), `battery` (battery case) and `humidity` (inside the electronics box). A client hides what is not listed.
  - `cooling_fan`: the boat has an enclosure fan and reports its output in `climate.fan_pct`.
  - `geofence_on_rover`: `false` means any fence exists only in the client and does not limit the rover.
  - `commands`: the commands this gateway accepts. Anything not listed is not available.

### `telemetry` (5 Hz)

```json
{
  "type": "telemetry", "ts": 1796457601.32, "seq": 1234,
  "mode": "AUTO",
  "armed": true,
  "mission": {"run_id": "r-20261205-0800-01", "state": "TRANSIT", "station": 2, "stations_total": 3, "reason": ""},
  "power": {"batt_v": 13.1, "batt_a": 3.2, "batt_pct": 78, "solar_w": null},
  "thrust": {"left": 0.35, "right": 0.30},
  "obstacle": {"zone": "SLOW", "left_m": 4.2, "centre_m": 3.1, "right_m": null},
  "sample": {"state": "IDLE", "ml": 0, "target_ml": 500, "flow_lpm": 0.0},
  "links": {"type": "wifi", "pico_ok": true, "rc_ok": true},
  "health": {"level": "OK", "soc_temp_c": 61.5, "cpu_pct": 45, "bpu_pct": 98},
  "climate": {"box_c": 42.5, "hot_c": 56.2, "batt_c": 34.2, "humidity_pct": 61.2, "fan_pct": 50},
  "ai": {"depth_fps": 15.8, "detect_fps": 11.2},
  "gps": {"fix": true, "sats": 9, "hdop": 1.1},
  "pose": {"lat": 4.5, "lon": 101.0, "heading_deg": null, "speed_mps": 0.4},
  "water": {"ph": 7.4, "ph_mv": 1650, "valid": true},
  "faults": []
}
```

| Field | Values |
| --- | --- |
| `mode` | `HOLD`, `MANUAL`, `AUTO`, `FAILSAFE` (controller mode) |
| `mission.state` | `IDLE`, `TRANSIT`, `AVOID`, `STOPPED`, `SAMPLING`, `FAULT` |
| `mission.run_id` | String that changes on every `start_mission` and stays the same while the mission runs, pauses or resumes. Empty (`""`) when no run has started since boot |
| `mission.station` | Station being approached or sampled; `0` when idle |
| `thrust.left/right` | -1.0 … 1.0 (negative = reverse) |
| `obstacle.zone` | `CLEAR`, `SLOW`, `STOP`, `UNKNOWN` |
| `obstacle.*_m` | Nearest obstacle distance in each sector, `null` when none or unknown |
| `sample.state` | `IDLE`, `FILLING`, `DONE`, `ERROR` |
| `health.level` | `OK`, `WARN`, `CRITICAL` |
| `health.soc_temp_c` | Temperature of the RDK X5 chip (the largest of the CPU, BPU and DDR sensors). The board throttles at 95 °C and shuts down at 105 °C by default |
| `climate` | `null` until the Pico 2 has sent a climate message. `box_c`, `hot_c`, `batt_c` are temperatures in °C and `humidity_pct` is relative humidity, each `null` when its sensor cannot be read. `fan_pct` is the fan output the Pico 2 commands (0, 50 or 100). Temperature limits and the fan logic live on the Pico 2; clients only display |
| `gps` | `fix` true when the position is usable; `sats` and `hdop` may be `null` |
| `pose` | `null` until the GPS has a fix; otherwise latitude and longitude in decimal degrees (WGS 84). `heading_deg` (compass, degrees) and `speed_mps` (ground speed, m/s) are `null` when unknown |
| `links.type` | Link between the rover and the client: `wifi` in the prototype |
| `water.ph` | Calibrated pH; `valid` is false when the probe is uncalibrated, out of range or the thrusters are disturbing the reading. `ph_mv` is the raw amplifier voltage |
| `faults` | List of active fault codes: `RC_LOST`, `X5_LINK_LOST`, `ESTOP`, `SOFT_STOP`, `BATT_LOW`, `BATT_CRITICAL`, `OVERCURRENT`, `PUMP_NO_FLOW`, `PUMP_TIMEOUT`, `TEMP_HIGH`, `PICO_LINK_LOST`, `BOX_TEMP_HIGH`, `BATT_TEMP_HIGH` |

`TEMP_HIGH` is the RDK X5 chip, `BOX_TEMP_HIGH` is the air or the hot spot inside the electronics box, and `BATT_TEMP_HIGH` is the battery case. High humidity never raises a fault; a client may show its own warning from `climate.humidity_pct`.

Any numeric field may be `null` when the value is not available. `power.batt_pct` is an estimate.

### `targets` (up to 5 Hz, only while something is detected)

```json
{
  "type": "targets", "ts": 1796457601.40,
  "targets": [
    {"label": "bottle", "conf": 0.82, "range_m": 2.4, "bearing_deg": -12.0, "box": [0.41, 0.52, 0.08, 0.15]}
  ]
}
```

`box` is `[x, y, width, height]` of the detection in the left camera image, normalised 0–1 from the top-left corner. `range_m` is `null` when depth is not valid for that object.

### `event` (when something happens)

```json
{"type": "event", "ts": 1796457655.0, "level": "info", "code": "SAMPLE_DONE", "text": "Station 2: 503 ml in 21.4 s", "data": {"station": 2, "ml": 503}}
```

- `level`: `info`, `warn`, `alert`.
- `code`: `MODE_CHANGED`, `MISSION_STARTED`, `MISSION_PAUSED`, `MISSION_DONE`, `MISSION_ABORTED`, `STATION_REACHED`, `OBSTACLE_STOP`, `SAMPLE_START`, `SAMPLE_DONE`, `SAMPLE_FAULT`, `FAILSAFE_ENTER`, `FAILSAFE_CLEAR`, `BATTERY_LOW`, `TEMP_HIGH`, `BOX_TEMP_HIGH`, `BATT_TEMP_HIGH`, `PICO_LINK_LOST`, `PICO_LINK_OK`, `GPS_FIX`, `GPS_LOST`.
- `text` is English and meant for logs. The app shows its own wording based on `code` and `data`.

### `sample_record` (after each sample, and in reply to `get_samples`)

```json
{"type": "sample_record", "ts": 1796457655.1,
 "record": {"id": 7, "run_id": "r-20261205-0800-01", "station": 2, "layer": "surface", "depth_m": null, "started": 1796457633.6, "duration_s": 21.4, "ml": 503, "target_ml": 500, "ph": 7.4, "ok": true, "fault": null,
            "utc": "2026-12-05T08:00:55Z", "pose": {"lat": 4.5, "lon": 101.0, "heading_deg": null}}}
```

`id` is unique and persistent: it comes from `samples.csv` and continues after a gateway or board restart, so a client that upserts by `id` never overwrites an earlier record. `run_id` is the mission run that produced the record, so a client that has closed a run can reject a late record. `layer` is `"surface"` or `"deep"` (`null` if unknown) and `depth_m` is the draw depth (`null` in the prototype, which only samples the surface). `ph` is the median reading while the rover held station, or `null` when no valid reading was available. `utc` comes from the GPS when it has a fix, otherwise from the board clock. `pose` is `null` when there was no fix.

### `ack` (reply to every command)

```json
{"type": "ack", "ts": 1796457610.0, "id": "c-17", "ok": false, "error": "NOT_ALLOWED", "detail": "RC link not healthy"}
```

`error`: `BAD_REQUEST`, `UNKNOWN_CMD`, `NOT_ALLOWED`, `BUSY`, `FAULT_ACTIVE`, `RATE_LIMITED`; `null` when `ok` is true.

## 4. Commands from the app

```json
{"type": "cmd", "id": "c-17", "name": "start_mission", "args": {"stations": [1, 2, 3]}}
```

`id` is any string chosen by the client; the matching `ack` carries it back.

| `name` | `args` | Effect | Accepted when |
| --- | --- | --- | --- |
| `start_mission` | `stations` (optional list of ids; default all) | Arms AUTO and starts the station sequence | Mission `IDLE`, no faults, RC link healthy, sticks neutral |
| `pause_mission` | — | Holds position (neutral thrust), stays armed | Mission running |
| `resume_mission` | — | Continues | Mission paused |
| `abort_mission` | — | Stops the mission, controller returns to `HOLD` | Any time |
| `take_sample` | `target_ml` (optional, default 500) | Runs the pump to the target volume at the current place | Not moving under AUTO, pump `IDLE`, no faults |
| `cancel_sample` | — | Stops the pump | Pump `FILLING` |
| `stop` | — | Soft stop: neutral thrust, pump off, latched as `SOFT_STOP` until cleared at the boat or with the RC transmitter | Always |
| `get_samples` | — | Server sends one `sample_record` per stored record | Always |
| `ping` | — | `ack` only | Always |

- Commands are limited to 5 per second per client; `stop` is never rate-limited.
- A client that wants an emergency stop button should send `stop`. `abort_mission` is a different action (end the mission and return to `HOLD`, not latched) and should be a separate, confirmed control.
- There is no wire form for skipping a station, approving a sampling depth, changing a filter element, deploying or retracting a hose, setting an operating area or clearing a fault. Clients disable those controls in live mode and show the reason; a gateway that receives one answers `UNKNOWN_CMD`.
- A latched fault (`SOFT_STOP`, `ESTOP`, `RC_LOST` …) is cleared at the boat or with the RC transmitter, not from the app.
- Moving the RC sticks during a mission hands control to the operator; the app then sees `mode: "MANUAL"` and `MISSION_PAUSED`.

## 5. Mock gateway

`tools/mock_gateway.py` implements this API on a laptop without the boat:

```bash
python3 tools/mock_gateway.py --port 8765 --token demo --scenario mission
```

Scenarios: `idle`, `mission` (3 stations with an obstacle stop and three samples), `failsafe` (RC loss during transit), `replay <file>` (telemetry recorded at the pool). The app is developed against the mock first, then pointed at the RDK X5.

## 6. Notes for app developers (iPadOS)

- Use `URLSessionWebSocketTask`; no third-party networking library is needed.
- Add `NSLocalNetworkUsageDescription` to `Info.plist`; iPadOS asks the user for local-network permission on first connect.
- A plain `ws://` connection to a local address may need an App Transport Security exception for local networking. Test on a real device, not only the simulator.
- Keep the existing demo data source and add the live one behind the same interface (for example `RoverDataSource` with `MockRover` and `LiveRover`), selectable in Settings together with the rover address and pairing token. Choose the source explicitly; a scripted demo run always uses the simulator and never connects to a real rover.
- Mark the data source visibly (for example a "Demo" or "Live rover" label); never switch silently.
- Store the pairing token in the Keychain, not in the repository.
- Decode with `Codable`, with optional properties for every nullable field, and ignore unknown keys and message types.
- Show the connection state clearly (connected, reconnecting, offline) and the age of the last telemetry message; grey out live values after 2 s without data. Measure the age from the time a frame was **received**, not from `ts`: the board clock may be wrong without network time. Use `utc` on sample records for the record time.
- In `position_mode: "pool"` there is no lake map: show a pool-mode view and make clear that any fence is inactive. Never switch the fence off silently.
- When `capabilities.hose_depth` is `false`, run single-layer sampling: one surface sample per station and no deep-layer controls. Do not store one draw as two layers.
- Hide or disable any value or control the capabilities do not list.
- Show `climate` values as measured and never as OK when `null`. Colour ranges in a client (for example yellow from 55 °C box air) are for display only and must not be looser than the Pico 2 limits: 65 °C box air or 85 °C hot spot raises `BOX_TEMP_HIGH`, and 55 °C battery case raises `BATT_TEMP_HIGH`.
- A client may draw the status tower light the boat shows (green, yellow or red; blinking for the obstacle zone, steady for a fault or warning), calculated from `mode`, `faults`, `links` and `obstacle.zone` with the rules in [architecture, status tower light](stage2/ARCHITECTURE.md#status-tower-light-planned). Label it as expected, not measured: the Pico 2 drives the real light, and no telemetry field reports it.
- API values stay in English; the app maps them to its own display language.
- Suggested animation triggers: `mode` change, `mission.state` change, `sample.state` (`FILLING` → pump animation), `obstacle.zone` (`STOP` → warning), any `alert` event.
- Never store the pairing token in a public repository.

## 7. Versioning

- `hello.api` is `major.minor`. Additive changes (new fields, types, commands) raise the minor version.
- Breaking changes use a new path (`/v2`).

| Version | Date | Change |
| --- | --- | --- |
| 1.0 | 2026-11-15 | First version |
| 1.1 | 2026-11-19 | Additive: `hello.capabilities`, `mission.run_id`, `pose.speed_mps`, `links.type`, `sample_record.run_id/layer/depth_m`; persistent record ids; design rules 5–8; client notes for pool mode and single-layer sampling |
| 1.2 | 2026-11-27 | Additive: `telemetry.climate`, `hello.capabilities.climate_sensors` and `cooling_fan`, fault codes and event codes `BOX_TEMP_HIGH` and `BATT_TEMP_HIGH`, note on `health.soc_temp_c` |
