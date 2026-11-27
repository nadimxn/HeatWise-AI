"""Optional environmental-data-source layer for FUTURE WBGT sensor connectivity.

STATUS: NO DEVICE SUPPORT IS IMPLEMENTED. Nothing in this module talks to hardware, the network or a broker, and it never
produces a reading. The only adapter that exists is ``NoDeviceAdapter``, which always reports "not connected". The module
exists so a developer who has a real, specified WBGT device can add one adapter class without touching the optimiser, the
scoring, the validators or the UI.

Design rules (see docs/IOT_INTEGRATION.md):
  * Manual WBGT input is the default and always works; no device is ever required.
  * A reading is labelled as device-supplied, with the device identity and the timestamp the device reported.
    Timestamps are never invented here.
  * Device readings are only ever PROPOSALS. ``propose_updates`` never changes anything; ``apply_accepted`` returns a changed
    COPY of the table and only for proposals the user explicitly accepted, so user-entered values are never silently
    overwritten.
  * Every proposed value passes through the SAME validator as manual data (``validate_tables``).
  * MQTT, an HTTP sensor API and a serial link are possible future transports, listed in FUTURE_TRANSPORTS. They are
    not implemented and not tested.
"""
from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Iterable, Optional

import pandas as pd

from .validator import validate_tables

MANUAL = "Manual WBGT Input"
IOT_NOT_CONNECTED = "IoT WBGT Sensor — Not Connected"
SOURCE_OPTIONS = (MANUAL, IOT_NOT_CONNECTED)
NO_DEVICE_MESSAGE = "No IoT device connected. Manual WBGT input is active."
UNIT = "°C WBGT (Wet Bulb Globe Temperature)"
FUTURE_TRANSPORTS = ("MQTT", "HTTP sensor API", "Serial connection")      # possible future methods, NOT implemented
DEVICE_ORIGIN_PREFIX = "device:"


@dataclass(frozen=True)
class SensorReading:
    """One WBGT value reported by a device for one time slot. All fields come from the device or its driver."""
    device_id: str
    timestamp: datetime            # when the DEVICE reported it; must be timezone-aware
    slot_id: str                   # the slot the reading is meant for
    wbgt_c: float
    unit: str = "°C"


@dataclass(frozen=True)
class ConnectionStatus:
    connected: bool
    device_id: Optional[str] = None
    last_update: Optional[datetime] = None
    message: str = NO_DEVICE_MESSAGE


class SensorAdapter(ABC):
    """Extension point: implement one subclass per supported, specified device or transport."""

    #: short transport label, e.g. "MQTT"; only for display
    transport: str = "none"

    @abstractmethod
    def status(self) -> ConnectionStatus:
        """Report the REAL connection state. Never return ``connected=True`` without a verified live connection."""

    @abstractmethod
    def read_latest(self) -> list:
        """Return the newest ``SensorReading`` objects. Return an empty list when nothing was received. Never invent values."""


class NoDeviceAdapter(SensorAdapter):
    """The only adapter that ships: no hardware, therefore never connected and never any readings."""

    transport = "none"

    def status(self) -> ConnectionStatus:
        return ConnectionStatus(connected=False)

    def read_latest(self) -> list:
        return []


