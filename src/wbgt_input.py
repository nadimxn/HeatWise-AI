"""Pure helpers for the WBGT Input table (no Streamlit): merge a user's edits into the heat_slots table.

Rules (they only decide WHICH TEXT and WHICH data_origin go into heat_slots; scoring and validation are untouched):
  * A value the user did not change keeps its original text and its original data_origin (e.g. 'synthetic').
  * A value the user typed or changed gets data_origin 'user-entered'. It is never labelled a verified site measurement.
  * A new row gets 'user-entered'. A fully blank row is dropped.
  * A cleared value becomes blank, so the normal validator reports 'WBGT value is missing'. A non-numeric original
    value that the editor cannot show is kept as text so the validator still reports it.
"""
from __future__ import annotations

import pandas as pd

from .schemas import TABLE_COLUMNS

USER_ENTERED = "user-entered"
EDIT_COLUMNS = ("Time slot", "Start", "End", "WBGT (°C)")


def same_number(a, b) -> bool:
    try:
        return abs(float(a) - float(b)) < 1e-9
    except (TypeError, ValueError):
        return False


def fmt_wbgt(v) -> str:
    v = float(v)
    return f"{v:.1f}" if abs(round(v, 1) - v) < 1e-9 else f"{v:g}"


def to_edit_view(heat_slots: pd.DataFrame) -> pd.DataFrame:
    """heat_slots (all text) -> the four-column table shown to the user."""
    return pd.DataFrame({EDIT_COLUMNS[0]: heat_slots["slot_id"], EDIT_COLUMNS[1]: heat_slots["start_time"],
                         EDIT_COLUMNS[2]: heat_slots["end_time"],
                         EDIT_COLUMNS[3]: pd.to_numeric(heat_slots["wbgt_c"], errors="coerce")})


def _s(v) -> str:
    return "" if pd.isna(v) else str(v).strip()


def merge_wbgt_edits(base: pd.DataFrame, edited: pd.DataFrame) -> pd.DataFrame:
    """Return the new heat_slots table (all text, columns as in TABLE_COLUMNS) from the base table and the edited view."""
    base_map = {r["slot_id"]: (r["wbgt_c"], r["data_origin"]) for _, r in base.iterrows()}
    rows = []
    for _, r in edited.iterrows():
        sid, start, end, v = _s(r[EDIT_COLUMNS[0]]), _s(r[EDIT_COLUMNS[1]]), _s(r[EDIT_COLUMNS[2]]), r[EDIT_COLUMNS[3]]
        if not (sid or start or end) and pd.isna(v):
            continue
        b = base_map.get(sid)
        if pd.isna(v):
            txt = b[0] if (b and not same_number(b[0], b[0])) else ""
            origin = b[1] if b else USER_ENTERED
        elif b and same_number(b[0], v):
            txt, origin = b[0], b[1]
        else:
            txt, origin = fmt_wbgt(v), USER_ENTERED
        rows.append({"slot_id": sid, "start_time": start, "end_time": end, "wbgt_c": txt, "data_origin": origin or USER_ENTERED})
    return pd.DataFrame(rows, columns=TABLE_COLUMNS["heat_slots"])
