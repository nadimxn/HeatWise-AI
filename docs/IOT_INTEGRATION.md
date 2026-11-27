# Optional IoT WBGT sensor integration (future work)

> **Status: not implemented.** HeatWise AI has **no** connection to any sensor, broker or network service, and no device has been tested.
> The application works fully offline with manual WBGT input. This page describes the extension point a developer could use later.

## What exists today
| Item | State |
|---|---|
| Default data source | **Manual WBGT Input** (values typed into the *WBGT Input* tab, the bundled synthetic values, or a CSV upload) |
| Settings → *Environmental data source* | Shows the selected source and an honest status. Selecting the IoT option changes nothing. |
| IoT status | Always **Not connected**. The text shown is: *No IoT device connected. Manual WBGT input is active.* |
| `src/sensor_adapter.py` | A small interface (`SensorAdapter`), the `NoDeviceAdapter` that never returns data, and helper functions for *proposing* device values safely |
| Real device support | **None.** Do not describe HeatWise as connected to live hardware. |

## What the extension point guarantees
1. **Optional.** Nothing in the optimiser, scoring, validators or exports depends on a device.
2. **Never silent.** `propose_updates()` only builds proposals; `apply_accepted()` returns a *changed copy* and only for proposals the user explicitly accepted. User-entered values are never overwritten automatically.
3. **Same validation as manual data.** Each proposed value is written into a copy of the `heat_slots` table and checked by `validate_tables()`. Missing, non-numeric or non-finite values are rejected exactly as for typed values; out-of-range values raise the same typo-guard warning.
4. **Clear provenance.** An accepted device value gets `data_origin = device:<device id>@<device timestamp>`. The timestamp is the one the device reported; HeatWise never makes one up.
5. **No fabricated data.** No simulated live stream, no placeholder reading and no fake "Connected" state anywhere. `status()` must report the true connection state.

## How a developer would add a device (outline only)
1. Obtain the real device specification (units, sampling interval, authentication, message format) and the site's rules from the EHS lead.
2. Add one subclass of `SensorAdapter` in `src/sensor_adapter.py` (or a new module) and implement:
   * `status()`: return the **real** connection state, device id and last update time reported by the driver;
   * `read_latest()`: return `SensorReading` objects (device id, timezone-aware device timestamp, slot id, value, unit), or an empty list.
3. Possible transports, **none of which is implemented or tested here**: `MQTT`, an `HTTP sensor API`, a `Serial connection`. Pick only the one the real device supports; keep network code optional so normal use stays offline.
4. In the UI, show proposals from `propose_updates()` and apply only what the user accepts with `apply_accepted()`, then let the normal pipeline validate and optimise.
5. Test with the real hardware before claiming any integration. Unit tests with fake data prove the plumbing only, never that a device works.

## Responsible-use notes
* WBGT from a sensor is **not** automatically a verified site measurement: calibration, placement and the review rules are EHS responsibilities.
* The experimental planning score and every other calculation are unchanged by the data source. A plan still needs review by a qualified EHS professional.
* Do not store personal or biometric data. Sensor values here are environmental readings only.