# ------------------------------------------------------------------------------------------ panel model
def describe_source(selected: str, adapter: Optional[SensorAdapter] = None) -> dict:
    """Everything the settings panel shows, derived only from the adapter's own report (no invented values)."""
    adapter = adapter or NoDeviceAdapter()
    st = adapter.status()
    selected = selected if selected in SOURCE_OPTIONS else MANUAL
    device_active = selected == IOT_NOT_CONNECTED and st.connected
    return {
        "selected": selected,
        "active": "IoT device" if device_active else MANUAL,
        "status": "Connected" if st.connected else "Not connected",
        "device_id": st.device_id or "— (none configured)",
        "last_update": st.last_update.isoformat(timespec="seconds") if st.last_update else "— (no device data received)",
        "provenance": ("Device-supplied readings, labelled with device identity and device timestamp" if device_active
                       else "Manual / synthetic values entered in this app; no device-supplied data"),
        "unit": UNIT,
        "message": st.message,
        "connected": st.connected,
        "instructions": [
            "HeatWise works fully without any device: keep Manual WBGT Input selected and edit the values in the WBGT Input tab.",
            "Live sensor connectivity is FUTURE WORK. No supported device is implemented, so nothing can be connected from this screen.",
            "A developer with a real, specified WBGT device can add one SensorAdapter subclass (src/sensor_adapter.py) for a method such as "
            + ", ".join(FUTURE_TRANSPORTS) + ". These are possible methods, not confirmed integrations.",
            "Device readings would only ever be proposed to you, labelled with the device and its timestamp, and validated by the same rules "
            "as manual values. They would never overwrite your entries silently. See docs/IOT_INTEGRATION.md.",
        ],
    }


# ------------------------------------------------------------------------------- proposals (never silent)
@dataclass(frozen=True)
class ProposedUpdate:
    slot_id: str
    current_wbgt_c: str
    proposed_wbgt_c: float
    device_id: str
    timestamp: datetime
    origin_label: str
    problems: tuple = field(default_factory=tuple)

    @property
    def acceptable(self) -> bool:
        return not self.problems


def _basic_problems(r: SensorReading, known_slots: set) -> list:
    out = []
    if not r.device_id or not str(r.device_id).strip():
        out.append("reading has no device identifier")
    if r.timestamp is None or r.timestamp.tzinfo is None:
        out.append("reading has no timezone-aware device timestamp")
    if r.slot_id not in known_slots:
        out.append(f"unknown slot id '{r.slot_id}'")
    if r.unit.strip() not in ("°C", "C", "degC", "°C WBGT"):
        out.append(f"unit '{r.unit}' is not degrees Celsius")
    if not isinstance(r.wbgt_c, (int, float)) or not math.isfinite(float(r.wbgt_c)):
        out.append("WBGT value is not a finite number")
    return out


def propose_updates(tables: dict, readings: Iterable) -> list:
    """Turn device readings into PROPOSALS. Nothing is changed. Each value is also checked with the manual-data validator
    (``validate_tables``) on a copy of the table, so device and manual values obey the same rules."""
    heat = tables["heat_slots"]
    current = dict(zip(heat["slot_id"], heat["wbgt_c"]))
    out = []
    for r in readings:
        problems = _basic_problems(r, set(current))
        if not problems:
            trial = {k: v.copy() for k, v in tables.items()}
            idx = trial["heat_slots"].index[trial["heat_slots"]["slot_id"] == r.slot_id]
            trial["heat_slots"].loc[idx, "wbgt_c"] = f"{float(r.wbgt_c):g}"
            rep = validate_tables(trial)
            problems = [str(i) for i in rep.errors if i.table == "heat_slots"]
        label = f"{DEVICE_ORIGIN_PREFIX}{r.device_id}@{r.timestamp.isoformat(timespec='seconds')}" if not problems else ""
        out.append(ProposedUpdate(r.slot_id, current.get(r.slot_id, ""), float(r.wbgt_c) if not problems else math.nan,
                                  r.device_id, r.timestamp, label, tuple(problems)))
    return out


def apply_accepted(heat_slots: pd.DataFrame, accepted: Iterable) -> pd.DataFrame:
    """Return a COPY of the heat_slots table with only the explicitly accepted, acceptable proposals applied. The origin of each
    changed row becomes 'device:<id>@<device timestamp>' so device-supplied values stay identifiable."""
    out = heat_slots.copy()
    for u in accepted:
        if not u.acceptable:
            continue
        mask = out["slot_id"] == u.slot_id
        out.loc[mask, "wbgt_c"] = f"{u.proposed_wbgt_c:g}"
        out.loc[mask, "data_origin"] = u.origin_label
    return out
