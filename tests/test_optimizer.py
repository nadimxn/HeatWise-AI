import itertools
import random
from pathlib import Path

import pytest
from ortools.sat.python import cp_model

from src import optimizer
from src.baseline import build_baseline
from src.data_loader import load_tables
from src.optimizer import SolverSettings, optimise, task_options
from src.planning_score import schedule_cost_tenths
from src.validator import validate_schedule, validate_tables
from tests.helpers import baseline_of, fixture_problem, make_problem

ROOT = Path(__file__).resolve().parents[1]


def brute_force(problem, baseline_slots=True):
    """Exhaustive search using ONLY the independent validator + independent cost.
    Returns (min_cost, min_moves_at_min_cost) or None when no valid schedule exists."""
    opts = [task_options(problem, t) for t in problem.tasks]
    best = None
    from src.schemas import Assignment
    for combo in itertools.product(*opts):
        asg = [Assignment(t.task_id, s, c) for t, (s, c) in zip(problem.tasks, combo)]
        if not validate_schedule(problem, asg).valid:
            continue
        cost = schedule_cost_tenths(problem, asg)
        moves = sum(1 for a, t in zip(asg, problem.tasks) if a.slot_index != t.baseline)
        if best is None or (cost, moves) < best:
            best = (cost, moves)
    return best


def test_spec_fixture_baseline_20_and_optimum_10():
    p = fixture_problem()
    b = baseline_of(p)
    assert b.cost_tenths == 200          # 20.0 display units
    res = optimise(p, baseline_crews=b.crew_map)
    assert res.status == "OPTIMAL" and res.primary_proven and res.secondary_proven
    assert res.cost_tenths == 100        # 10.0 display units
    assert schedule_cost_tenths(p, res.assignments) == 100
    assert validate_schedule(p, res.assignments).valid


def test_fixture_from_bundled_csv_matches():
    p = validate_tables(load_tables(ROOT / "data" / "fixture_four_slot")[0]).problem
    b = build_baseline(p)
    res = optimise(p, baseline_crews=b.crew_map)
    assert (b.cost_tenths, res.cost_tenths) == (200, 100)


def test_fixture_matches_brute_force_cost_and_moves():
    p = fixture_problem()
    res = optimise(p)
    assert (res.cost_tenths, res.moves) == brute_force(p)


@pytest.mark.parametrize("seed", range(40))
def test_random_small_instances_match_exhaustive_search(seed):
    rnd = random.Random(seed)
    n_slots, n_tasks = rnd.randint(3, 5), rnd.randint(3, 5)
    wbgt = [round(rnd.uniform(24, 33), 1) for _ in range(n_slots)]
    tasks = []
    for i in range(n_tasks):
        e = rnd.randint(1, n_slots)
        d = rnd.randint(e, n_slots)
        tasks.append((f"T{i}", rnd.choice(["Light", "Moderate", "Heavy"]), rnd.choice(["a", "b"]), e, d,
                      rnd.randint(e, d), rnd.random() > 0.2))
    crews = [{"id": "C1", "skills": ["a", "b"], "slots": sorted(rnd.sample(range(1, n_slots + 1), n_slots - 1)),
              "max": rnd.randint(1, 3)},
             {"id": "C2", "skills": [rnd.choice(["a", "b"])], "slots": list(range(1, n_slots + 1)),
              "max": rnd.randint(1, 3)}]
    denied = {(f"T{i}", f"S{s}"): "x" for i in range(n_tasks) for s in range(1, n_slots + 1)
              if rnd.random() < 0.15}
    p = make_problem(wbgt, tasks, crews, denied=denied)
    expected = brute_force(p)
    res = optimise(p)
    if expected is None:
        assert res.status == "INFEASIBLE" and not res.has_schedule
    else:
        assert res.status == "OPTIMAL" and res.secondary_proven
        assert (res.cost_tenths, res.moves) == expected     # lexicographic: cost first, then moves


def test_lexicographic_second_pass_reduces_moves_at_equal_cost():
    # Flat WBGT: every schedule costs 0, so the optimum must be the baseline (0 moves).
    p = make_problem([28.0] * 4, [("A", "Heavy", "g", 1, 4, 2, True), ("B", "Light", "g", 1, 4, 3, True)],
                    [{"id": "C", "skills": ["g"], "slots": [1, 2, 3, 4], "max": 2}])
    res = optimise(p)
    assert res.cost_tenths == 0 and res.moves == 0


