"""Infeasibility must be surfaced explicitly; constraints are never relaxed silently."""
from pathlib import Path

from src.baseline import build_baseline
from src.data_loader import load_tables
from src.optimizer import optimise
from src.planning_score import compare_scores
from src.scenarios import apply_scenario
from src.validator import validate_tables
from tests.helpers import make_problem

ROOT = Path(__file__).resolve().parents[1]


def test_task_with_no_skilled_crew_is_infeasible():
    p = make_problem([26.0, 28.0], [("T1", "Light", "welding", 1, 2, 1, True)],
                     [{"id": "C", "skills": ["other"], "slots": [1, 2], "max": 2}])
    r = optimise(p)
    assert r.status == "INFEASIBLE" and not r.has_schedule and r.assignments is None
    assert any("T1" in m and "welding" in m for m in r.messages)


def test_all_slots_denied_is_infeasible_and_names_rules():
    p = make_problem([26.0, 28.0], [("T1", "Light", "a", 1, 2, 1, True)],
                     [{"id": "C", "skills": ["a"], "slots": [1, 2], "max": 2}],
                     denied={("T1", "S1"): "r1", ("T1", "S2"): "r2"})
    r = optimise(p)
    assert r.status == "INFEASIBLE" and any("allow-rule" in m for m in r.messages)


def test_fixed_task_at_denied_slot_is_infeasible_not_moved():
    p = make_problem([26.0, 28.0], [("T1", "Light", "a", 1, 2, 1, False)],
                     [{"id": "C", "skills": ["a"], "slots": [1, 2], "max": 2}], denied={("T1", "S1"): "closed"})
    r = optimise(p)
    assert r.status == "INFEASIBLE" and r.assignments is None


def test_joint_capacity_infeasibility_is_diagnosed_without_a_schedule():
    # Each task individually has options, but crew capacity (max 1) cannot cover 2 tasks.
    p = make_problem([26.0, 28.0], [("T1", "Light", "a", 1, 2, 1, True), ("T2", "Light", "a", 1, 2, 2, True)],
                     [{"id": "C", "skills": ["a"], "slots": [1, 2], "max": 1}])
    r = optimise(p)
    assert r.status == "INFEASIBLE" and not r.has_schedule
    text = " ".join(r.messages)
    assert "max_tasks" in text and "never relaxes" in text


def test_slot_conflict_infeasibility():
    # Two fixed tasks need the same single crew in the same slot.
    p = make_problem([26.0, 28.0], [("T1", "Light", "a", 1, 1, 1, False), ("T2", "Heavy", "a", 1, 1, 1, False)],
                     [{"id": "C", "skills": ["a"], "slots": [1, 2], "max": 2}])
    r = optimise(p)
    assert r.status == "INFEASIBLE" and not r.has_schedule


def test_zero_capacity_crew_unavailable_crew():
    p = make_problem([26.0], [("T1", "Light", "a", 1, 1, 1, True)],
                     [{"id": "C", "skills": ["a"], "slots": [], "max": 3}])
    r = optimise(p)
    assert r.status == "INFEASIBLE"


def test_infeasible_result_carries_no_score_or_improvement():
    p = make_problem([26.0], [("T1", "Light", "zzz", 1, 1, 1, True)], [{"id": "C", "skills": ["a"], "slots": [1], "max": 1}])
    r = optimise(p)
    assert r.cost_tenths is None
    cmp = compare_scores(None, r.cost_tenths, False, False)
    assert cmp.kind == "none" and cmp.pct_change is None


def test_showcase_infeasible_demo_scenario():
    tables, _ = load_tables(ROOT / "data")
    t2, desc = apply_scenario(tables, "Infeasible demo: required skill missing", skill="lifting")
    p = validate_tables(t2).problem
    r = optimise(p)
    assert r.status == "INFEASIBLE" and not r.has_schedule
    assert "lifting" in " ".join(r.messages)


def test_showcase_crew_unavailable_scenario_replans_validly():
    tables, _ = load_tables(ROOT / "data")
    t2, _ = apply_scenario(tables, "Crew unavailable", crew_id="CREW-B")
    rep = validate_tables(t2)
    assert rep.ok
    r = optimise(rep.problem)
    # Whatever the outcome, it must be a recomputed, validated result or an explicit infeasibility.
    assert (r.status == "OPTIMAL" and r.report.valid and all(a.crew_id != "CREW-B" for a in r.assignments)) \
        or (r.status == "INFEASIBLE" and not r.has_schedule)


def test_invalid_baseline_is_reported_but_optimisation_still_runs():
    # Baseline places T1 outside its window and T2 in a denied slot -> baseline invalid.
    p = make_problem([26.0, 28.0, 30.0], [("T1", "Heavy", "a", 1, 2, 3, True), ("T2", "Light", "a", 1, 3, 3, True)],
                     [{"id": "C", "skills": ["a"], "slots": [1, 2, 3], "max": 3}], denied={("T2", "S3"): "closed"})
    b = build_baseline(p)
    assert not b.valid and b.cost_tenths is None and b.violations
    r = optimise(p)
    assert r.status == "OPTIMAL"
    cmp = compare_scores(b.cost_tenths, r.cost_tenths, b.valid, r.primary_proven)
    assert cmp.kind == "baseline_invalid" and cmp.pct_change is None and cmp.baseline_units is None


def test_baseline_with_crew_conflict_is_invalid():
    # Two tasks share slot S1 but only one crew and one slot of capacity exists.
    p = make_problem([26.0, 28.0], [("T1", "Light", "a", 1, 2, 1, True), ("T2", "Light", "a", 1, 2, 1, True)],
                     [{"id": "C", "skills": ["a"], "slots": [1, 2], "max": 2}])
    b = build_baseline(p)
    assert not b.valid and any(v.code == "C2" for v in b.violations)
    r = optimise(p)
    assert r.status == "OPTIMAL" and r.report.valid
