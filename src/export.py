"""CSV / JSON export. Every export carries the synthetic-data label and disclaimer."""
from __future__ import annotations

import io
import json
from dataclasses import asdict
from typing import Optional

import ortools

from .baseline import BaselineResult
from .explanations import Explanation, tradeoff_summary
from .optimizer import OptimizationResult
from .planning_score import compare_scores
from .schemas import DISCLAIMER, HUMAN_REVIEW_STATE, SYNTHETIC_LABEL, Problem


def _header_lines(extra: Optional[list] = None) -> list:
    lines = [f"# {SYNTHETIC_LABEL}", f"# {DISCLAIMER}", f"# review_state: {HUMAN_REVIEW_STATE}",
             "# score units: relative planning-priority units (experimental proxy; no clinical meaning)",
             f"# solver: Google OR-Tools CP-SAT {ortools.__version__}"]
    return lines + (extra or [])


def schedule_rows(problem: Problem, baseline: BaselineResult, result: OptimizationResult) -> list:
    base_crew = baseline.crew_map or {}
    rows = []
    amap = {a.task_id: a for a in (result.assignments or [])}
    for t in problem.tasks:
        a = amap.get(t.task_id)
        rows.append({
            "task_id": t.task_id, "task_name": t.task_name, "workload": t.workload, "movable": t.movable,
            "baseline_slot": problem.slots[t.baseline].slot_id,
            "baseline_crew": base_crew.get(t.task_id, ""),
            "optimised_slot": problem.slots[a.slot_index].slot_id if a else "",
            "optimised_crew": a.crew_id if a else "",
            "moved": (a.slot_index != t.baseline) if a else "",
        })
    return rows


def schedule_csv(problem: Problem, baseline: BaselineResult, result: OptimizationResult) -> str:
    import csv

    buf = io.StringIO()
    for ln in _header_lines([f"# solver_status: {result.status}", f"# headline: {result.headline}"]):
        buf.write(ln + "\n")
    rows = schedule_rows(problem, baseline, result)
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def result_dict(problem: Problem, baseline: BaselineResult, result: OptimizationResult,
                explanation: Optional[Explanation], tradeoff: Optional[list] = None,
                challenge: Optional[dict] = None) -> dict:
    cmp = compare_scores(baseline.cost_tenths, result.cost_tenths, baseline.valid, result.primary_proven)
    return {
        "label": SYNTHETIC_LABEL,
        "disclaimer": DISCLAIMER,
        "review_state": HUMAN_REVIEW_STATE,
        "solver": {"name": "Google OR-Tools CP-SAT", "version": ortools.__version__,
                   "status": result.status, "headline": result.headline,
                   "pass1_status": result.pass1_status, "pass2_status": result.pass2_status,
                   "primary_proven_optimal": result.primary_proven,
                   "secondary_proven_optimal": result.secondary_proven,
                   "solve_seconds": round(result.solve_seconds, 4),
                   "variables": result.n_variables, "constraints": result.n_constraints,
                   "time_limit_s_per_pass": getattr(result.settings, "time_limit_s", None)},
        "scores_units": {"baseline": cmp.baseline_units, "optimised": cmp.optimised_units,
                         "pct_change": cmp.pct_change, "comparison": cmp.message},
        "baseline_valid": baseline.valid,
        "baseline_violations": [v.message for v in baseline.violations],
        "moves": result.moves,
        "hard_constraint_checks": [asdict(c) for c in result.report.checks] if result.report else [],
        "messages": list(result.messages),
        "schedule": schedule_rows(problem, baseline, result) if result.has_schedule else [],
        "explanations": [asdict(t) for t in explanation.tasks] if explanation else [],
        "weighting_note": explanation.weighting_note if explanation else None,
        "assumptions": explanation.assumptions if explanation else [],
        "missing_real_world_validations": explanation.missing_validations if explanation else [],
        "applied_denied_rules": [list(r) for r in explanation.denied_rules] if explanation else [],
        "tradeoff_score_vs_moves": [
            {"max_moves": p["max_moves"], "score_units": None if p["cost_tenths"] is None else p["cost_tenths"] / 10,
             "status": p["status"]} for p in (tradeoff or [])],
        "tradeoff_summary": tradeoff_summary(tradeoff, result) if tradeoff else [],
        "judge_challenge": challenge or {},
    }


def result_json(problem, baseline, result, explanation, tradeoff=None, challenge=None) -> str:
    return json.dumps(result_dict(problem, baseline, result, explanation, tradeoff, challenge), indent=2,
                      ensure_ascii=False)


def explanations_csv(explanation: Explanation) -> str:
    import csv

    buf = io.StringIO()
    for ln in _header_lines():
        buf.write(ln + "\n")
    fields = ["task_id", "task_name", "workload", "weight", "priority_rank", "movable", "locked", "window",
              "baseline_slot", "baseline_wbgt_c", "assigned_slot", "assigned_wbgt_c", "assigned_crew",
              "eligible_crews_at_assigned_slot", "moved", "contribution_before_units",
              "contribution_after_units", "delta_contribution_units", "reason"]
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    for t in explanation.tasks:
        w.writerow({"task_id": t.task_id, "task_name": t.task_name, "workload": t.workload, "weight": t.weight,
                    "priority_rank": t.priority_rank, "movable": t.movable, "locked": t.locked, "window": t.window,
                    "baseline_slot": t.baseline_slot, "baseline_wbgt_c": t.baseline_wbgt_c,
                    "assigned_slot": t.assigned_slot, "assigned_wbgt_c": t.assigned_wbgt_c,
                    "assigned_crew": t.assigned_crew,
                    "eligible_crews_at_assigned_slot": ";".join(t.eligible_crews_at_assigned), "moved": t.moved,
                    "contribution_before_units": t.contribution_before_tenths / 10,
                    "contribution_after_units": t.contribution_after_tenths / 10,
                    "delta_contribution_units": t.delta_contribution_tenths / 10, "reason": t.reason})
    return buf.getvalue()