def test_fixed_tasks_never_move_in_showcase():
    p = validate_tables(load_tables(ROOT / "data")[0]).problem
    res = optimise(p, baseline_crews=baseline_of(p).crew_map)
    assert res.status == "OPTIMAL"
    for a in res.assignments:
        t = p.task(a.task_id)
        if not t.movable:
            assert a.slot_index == t.baseline


def test_skill_availability_rules_and_max_tasks_respected_in_showcase():
    p = validate_tables(load_tables(ROOT / "data")[0]).problem
    res = optimise(p)
    assert res.report.valid and all(c.passed for c in res.report.checks)
    per = {}
    for a in res.assignments:
        per[a.crew_id] = per.get(a.crew_id, 0) + 1
    for c in p.crews:
        assert per.get(c.crew_id, 0) <= c.max_tasks


def test_max_tasks_binds_and_forces_use_of_other_crew():
    p = make_problem([26.0, 27.0, 28.0], [(f"T{i}", "Light", "a", 1, 3, i, True) for i in (1, 2, 3)],
                     [{"id": "C1", "skills": ["a"], "slots": [1, 2, 3], "max": 1},
                      {"id": "C2", "skills": ["a"], "slots": [1, 2, 3], "max": 2}])
    res = optimise(p)
    counts = {c: sum(1 for a in res.assignments if a.crew_id == c) for c in ("C1", "C2")}
    assert counts["C1"] <= 1 and counts["C2"] <= 2 and sum(counts.values()) == 3


def test_nonuniform_wbgt_change_recomputes_objective_and_schedule():
    base = [26.0, 28.0, 30.0, 27.0]
    tasks = [("F1", "Moderate", "g", 1, 4, 1, True), ("F2", "Light", "g", 1, 4, 2, True),
             ("F3", "Heavy", "g", 1, 4, 3, True), ("F4", "Moderate", "g", 1, 4, 4, True)]
    crews = [{"id": "C", "skills": ["g"], "slots": [1, 2, 3, 4], "max": 4}]
    r1 = optimise(make_problem(base, tasks, crews))
    changed = [26.0, 28.0, 24.0, 33.0]       # non-uniform change: S3 becomes the coolest, S4 the hottest
    p2 = make_problem(changed, tasks, crews)
    r2 = optimise(p2)
    assert r1.cost_tenths == 100 and r2.cost_tenths == schedule_cost_tenths(p2, r2.assignments)
    assert r2.cost_tenths != r1.cost_tenths
    heavy_slot = next(a.slot_index for a in r2.assignments if a.task_id == "F3")
    assert heavy_slot == 2                    # heavy task goes to the new coolest slot
    assert r2.cost_tenths == brute_force(p2)[0]


def test_deterministic_repeat_runs():
    p = validate_tables(load_tables(ROOT / "data")[0]).problem
    runs = [optimise(p) for _ in range(3)]
    assert len({(r.cost_tenths, r.moves, tuple((a.task_id, a.slot_index, a.crew_id) for a in r.assignments))
                for r in runs}) == 1


def test_feasible_but_unproven_is_labelled_and_second_pass_skipped(monkeypatch):
    """Simulates a time-limit stop: the real solver result is reported as FEASIBLE."""
    real = optimizer._new_solver

    class FeasibleOnly:
        def __init__(self, s):
            self._s = s

        def Solve(self, model):
            st = self._s.Solve(model)
            return cp_model.FEASIBLE if st == cp_model.OPTIMAL else st

        def __getattr__(self, name):
            return getattr(self._s, name)

    monkeypatch.setattr(optimizer, "_new_solver", lambda settings, limit=None: FeasibleOnly(real(settings, limit)))
    res = optimise(fixture_problem())
    assert res.status == "FEASIBLE" and not res.primary_proven
    assert res.pass2_status is None and res.secondary_proven is None
    assert "optimality not proven" in res.headline
    assert res.report.valid                       # still independently validated


def test_solution_rejected_when_validator_disagrees(monkeypatch):
    real_extract = optimizer._extract

    def bad_extract(problem, built, solver):
        out = real_extract(problem, built, solver)
        out.pop()                                  # drop an assignment -> C1 violation
        return out

    monkeypatch.setattr(optimizer, "_extract", bad_extract)
    res = optimise(fixture_problem())
    assert res.status == "SOLUTION_REJECTED" and not res.has_schedule


def test_time_limit_is_bounded():
    p = validate_tables(load_tables(ROOT / "data")[0]).problem
    res = optimise(p, settings=SolverSettings(time_limit_s=5))
    assert res.solve_seconds < 12
