"""Generate the deterministic SYNTHETIC datasets used by HeatWise AI.

    python scripts/generate_synthetic_data.py

Writes
  data/*.csv                       richer showcase scenario (8 hourly slots, 10 tasks, 3 crews)
  data/fixture_four_slot/*.csv     tiny regression fixture (WBGT 26,28,30,27; one crew; 4 tasks)

Everything is hypothetical. WBGT values are NOT measurements and no value is a
safety threshold. Crew ids are fictitious; there are no names or personal data.
The only random element is +/-0.3 degC jitter on the showcase WBGT profile,
drawn from random.Random(SEED), so re-running reproduces identical files.
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SEED = 2026
DATA_DIR = ROOT / "data"
FIXTURE_DIR = DATA_DIR / "fixture_four_slot"


def _slots(wbgt: list, first_hour: int = 9) -> pd.DataFrame:
    rows = []
    for i, w in enumerate(wbgt):
        h = first_hour + i
        rows.append({"slot_id": f"S{i + 1}", "start_time": f"{h:02d}:00", "end_time": f"{h + 1:02d}:00",
                     "wbgt_c": f"{w:.1f}", "data_origin": "synthetic"})
    return pd.DataFrame(rows)


def _rules(tasks: pd.DataFrame, slots: pd.DataFrame, denied: dict) -> pd.DataFrame:
    rows = []
    for tid in tasks["task_id"]:
        for sid in slots["slot_id"]:
            reason = denied.get((tid, sid))
            rows.append({"task_id": tid, "slot_id": sid, "allowed": "false" if reason else "true",
                         "reason": reason or "no restriction in this synthetic scenario"})
    return pd.DataFrame(rows)


def showcase_tables(seed: int = SEED) -> dict:
    rng = random.Random(seed)
    profile = [26.0, 27.2, 28.6, 29.8, 30.6, 30.1, 28.9, 27.5]   # hypothetical diurnal-style shape
    wbgt = [round(p + rng.uniform(-0.3, 0.3), 1) for p in profile]
    slots = _slots(wbgt)

    T = [  # id, name, workload, skill, earliest, deadline, baseline, movable
        ("T01", "Yard cargo restacking", "Heavy", "lifting", "S1", "S8", "S4", "true"),
        ("T02", "Quay-side equipment visual inspection", "Light", "inspection", "S1", "S8", "S5", "true"),
        ("T03", "Pipe-rack bracket touch-up", "Moderate", "maintenance", "S2", "S7", "S5", "true"),
        ("T04", "Pallet loading to trucks", "Heavy", "logistics", "S1", "S6", "S5", "true"),
        ("T05", "Drainage channel cleaning", "Moderate", "cleaning", "S1", "S8", "S4", "true"),
        ("T06", "Shift hand-over walk-through", "Light", "inspection", "S8", "S8", "S8", "false"),
        ("T07", "Bulk bag transfer", "Heavy", "lifting", "S2", "S7", "S6", "true"),
        ("T08", "Yard sweeping", "Light", "cleaning", "S1", "S8", "S3", "true"),
        ("T09", "Vendor delivery receipt (fixed appointment)", "Moderate", "logistics", "S4", "S4", "S4", "false"),
        ("T10", "Lighting fixture servicing", "Moderate", "maintenance", "S3", "S8", "S6", "true"),
    ]
    tasks = pd.DataFrame([{
        "task_id": a, "task_name": b, "workload": c, "required_skill": d, "duration_slots": "1",
        "earliest_slot": e, "deadline_slot": f, "baseline_slot": g, "movable": h} for a, b, c, d, e, f, g, h in T])

    crews = pd.DataFrame([
        {"crew_id": "CREW-A", "skills": "lifting;logistics;inspection",
         "available_slots": ";".join(f"S{i}" for i in range(1, 9)), "max_tasks": "6"},
        {"crew_id": "CREW-B", "skills": "maintenance;cleaning;inspection",
         "available_slots": ";".join(f"S{i}" for i in range(2, 9)), "max_tasks": "5"},
        {"crew_id": "CREW-C", "skills": "lifting;logistics;cleaning",
         "available_slots": ";".join(f"S{i}" for i in range(1, 7)), "max_tasks": "5"},
    ])

    denied = {
        ("T04", "S1"): "hypothetical planning restriction: loading gate not yet open",
        ("T01", "S8"): "hypothetical planning restriction: yard hand-over window, no restacking",
        ("T07", "S2"): "hypothetical planning restriction: bag staging area not ready",
        ("T05", "S7"): "hypothetical planning restriction: drainage access window closed",
        ("T05", "S8"): "hypothetical planning restriction: drainage access window closed",
        ("T03", "S2"): "hypothetical planning restriction: bracket stock not yet delivered",
        ("T10", "S3"): "hypothetical planning restriction: lighting circuit shared with another job",
        ("T10", "S4"): "hypothetical planning restriction: lighting circuit shared with another job",
    }
    return {"heat_slots": slots, "tasks": tasks, "crews": crews, "assignment_rules": _rules(tasks, slots, denied)}


def fixture_tables() -> dict:
    slots = _slots([26.0, 28.0, 30.0, 27.0])
    tasks = pd.DataFrame([{
        "task_id": f"F{i + 1}", "task_name": f"Fixture task {i + 1}", "workload": wl, "required_skill": "general",
        "duration_slots": "1", "earliest_slot": "S1", "deadline_slot": "S4", "baseline_slot": f"S{i + 1}",
        "movable": "true"} for i, wl in enumerate(["Moderate", "Light", "Heavy", "Moderate"])])
    crews = pd.DataFrame([{"crew_id": "CREW-X", "skills": "general", "available_slots": "S1;S2;S3;S4",
                           "max_tasks": "4"}])
    return {"heat_slots": slots, "tasks": tasks, "crews": crews, "assignment_rules": _rules(tasks, slots, {})}


def write_tables(tables: dict, directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df.to_csv(directory / f"{name}.csv", index=False, lineterminator="\n")


def main() -> None:
    from src.validator import validate_tables

    for label, tables, out in (("showcase", showcase_tables(), DATA_DIR),
                               ("fixture", fixture_tables(), FIXTURE_DIR)):
        rep = validate_tables(tables)
        if not rep.ok:
            raise SystemExit(f"Generated {label} data failed validation: " + "; ".join(map(str, rep.errors)))
        write_tables(tables, out)
        print(f"wrote {label} data -> {out.relative_to(ROOT)} "
              f"({len(tables['tasks'])} tasks, {len(tables['heat_slots'])} slots, {len(tables['crews'])} crews)")


if __name__ == "__main__":
    main()
