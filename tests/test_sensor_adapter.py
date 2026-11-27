"""Optional IoT layer: honest 'not connected' status, no fabricated data, and device values that can only ever be PROPOSED.

The readings below are hand-built test fixtures that exercise the plumbing. They prove nothing about real hardware, and no
device support exists in the application."""
import math
from datetime import datetime, timezone
from pathlib import Path

import pytest

from src import sensor_adapter as sa
from src.data_loader import load_tables

ROOT = Path(__file__).resolve().parents[1]
TS = datetime(2026, 11, 4, 10, 30, tzinfo=timezone.utc)


def tables():
    return load_tables(ROOT / "data")[0]


def reading(**kw):
    base = dict(device_id="TEST-DEVICE-1", timestamp=TS, slot_id="S3", wbgt_c=30.5, unit="°C")
    base.update(kw)
    return sa.SensorReading(**base)


# ---------------------------------------------------------------- honest default
def test_default_adapter_is_never_connected_and_returns_no_readings():
    a = sa.NoDeviceAdapter()
    st = a.status()
    assert st.connected is False and st.device_id is None and st.last_update is None
    assert st.message == "No IoT device connected. Manual WBGT input is active."
    assert a.read_latest() == []


def test_adapter_interface_cannot_be_used_without_implementing_status_and_read():
    with pytest.raises(TypeError):
        sa.SensorAdapter()                                      # abstract
    class Half(sa.SensorAdapter):
        def status(self):
            return sa.ConnectionStatus(False)
    with pytest.raises(TypeError):
        Half()


def test_panel_model_shows_manual_as_active_even_when_iot_option_is_selected():
    for sel in sa.SOURCE_OPTIONS:
        d = sa.describe_source(sel)
        assert d["active"] == sa.MANUAL and d["connected"] is False and d["status"] == "Not connected"
        assert d["message"] == sa.NO_DEVICE_MESSAGE
        assert "none configured" in d["device_id"] and "no device data received" in d["last_update"]
        assert "no device-supplied data" in d["provenance"] and "WBGT" in d["unit"]
    assert sa.describe_source("anything else")["selected"] == sa.MANUAL      # unknown value falls back to manual
    text = " ".join(sa.describe_source(sa.IOT_NOT_CONNECTED)["instructions"])
    assert "FUTURE WORK" in text and "possible methods, not confirmed integrations" in text
    for t in sa.FUTURE_TRANSPORTS:
        assert t in text


def test_a_connected_adapter_is_reported_only_from_its_own_status():
    class Fake(sa.SensorAdapter):                               # test double, NOT a device
        def status(self):
            return sa.ConnectionStatus(True, "TEST-DEVICE-1", TS, "ok")
        def read_latest(self):
            return []
    d = sa.describe_source(sa.IOT_NOT_CONNECTED, Fake())
    assert d["connected"] and d["device_id"] == "TEST-DEVICE-1" and d["active"] == "IoT device"
    assert sa.describe_source(sa.MANUAL, Fake())["active"] == sa.MANUAL      # manual selected: manual stays active


# ------------------------------------------------ proposals: never silent, same validation
def test_proposing_never_changes_the_data():
    t = tables()
    before = t["heat_slots"].copy()
    props = sa.propose_updates(t, [reading()])
    assert len(props) == 1 and props[0].acceptable and props[0].proposed_wbgt_c == 30.5
    assert t["heat_slots"].equals(before)


def test_apply_accepted_changes_only_a_copy_and_only_accepted_rows_and_labels_the_origin():
    t = tables()
    original_s3 = t["heat_slots"].loc[t["heat_slots"]["slot_id"] == "S3", "wbgt_c"].iloc[0]
    p_ok, p_other = sa.propose_updates(t, [reading(), reading(slot_id="S4", wbgt_c=31.0)])
    out = sa.apply_accepted(t["heat_slots"], [p_ok])                 # only the first is accepted
    row3 = out[out["slot_id"] == "S3"].iloc[0]
    row4 = out[out["slot_id"] == "S4"].iloc[0]
    assert row3["wbgt_c"] == "30.5" and row3["data_origin"] == "device:TEST-DEVICE-1@2026-11-04T10:30:00+00:00"
    assert row4["wbgt_c"] == t["heat_slots"].loc[t["heat_slots"]["slot_id"] == "S4", "wbgt_c"].iloc[0]
    assert row4["data_origin"] == "synthetic"                        # untouched row keeps its origin
    assert t["heat_slots"].loc[t["heat_slots"]["slot_id"] == "S3", "wbgt_c"].iloc[0] == original_s3   # input unchanged
    assert p_other.acceptable


@pytest.mark.parametrize("kw,fragment", [
    (dict(wbgt_c=float("nan")), "finite"), (dict(wbgt_c=float("inf")), "finite"),
    (dict(device_id=""), "device identifier"), (dict(timestamp=datetime(2026, 11, 4, 10, 30)), "timezone-aware"),
    (dict(slot_id="S99"), "unknown slot"), (dict(unit="°F"), "not degrees Celsius")])
def test_invalid_device_readings_are_rejected_and_never_applied(kw, fragment):
    t = tables()
    (p,) = sa.propose_updates(t, [reading(**kw)])
    assert not p.acceptable and fragment in " ".join(p.problems)
    assert sa.apply_accepted(t["heat_slots"], [p]).equals(t["heat_slots"])


def test_device_values_go_through_the_same_validator_as_manual_values():
    t = tables()
    (warn_only,) = sa.propose_updates(t, [reading(wbgt_c=75.0)])      # out of the 0-50 typo-guard range: a warning, not an error
    assert warn_only.acceptable and math.isclose(warn_only.proposed_wbgt_c, 75.0)
    from src.validator import validate_tables
    trial = {k: v.copy() for k, v in t.items()}
    trial["heat_slots"].loc[trial["heat_slots"]["slot_id"] == "S3", "wbgt_c"] = "75"
    assert any("typo-guard" in i.message for i in validate_tables(trial).warnings)     # same rule fires for manual input


def test_module_has_no_network_or_hardware_imports():
    src = (ROOT / "src" / "sensor_adapter.py").read_text(encoding="utf-8")
    for banned in ("import socket", "import serial", "paho", "requests", "urllib", "http.client", "import asyncio", "threading"):
        assert banned not in src, banned
