"""EXPERIMENTAL scheduling-preference proxy.

This is NOT a medical risk score, heat-illness predictor or exposure limit.
Workload weights are team-selected planning weights; the WBGT values are
hypothetical inputs. Centering by the day's minimum rounded WBGT only removes a
constant offset so that the coolest slot has relative value 0; it does not
change which schedule is optimal (every task is assigned exactly once).

    relative_wbgt_tenths[s] = round(10*wbgt[s]) - min_s round(10*wbgt[s])
    PrimaryCost = sum_j workload_weight[j] * relative_wbgt_tenths[slot(j)]

Display value = PrimaryCost / 10 ("relative planning-priority units").
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable, Optional, Sequence

from .schemas import WORKLOAD_WEIGHT, Assignment, Problem, Slot


def wbgt_to_tenths(wbgt_c: float) -> int:
    """round(10 * wbgt) using decimal half-up (deterministic for x.x5 inputs)."""
    return int((Decimal(str(wbgt_c)) * 10).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def relative_tenths(slots: Sequence[Slot]) -> list:
    tenths = [wbgt_to_tenths(s.wbgt_c) for s in slots]
    if not tenths:
        return []
    lo = min(tenths)
    return [t - lo for t in tenths]


def has_sub_tenth_precision(slots: Iterable[Slot]) -> bool:
    return any(Decimal(str(s.wbgt_c)) != Decimal(str(s.wbgt_c)).quantize(Decimal("0.1")) for s in slots)


def workload_weight(workload: str) -> int:
    return WORKLOAD_WEIGHT[workload]


def schedule_cost_tenths(problem: Problem, assignments: Iterable[Assignment]) -> int:
    """Independently recompute PrimaryCost (tenths) from raw problem data."""
    rel = relative_tenths(problem.slots)
    total = 0
    for a in assignments:
        task = problem.task(a.task_id)
        total += workload_weight(task.workload) * rel[a.slot_index]
    return total


def baseline_cost_tenths(problem: Problem) -> int:
    """Cost of the submitted baseline slots (crew choice does not affect cost)."""
    rel = relative_tenths(problem.slots)
    return sum(workload_weight(t.workload) * rel[t.baseline] for t in problem.tasks)


def to_units(tenths: Optional[int]) -> Optional[float]:
    return None if tenths is None else tenths / 10.0


@dataclass(frozen=True)
class Comparison:
    kind: str                 # lower | equal | higher | baseline_zero | baseline_invalid | not_proven | none
    baseline_units: Optional[float]
    optimised_units: Optional[float]
    pct_change: Optional[float]   # negative = lower score; None when undefined
    message: str


def compare_scores(
    baseline_tenths: Optional[int],
    optimised_tenths: Optional[int],
    baseline_valid: bool,
    optimum_proven: bool,
) -> Comparison:
    """Honest comparison wording. Never claims safety, and never divides by zero."""
    if optimised_tenths is None:
        return Comparison("none", to_units(baseline_tenths) if baseline_valid else None, None, None,
                          "No optimised schedule is available, so no comparison is made.")
    opt_u = to_units(optimised_tenths)
    if not baseline_valid or baseline_tenths is None:
        return Comparison("baseline_invalid", None, opt_u, None,
                          "The original baseline violates hard constraints (baseline invalid), so no "
                          "before/after improvement is calculated.")
    base_u = to_units(baseline_tenths)
    suffix = "" if optimum_proven else " Best found; optimality not proven."
    if baseline_tenths == 0:
        if optimised_tenths == 0:
            return Comparison("baseline_zero", base_u, opt_u, None,
                              "Baseline score is 0 and the optimised score is 0: percentage change is "
                              "undefined and no improvement is claimed." + suffix)
        return Comparison("baseline_zero", base_u, opt_u, None,
                          "Baseline score is 0, so a percentage change is undefined." + suffix)
    pct = (optimised_tenths - baseline_tenths) / baseline_tenths * 100.0
    if optimised_tenths < baseline_tenths:
        return Comparison("lower", base_u, opt_u, pct,
                          f"Experimental planning-priority score is lower than the baseline "
                          f"({base_u:.1f} -> {opt_u:.1f}, {pct:+.1f}%). This is a proxy, not a measure of "
                          f"risk." + suffix)
    if optimised_tenths == baseline_tenths:
        return Comparison("equal", base_u, opt_u, 0.0,
                          "Scores are equal; no improvement is claimed." + suffix)
    return Comparison("higher", base_u, opt_u, pct,
                      "The optimised score is higher than the baseline. This should not occur for a "
                      "proven optimum; treat as a defect or an unproven result." + suffix)
