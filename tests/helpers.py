"""Shared builders for tests (raw string tables -> validated Problem)."""
from __future__ import annotations

import pandas as pd

from src.baseline import build_baseline
from src.validator import validate_tables


def make_tables(wbgt, tasks, crews, denied=None, rules_default_allow=True):
    """wbgt: list[float]; tasks: list of dicts/tuples; crews: list of dicts.

    task tuple: (id, workload, skill, earliest, deadline, baseline, movable) with slot numbers 1-based.
    crew dict: {"id","skills","slots":[1-based],"max"}
    """
    slots = pd.DataFrame([{"slot_id": f"S{i + 1}", "start_time": f"{9 + i:02d}:00", "end_time": f"{10 + i:02d}:00",
                           "wbgt_c": f"{w:.1f}", "data_origin": "synthetic"} for i, w in enumerate(wbgt)])
    trows = []
    for tid, wl, skill, e, d, b, mv in tasks:
        trows.append({"task_id": tid, "task_name": f"Test task {tid}", "workload": wl, "required_skill": skill,
                      "duration_slots": "1", "earliest_slot": f"S{e}", "deadline_slot": f"S{d}",
                      "baseline_slot": f"S{b}", "movable": "true" if mv else "false"})
    tdf = pd.DataFrame(trows)
    cdf = pd.DataFrame([{"crew_id": c["id"], "skills": ";".join(c["skills"]) if not isinstance(c["skills"], str)
                         else c["skills"], "available_slots": ";".join(f"S{s}" for s in c["slots"]),
                         "max_tasks": str(c["max"])} for c in crews])
    denied = denied or {}
    rrows = []
    for tid in tdf["task_id"]:
        for sid in slots["slot_id"]:
            key = (tid, sid)
            ok = rules_default_allow and key not in denied
            rrows.append({"task_id": tid, "slot_id": sid, "allowed": "true" if ok else "false",
                          "reason": denied.get(key, "test rule") if not ok else "ok"})
    return {"heat_slots": slots, "tasks": tdf, "crews": cdf, "assignment_rules": pd.DataFrame(rrows)}


def make_problem(*args, **kw):
    rep = validate_tables(make_tables(*args, **kw))
    assert rep.ok, [str(i) for i in rep.issues]
    return rep.problem


def fixture_problem():
    """Spec fixture: WBGT 26,28,30,27; one crew; tasks Moderate, Light, Heavy, Moderate at S1..S4."""
    return make_problem(
        [26.0, 28.0, 30.0, 27.0],
        [("F1", "Moderate", "general", 1, 4, 1, True), ("F2", "Light", "general", 1, 4, 2, True),
         ("F3", "Heavy", "general", 1, 4, 3, True), ("F4", "Moderate", "general", 1, 4, 4, True)],
        [{"id": "CREW-X", "skills": ["general"], "slots": [1, 2, 3, 4], "max": 4}])


def baseline_of(problem):
    b = build_baseline(problem)
    assert b.valid, [v.message for v in b.violations]
    return b
