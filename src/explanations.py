"""Explainability layer.

Every statement is generated from the actual problem data and solver output.
Counterfactual alternatives are real re-solves (task forced into another slot),
not templated claims. Wording never calls a schedule safe/approved/compliant.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from .baseline import BaselineResult
from .optimizer import (
    OptimizationResult, SolverSettings, crew_reason, evaluate_forced, slot_reasons,
)
from .planning_score import relative_tenths, workload_weight
from .schemas import HUMAN_REVIEW_STATE, WORKLOAD_WEIGHT, Problem

# Words that dynamic (generated) text must never contain.
FORBIDDEN_CLAIMS = re.compile(
    r"\b(safe|safer|safest|safely|approved|compliant|certified|guarantee[sd]?|prevents?|"
    r"reduces? (the )?risk|illness)\b", re.IGNORECASE)


def forbidden_claims(text: str) -> list:
    return sorted({m.group(0).lower() for m in FORBIDDEN_CLAIMS.finditer(text)})


WEIGHTING_NOTE = (
    "Experimental scheduling-preference proxy: PrimaryCost = sum over tasks of workload_weight x "
    "relative_wbgt_tenths(slot). Weights Light=1, Moderate=2, Heavy=4 are team-selected planning weights, "
    "not official exposure or physiology factors. relative_wbgt_tenths subtracts the day's lowest rounded "
    "WBGT only so the coolest slot is 0 (a constant offset that cannot change which schedule is optimal). "
    "The score has no clinical interpretation and is not a validated occupational heat-risk assessment: "
    "a lower proxy value does not demonstrate better working conditions."
)

ASSUMPTIONS = [
    "All WBGT values are hypothetical synthetic inputs, not measurements and not derived from air temperature or humidity.",
    "Workload labels (Light/Moderate/Heavy) are coarse planning categories, not validated metabolic-rate classes.",
    "The weights 1/2/4 are an illustrative team choice; no evidence is claimed that they reflect physiological strain.",
    "Allow/deny rules in assignment_rules.csv are hypothetical planning restrictions, not certified approvals.",
    "Tasks last exactly one slot; breaks, rest cycles, acclimatisation and cumulative exposure are not modelled.",
    "Baseline crews are derived deterministically because tasks.csv stores baseline slots only.",
]

MISSING_VALIDATIONS = [
    "Site-specific WBGT measurements from calibrated instruments (none are used here).",
    "Review by a qualified EHS / occupational-health professional.",
    "Comparison against applicable official guidance (e.g. Malaysia DOSH heat-stress guideline) and legal duties — not performed.",
    "Empirical validation of the workload weights or of the score against any outcome — not performed.",
    "Worker-level factors, acclimatisation, clothing, rest/water provisions — deliberately not modelled; no personal data is used.",
    "Pilot with real planners and operations constraints — FUTURE WORK.",
]


@dataclass
class Alternative:
    slot_id: str
    wbgt_c: float
    rel_tenths: int
    crews: list
    cf_status: Optional[str]            # status of the counterfactual solve
    cf_total_tenths: Optional[int]
    delta_total_tenths: Optional[int]
    note: str


@dataclass
class TaskExplanation:
    task_id: str
    task_name: str
    workload: str
    weight: int
    priority_rank: int                  # 1 = highest planning weight present in this problem
    movable: bool
    locked: bool                        # judge-challenge lock
    baseline_slot: str
    baseline_wbgt_c: float
    baseline_rel_tenths: int
    assigned_slot: str
    assigned_wbgt_c: float
    assigned_crew: str
    assigned_rel_tenths: int
    moved: bool
    contribution_before_tenths: int
    contribution_after_tenths: int
    delta_contribution_tenths: int
    eligible_crews_at_assigned: list    # skill + availability only (occupancy is handled by the solver)
    window: str
    reason: str
    constraints: list = field(default_factory=list)      # human-readable constraint summary
    restrictions: list = field(default_factory=list)     # [{"slot":..., "reasons":[...]}]
    alternatives: list = field(default_factory=list)


@dataclass
class Explanation:
    tasks: list
    weighting_note: str = WEIGHTING_NOTE
    assumptions: list = field(default_factory=lambda: list(ASSUMPTIONS))
    missing_validations: list = field(default_factory=lambda: list(MISSING_VALIDATIONS))
    review_state: str = HUMAN_REVIEW_STATE
    denied_rules: list = field(default_factory=list)     # [(task_id, slot_id, reason)]
    result_label: str = ""


def _units(t: int) -> str:
    return f"{t / 10:.1f}"


def _priority_ranks(problem: Problem) -> dict:
    weights = sorted({workload_weight(t.workload) for t in problem.tasks}, reverse=True)
    return {w: i + 1 for i, w in enumerate(weights)}


def explain(problem: Problem, baseline: BaselineResult, result: OptimizationResult,
            settings: Optional[SolverSettings] = None, max_alternatives: int = 3,
            counterfactuals: bool = True, locks: Optional[dict] = None) -> Optional[Explanation]:
    """Build the explanation for a produced schedule (None if there is no schedule)."""
    if not result.has_schedule:
        return None
    locks = locks or {}
    rel = relative_tenths(problem.slots)
    ranks = _priority_ranks(problem)
    amap = {a.task_id: a for a in result.assignments}
    total = result.cost_tenths
    proven = result.primary_proven
    out = []
    for t in problem.tasks:
        a = amap[t.task_id]
        w = workload_weight(t.workload)
        b_sl, a_sl = problem.slots[t.baseline], problem.slots[a.slot_index]
        b_sid, a_sid = b_sl.slot_id, a_sl.slot_id
        moved = a.slot_index != t.baseline
        before, after = w * rel[t.baseline], w * rel[a.slot_index]
        delta = after - before
        locked = t.task_id in locks
        window = f"{problem.slots[t.earliest].slot_id}–{problem.slots[t.deadline].slot_id}"
        eligible = [c.crew_id for c in problem.crews if crew_reason(problem, t, c, a.slot_index) is None]

        restrictions = []
        n_denied = 0
        for s in range(len(problem.slots)):
            rs = slot_reasons(problem, t, s)
            if rs:
                restrictions.append({"slot": problem.slots[s].slot_id, "reasons": rs})
                n_denied += 1
        skilled = [c.crew_id for c in problem.crews if t.required_skill in c.skills]
        crew_obj = problem.crew(a.crew_id)
        constraints = [f"window {window}",
                       "fixed at its baseline slot (movable=false)" if not t.movable else "movable",
                       f"{n_denied} of {len(problem.slots)} slots excluded by window / fixed / allow-rules",
                       f"requires skill '{t.required_skill}'; skilled crews: {', '.join(skilled) or 'none'}",
                       f"assigned crew {a.crew_id} has max_tasks {crew_obj.max_tasks}"]
        if locked:
            constraints.append(f"locked by judge challenge at {problem.slots[locks[t.task_id]].slot_id}")

        numbers = (f"Hypothetical WBGT {b_sl.wbgt_c:.1f} → {a_sl.wbgt_c:.1f} °C "
                   f"(relative +{rel[t.baseline] / 10:.1f} → +{rel[a.slot_index] / 10:.1f} °C); "
                   f"{t.workload} task, planning weight {w} (priority rank {ranks[w]}); proxy contribution "
                   f"{_units(before)} → {_units(after)} units (change {delta / 10:+.1f}).")
        crews_txt = f" Crews eligible in {a_sid}: {', '.join(eligible) or 'none'}; assigned {a.crew_id}."
        prefix = f"Locked by judge challenge at {a_sid}. " if locked else ""
        if not t.movable:
            reason = (f"{prefix}Fixed task: hard constraint keeps it at baseline slot {b_sid} "
                      f"(movable=false). Only its crew could vary. {numbers}{crews_txt}")
        elif moved:
            reason = f"{prefix}Moved {b_sid} → {a_sid}. {numbers}{crews_txt}"
            if before == after:
                reason += " Its own contribution is unchanged; the move was needed to make room for other tasks."
            else:
                reason += (" Hard constraints (skill, availability, window, allow-rules, crew capacity) were kept.")
        else:
            qual = "an optimal schedule" if proven else "the best schedule found"
            reason = (f"{prefix}Kept at baseline slot {b_sid}: staying is consistent with {qual} under the "
                      f"hard constraints. {numbers}{crews_txt}")

        alts = []
        if t.movable and not locked:
            cands = []
            for s in range(len(problem.slots)):
                if s == a.slot_index or slot_reasons(problem, t, s):
                    continue
                crews = [c.crew_id for c in problem.crews if crew_reason(problem, t, c, s) is None]
                if crews:
                    cands.append((rel[s], s, crews))
            cands.sort()
            for _, s, crews in cands[:max_alternatives]:
                sid = problem.slots[s].slot_id
                st = cf = d = None
                if counterfactuals:
                    st, cf = evaluate_forced(problem, t.task_id, s, settings, locks=locks)
                    d = None if cf is None else cf - total
                if not counterfactuals:
                    note = "Allowed alternative (counterfactual solve not run)."
                elif cf is None and st == "INFEASIBLE":
                    note = (f"Forcing {t.task_id} into {sid} leaves no schedule that satisfies all hard "
                            f"constraints.")
                elif cf is None:
                    note = f"Counterfactual solve ended with status {st}; no conclusion drawn."
                elif d > 0:
                    note = (f"Best total score with {t.task_id} forced into {sid} is {_units(cf)} "
                            f"(+{_units(d)} vs. {_units(total)}): other tasks would lose better slots or crews.")
                elif d == 0:
                    note = (f"Ties on total score ({_units(cf)}); the fewer-moves tie-break decides between "
                            f"tied schedules.")
                else:
                    note = ("Counterfactual score is below the reported optimum — this indicates the "
                            "reported result was not proven optimal.")
                alts.append(Alternative(problem.slots[s].slot_id, problem.slots[s].wbgt_c, rel[s], crews,
                                        st, cf, d, note))
        out.append(TaskExplanation(
            t.task_id, t.task_name, t.workload, w, ranks[w], t.movable, locked, b_sid, b_sl.wbgt_c,
            rel[t.baseline], a_sid, a_sl.wbgt_c, a.crew_id, rel[a.slot_index], moved, before, after, delta,
            eligible, window, reason, constraints, restrictions, alts))

    denied = []
    for (tid, s), (allowed, why) in sorted(problem.rules.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        if not allowed:
            denied.append((tid, problem.slots[s].slot_id, why))
    return Explanation(out, denied_rules=denied, result_label=result.headline)


def tradeoff_summary(curve: list, result: OptimizationResult) -> list:
    """Plain-language trade-off lines generated from the computed score-vs-moves curve."""
    pts = [p for p in curve if p["cost_tenths"] is not None]
    if not pts or not result.has_schedule:
        return []
    best = pts[-1]
    lines = [f"Lowest experimental score found: {best['cost_tenths'] / 10:.1f} units. It first becomes reachable "
             f"when up to {best['max_moves']} task(s) may move; HeatWise returns the minimum-score plan with the "
             f"fewest moves ({result.moves})."]
    for p in curve[:-1] if curve[-1] is best else curve:
        if p["cost_tenths"] is None:
            lines.append(f"At most {p['max_moves']} move(s): no schedule satisfies all hard constraints.")
        else:
            gap = p["cost_tenths"] - best["cost_tenths"]
            lines.append(f"At most {p['max_moves']} move(s): lowest score {p['cost_tenths'] / 10:.1f} "
                         f"(+{gap / 10:.1f} units above the minimum).")
    lines.append("HeatWise minimises the experimental score first and operational disruption (moved tasks) second; "
                 "it never accepts a higher score just to move fewer tasks. The list above shows what such a "
                 "trade would cost in proxy units so a planner can decide. Proxy values are not measures of "
                 "occupational heat risk.")
    return lines
