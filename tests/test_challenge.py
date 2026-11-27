"""Judge-challenge workflow (WBGT change, task lock), trade-off curve and generated explanations."""
import itertools
import random
from pathlib import Path

import pytest

from src.baseline import build_baseline
from src.data_loader import load_tables
from src.explanations import explain, forbidden_claims, tradeoff_summary
from src.export import explanations_csv, result_dict
from src.optimizer import optimise, task_options, tradeoff_curve
from src.planning_score import relative_tenths, schedule_cost_tenths
from src.scenarios import apply_wbgt_overrides
from src.schemas import Assignment
from src.validator import validate_schedule, validate_tables
from tests.helpers import baseline_of, fixture_problem, make_problem

ROOT = Path(__file__).resolve().parents[1]


def showcase_tables():
    return load_tables(ROOT / "data")[0]


def showcase():
    p = validate_tables(showcase_tables()).problem
    return p, baseline_of(p)


def brute(problem, locks=None, max_moves=None):
    """Exhaustive search with the independent validator: min (cost) subject to optional locks / move cap."""
    opts = [task_options(problem, t) for t in problem.tasks]
    best = None
    for combo in itertools.product(*opts):
        asg = [Assignment(t.task_id, s, c) for t, (s, c) in zip(problem.tasks, combo)]
        if not validate_schedule(problem, asg, locks=locks).valid:
            continue
        moves = sum(1 for a, t in zip(asg, problem.tasks) if a.slot_index != t.baseline)
        if max_moves is not None and moves > max_moves:
            continue
        cost = schedule_cost_tenths(problem, asg)
        if best is None or (cost, moves) < best:
            best = (cost, moves)
    return best


def random_problem(seed):
    rnd = random.Random(seed)
    n_slots, n_tasks = rnd.randint(3, 5), rnd.randint(3, 4)
    wbgt = [round(rnd.uniform(24, 33), 1) for _ in range(n_slots)]
    tasks = []
    for i in range(n_tasks):
        e = rnd.randint(1, n_slots)
        d = rnd.randint(e, n_slots)
        tasks.append((f"T{i}", rnd.choice(["Light", "Moderate", "Heavy"]), "a", e, d, rnd.randint(e, d), True))
    crews = [{"id": "C1", "skills": ["a"], "slots": list(range(1, n_slots + 1)), "max": 3},
             {"id": "C2", "skills": ["a"], "slots": list(range(1, n_slots + 1)), "max": 3}]
    return make_problem(wbgt, tasks, crews)


# ------------------------------------------------------------------ WBGT override
def test_wbgt_override_changes_table_and_objective():
    t = showcase_tables()
    t2, desc = apply_wbgt_overrides(t, {"S4": 35.0})
    assert t2["heat_slots"].loc[t2["heat_slots"]["slot_id"] == "S4", "wbgt_c"].iloc[0] == "35.0"
    assert t["heat_slots"].loc[3, "wbgt_c"] != "35.0"            # original table untouched
    assert "S4" in desc
    p2 = validate_tables(t2).problem
    p1, _ = showcase()
    assert relative_tenths(p2.slots) != relative_tenths(p1.slots)
    r2 = optimise(p2)
    assert r2.status == "OPTIMAL" and r2.cost_tenths == schedule_cost_tenths(p2, r2.assignments)


def test_wbgt_override_unknown_slot_is_reported_not_applied():
    t2, desc = apply_wbgt_overrides(showcase_tables(), {"S99": 40.0})
    assert "S99" in desc and t2["heat_slots"].equals(showcase_tables()["heat_slots"])


def test_wbgt_challenge_matches_exhaustive_search_on_fixture():
    p = fixture_problem()
    for changed in ([26.0, 28.0, 24.0, 33.0], [30.0, 25.0, 27.0, 26.0]):
        tasks = [(t.task_id, t.workload, "general", 1, 4, t.baseline + 1, True) for t in p.tasks]
        p2 = make_problem(changed, tasks, [{"id": "CREW-X", "skills": ["general"], "slots": [1, 2, 3, 4], "max": 4}])
        assert optimise(p2).cost_tenths == brute(p2)[0]


# ------------------------------------------------------------------------- locks
def test_lock_is_honoured_and_validator_checks_it():
    p, b = showcase()
    r = optimise(p, baseline_crews=b.crew_map, locks={"T04": 4})
    assert r.status == "OPTIMAL" and r.locks == {"T04": 4}
    assert next(a.slot_index for a in r.assignments if a.task_id == "T04") == 4
    assert {c.code for c in r.report.checks} >= {"C9"} and all(c.passed for c in r.report.checks)
    # the same schedule violates a different lock
    rep = validate_schedule(p, r.assignments, locks={"T04": 1})
    assert not rep.valid and any(v.code == "C9" for v in rep.violations)


