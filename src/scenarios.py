"""Scenario overlays applied to the raw (string) tables before validation.

Each scenario is a real data transformation; the optimiser then re-solves the
transformed data. Nothing is cached or pre-computed.
"""
from __future__ import annotations

from typing import Optional

import pandas as pd

from .validator import parse_list

SCENARIOS = (
    "Original conditions",
    "Midday higher WBGT",
    "Crew unavailable",
    "Infeasible demo: required skill missing",
)


def _copy(tables: dict) -> dict:
    return {k: v.copy(deep=True) for k, v in tables.items()}


def apply_scenario(tables: dict, name: str, *, delta_c: float = 2.0, slot_ids: Optional[list] = None,
                   crew_id: Optional[str] = None, skill: Optional[str] = None):
    """Return (new_tables, human description). Unknown inputs yield an unchanged copy + explanation."""
    out = _copy(tables)
    if name == "Original conditions":
        return out, "Hypothetical WBGT, crews and rules exactly as loaded."

    if name == "Midday higher WBGT":
        df = out["heat_slots"]
        if slot_ids is None:
            slot_ids = [s for s, st in zip(df["slot_id"], df["start_time"]) if st[:2] in ("12", "13")]
        hit = []
        for i in df.index:
            if df.at[i, "slot_id"] in slot_ids:
                try:
                    df.at[i, "wbgt_c"] = f"{float(df.at[i, 'wbgt_c']) + delta_c:.1f}"
                    hit.append(df.at[i, "slot_id"])
                except ValueError:
                    pass
        return out, (f"Hypothetical WBGT raised by {delta_c:+.1f} °C in slot(s) {', '.join(hit) or 'none'}.")

    if name == "Crew unavailable":
        df = out["crews"]
        if crew_id is None and len(df):
            crew_id = df["crew_id"].iloc[-1]
        mask = df["crew_id"] == crew_id
        if not mask.any():
            return out, f"Crew '{crew_id}' not found; data unchanged."
        df.loc[mask, "available_slots"] = ""
        return out, f"Crew {crew_id} marked unavailable for every slot."

    if name == "Infeasible demo: required skill missing":
        tasks, crews = out["tasks"], out["crews"]
        if skill is None:
            skill = tasks["required_skill"].iloc[0] if len(tasks) else ""
        for i in crews.index:
            kept = [s for s in parse_list(crews.at[i, "skills"]) if s != skill]
            crews.at[i, "skills"] = ";".join(kept)
        return out, (f"Skill '{skill}' removed from every crew, so tasks requiring it cannot be staffed "
                     "(expected outcome: explicit INFEASIBLE).")
    return out, f"Unknown scenario '{name}'; data unchanged."


def apply_wbgt_overrides(tables: dict, overrides: dict):
    """Judge challenge: set the hypothetical WBGT of chosen slots (slot_id -> value in deg C).

    Returns (new_tables, description). Unknown slot ids are reported and ignored.
    """
    out = _copy(tables)
    if not overrides:
        return out, ""
    df = out["heat_slots"]
    done, unknown = [], []
    for sid, val in overrides.items():
        mask = df["slot_id"] == sid
        if not mask.any():
            unknown.append(sid)
            continue
        old = df.loc[mask, "wbgt_c"].iloc[0]
        df.loc[mask, "wbgt_c"] = f"{float(val):.1f}"
        done.append(f"{sid}: {old} \u2192 {float(val):.1f} \u00b0C")
    desc = "Judge challenge \u2014 hypothetical WBGT changed (" + "; ".join(done) + ")." if done else ""
    if unknown:
        desc += f" Unknown slot(s) ignored: {', '.join(unknown)}."
    return out, desc
