"""Original (baseline) schedule handling.

tasks.csv stores only the baseline SLOT of each task. A baseline schedule also
needs a crew per task, so a conflict-free crew assignment for the fixed baseline
slots is derived with a small CP-SAT feasibility model (preferring lower crew
order for determinism). The result is then checked by the independent
validator. If the baseline breaks hard constraints it is reported as
"baseline invalid" and no before/after improvement is ever computed from it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from ortools.sat.python import cp_model

from .planning_score import baseline_cost_tenths, schedule_cost_tenths
from .schemas import Assignment, Problem
from .validator import Violation, validate_schedule


@dataclass
class BaselineResult:
    valid: bool
    assignments: Optional[list] = None
    cost_tenths: Optional[int] = None            # only set when valid
    slot_cost_tenths: int = 0                    # informational score of the submitted slots
    violations: list = field(default_factory=list)
    crew_map: Optional[dict] = None              # task_id -> derived baseline crew_id
    note: str = ""


def build_baseline(problem: Problem) -> BaselineResult:
    slot_cost = baseline_cost_tenths(problem)
    viol: list = []
    for t in problem.tasks:
        b = t.baseline
        sid = problem.slots[b].slot_id
        if not (t.earliest <= b <= t.deadline):
            viol.append(Violation("C4", f"Baseline slot {sid} of {t.task_id} is outside its window "
                                        f"{problem.slots[t.earliest].slot_id}-{problem.slots[t.deadline].slot_id}.",
                                  t.task_id))
        rule = problem.rules.get((t.task_id, b))
        if rule is None:
            viol.append(Violation("C6", f"Baseline {t.task_id}/{sid} has no allow-rule (missing = not allowed).",
                                  t.task_id))
        elif not rule[0]:
            viol.append(Violation("C6", f"Baseline {t.task_id}/{sid} is denied: {rule[1] or 'no reason'}.",
                                  t.task_id))
        if not any(t.required_skill in c.skills and b in c.available for c in problem.crews):
            viol.append(Violation("C3", f"No crew with skill '{t.required_skill}' is available in {sid} "
                                        f"for baseline task {t.task_id}.", t.task_id))
    if viol:
        return BaselineResult(False, None, None, slot_cost, viol, None,
                              "baseline invalid: slot-level hard constraints violated")

    m = cp_model.CpModel()
    x = {}
    for t in problem.tasks:
        lits = []
        for ci, c in enumerate(problem.crews):
            if t.required_skill in c.skills and t.baseline in c.available:
                v = m.NewBoolVar(f"b_{t.task_id}_{c.crew_id}")
                x[(t.task_id, c.crew_id)] = (v, ci)
                lits.append(v)
        m.AddExactlyOne(lits)
    for c in problem.crews:
        by_slot: dict = {}
        mine = []
        for t in problem.tasks:
            if (t.task_id, c.crew_id) in x:
                v = x[(t.task_id, c.crew_id)][0]
                by_slot.setdefault(t.baseline, []).append(v)
                mine.append(v)
        for lits in by_slot.values():
            if len(lits) > 1:
                m.AddAtMostOne(lits)
        if mine:
            m.Add(sum(mine) <= c.max_tasks)
    m.Minimize(sum(ci * v for (v, ci) in x.values()))
    s = cp_model.CpSolver()
    s.parameters.max_time_in_seconds = 5.0
    s.parameters.num_workers = 1
    s.parameters.random_seed = 0
    st = s.Solve(m)
    if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        viol.append(Violation("C2", "No conflict-free crew assignment exists for the baseline slots "
                                    "(crew double-booking in a slot or max_tasks exceeded)."))
        return BaselineResult(False, None, None, slot_cost, viol, None,
                              "baseline invalid: crew/slot conflicts or max_tasks")
    assigns = [Assignment(t.task_id, t.baseline, c.crew_id)
               for t in problem.tasks for c in problem.crews
               if (t.task_id, c.crew_id) in x and s.BooleanValue(x[(t.task_id, c.crew_id)][0])]
    rep = validate_schedule(problem, assigns)
    if not rep.valid:
        return BaselineResult(False, None, None, slot_cost, rep.violations, None,
                              "baseline invalid: independent validator rejected derived crew assignment")
    return BaselineResult(True, assigns, schedule_cost_tenths(problem, assigns), slot_cost, [],
                          {a.task_id: a.crew_id for a in assigns},
                          "Baseline crews derived deterministically (tasks.csv stores baseline slots only).")