def test_lock_never_beats_unlocked_optimum():
    p, b = showcase()
    free = optimise(p, baseline_crews=b.crew_map)
    for tid, s in (("T04", 4), ("T01", 3), ("T07", 2)):
        r = optimise(p, baseline_crews=b.crew_map, locks={tid: s})
        if r.has_schedule:
            assert r.cost_tenths >= free.cost_tenths


def test_impossible_lock_is_infeasible_with_reason_and_no_schedule():
    p, _ = showcase()
    r = optimise(p, locks={"T04": 0})               # rule denies T04/S1 (loading gate)
    assert r.status == "INFEASIBLE" and not r.has_schedule
    assert any("T04" in m and "loading gate" in m for m in r.messages)


def test_conflicting_locks_diagnosed_as_lock_conflict():
    p, _ = showcase()
    r = optimise(p, locks={"T01": 2, "T04": 2, "T07": 2, "T05": 2})   # four tasks, three crews, one slot
    assert r.status == "INFEASIBLE" and not r.has_schedule
    assert any("lock" in m.lower() for m in r.messages)


def test_lock_on_fixed_task_other_slot_is_infeasible():
    p, _ = showcase()
    r = optimise(p, locks={"T09": 0})               # T09 is fixed at S4
    assert r.status == "INFEASIBLE"


@pytest.mark.parametrize("seed", range(25))
def test_locks_match_exhaustive_search(seed):
    p = random_problem(seed)
    rnd = random.Random(seed + 1000)
    t = rnd.choice(p.tasks)
    s = rnd.randrange(len(p.slots))
    locks = {t.task_id: s}
    expected = brute(p, locks=locks)
    r = optimise(p, locks=locks)
    if expected is None:
        assert r.status == "INFEASIBLE" and not r.has_schedule
    else:
        assert r.status == "OPTIMAL" and (r.cost_tenths, r.moves) == expected


def test_rerun_with_changed_challenge_recomputes():
    p, b = showcase()
    r1 = optimise(p, baseline_crews=b.crew_map)
    r2 = optimise(p, baseline_crews=b.crew_map, locks={"T04": 4})
    assert r1.cost_tenths != r2.cost_tenths


# ---------------------------------------------------------------- trade-off curve
def test_tradeoff_curve_is_monotone_ends_at_optimum_and_k0_is_baseline():
    p, b = showcase()
    c = tradeoff_curve(p, baseline_crews=b.crew_map)
    costs = [x["cost_tenths"] for x in c]
    assert costs == sorted(costs, reverse=True) and None not in costs
    assert c[0]["max_moves"] == 0 and c[0]["cost_tenths"] == b.cost_tenths      # 0 moves = original plan
    r = optimise(p, baseline_crews=b.crew_map)
    assert c[-1]["cost_tenths"] == r.cost_tenths
    assert c[-1]["max_moves"] == r.moves            # first k reaching the optimum = lexicographic move count
    assert all(x["max_moves"] < r.moves or x is c[-1] for x in c)


@pytest.mark.parametrize("seed", range(15))
def test_tradeoff_points_match_exhaustive_search(seed):
    p = random_problem(seed)
    for pt in tradeoff_curve(p):
        exp = brute(p, max_moves=pt["max_moves"])
        if exp is None:
            assert pt["cost_tenths"] is None
        else:
            assert pt["cost_tenths"] == exp[0]


def test_tradeoff_summary_text_is_generated_from_curve_and_claims_nothing():
    p, b = showcase()
    c = tradeoff_curve(p, baseline_crews=b.crew_map)
    r = optimise(p, baseline_crews=b.crew_map)
    lines = tradeoff_summary(c, r)
    text = " ".join(lines)
    assert f"{r.cost_tenths / 10:.1f}" in text and f"{c[0]['cost_tenths'] / 10:.1f}" in text
    assert "never accepts a higher score" in text and "not measures of occupational heat risk" in text
    for ln in lines:
        assert forbidden_claims(ln) == [], ln


def test_tradeoff_with_locks_respects_locks():
    p, b = showcase()
    c = tradeoff_curve(p, locks={"T04": 4}, baseline_crews=b.crew_map)
    r = optimise(p, locks={"T04": 4}, baseline_crews=b.crew_map)
    assert c and c[-1]["cost_tenths"] == r.cost_tenths


# --------------------------------------------- explanations come from the computed schedule
def test_explanation_fields_match_problem_and_schedule():
    p, b = showcase()
    r = optimise(p, baseline_crews=b.crew_map)
    ex = explain(p, b, r)
    amap = {a.task_id: a for a in r.assignments}
    rel = relative_tenths(p.slots)
    for t in ex.tasks:
        task = p.task(t.task_id)
        a = amap[t.task_id]
        assert t.baseline_wbgt_c == p.slots[task.baseline].wbgt_c
        assert t.assigned_wbgt_c == p.slots[a.slot_index].wbgt_c
        assert t.assigned_slot == p.slots[a.slot_index].slot_id and t.assigned_crew == a.crew_id
        assert t.delta_contribution_tenths == t.contribution_after_tenths - t.contribution_before_tenths
        assert t.contribution_after_tenths == t.weight * rel[a.slot_index]
        assert a.crew_id in t.eligible_crews_at_assigned
        assert f"{t.baseline_wbgt_c:.1f}" in t.reason and f"{t.assigned_wbgt_c:.1f}" in t.reason
        assert t.window in " ".join(t.constraints)
    assert sum(t.delta_contribution_tenths for t in ex.tasks) == r.cost_tenths - b.cost_tenths


def test_priority_rank_orders_heavy_first():
    p, b = showcase()
    ex = explain(p, b, optimise(p, baseline_crews=b.crew_map), counterfactuals=False)
    rank = {t.workload: t.priority_rank for t in ex.tasks}
    assert rank["Heavy"] < rank["Moderate"] < rank["Light"]


def test_explanation_changes_when_data_changes():
    t = showcase_tables()
    p1 = validate_tables(t).problem
    t2, _ = apply_wbgt_overrides(t, {"S1": 31.5, "S2": 24.0})
    p2 = validate_tables(t2).problem
    e1 = explain(p1, build_baseline(p1), optimise(p1), counterfactuals=False)
    e2 = explain(p2, build_baseline(p2), optimise(p2), counterfactuals=False)
    assert [x.reason for x in e1.tasks] != [x.reason for x in e2.tasks]
    t01 = next(x for x in e2.tasks if x.task_id == "T01")
    assert t01.assigned_wbgt_c == p2.slots[p2.slot_index(t01.assigned_slot)].wbgt_c


def test_locked_task_explanation_says_locked_and_has_no_alternatives():
    p, b = showcase()
    locks = {"T04": 4}
    r = optimise(p, baseline_crews=b.crew_map, locks=locks)
    ex = explain(p, b, r, locks=locks)
    t = next(x for x in ex.tasks if x.task_id == "T04")
    assert t.locked and t.reason.startswith("Locked by judge challenge") and t.alternatives == []
    assert any("locked by judge challenge" in c for c in t.constraints)


def test_counterfactuals_respect_locks():
    p, b = showcase()
    locks = {"T04": 4}
    r = optimise(p, baseline_crews=b.crew_map, locks=locks)
    ex = explain(p, b, r, locks=locks)
    for t in ex.tasks:
        for a in t.alternatives:
            if a.delta_total_tenths is not None:
                assert a.delta_total_tenths >= 0        # no counterfactual beats the locked optimum


def test_new_explanation_text_makes_no_forbidden_claims():
    p, b = showcase()
    locks = {"T04": 4}
    ex = explain(p, b, optimise(p, baseline_crews=b.crew_map, locks=locks), locks=locks)
    for t in ex.tasks:
        for tx in [t.reason] + t.constraints + [a.note for a in t.alternatives]:
            assert forbidden_claims(tx) == [], tx


def test_exports_include_new_fields_and_tradeoff():
    p, b = showcase()
    r = optimise(p, baseline_crews=b.crew_map)
    ex = explain(p, b, r, counterfactuals=False)
    curve = tradeoff_curve(p, baseline_crews=b.crew_map)
    d = result_dict(p, b, r, ex, curve, {"locks": {}, "wbgt_overrides_c": {}})
    assert d["tradeoff_score_vs_moves"][0]["max_moves"] == 0 and d["tradeoff_summary"]
    assert {"baseline_wbgt_c", "assigned_wbgt_c", "priority_rank", "eligible_crews_at_assigned", "window",
            "delta_contribution_tenths"} <= set(d["explanations"][0])
    csv_text = explanations_csv(ex)
    assert "delta_contribution_units" in csv_text and "eligible_crews_at_assigned_slot" in csv_text


def test_heat_vs_workload_chart_uses_chronological_slot_order():
    from src.visualisations import workload_vs_wbgt_figure
    p, b = showcase()
    r = optimise(p, baseline_crews=b.crew_map)
    base_pl = [(a.task_id, a.slot_index, a.crew_id) for a in b.assignments]
    opt_pl = [(a.task_id, a.slot_index, a.crew_id) for a in r.assignments]
    fig = workload_vs_wbgt_figure(p, base_pl, opt_pl)
    expected = [f"{s.slot_id}<br>{s.start}" for s in p.slots]
    for ax in ("xaxis", "xaxis2", "xaxis3", "xaxis4"):
        if ax in fig.layout and fig.layout[ax].categoryarray is not None:
            assert list(fig.layout[ax].categoryarray) == expected
    line_traces = [t for t in fig.data if t.type == "scatter" and t.mode == "lines+markers"]
    assert len(line_traces) == 2 and all(list(t.y) == [s.wbgt_c for s in p.slots] for t in line_traces)
