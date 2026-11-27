"""Independent schedule validator: each hard constraint is detected on its own."""
from src.schemas import Assignment
from src.validator import validate_schedule
from tests.helpers import make_problem


def _problem():
    # S1..S4. T1 movable Light(skill a), T2 FIXED Heavy at S2 (skill a), T3 Moderate (skill b).
    return make_problem(
        [26.0, 28.0, 30.0, 27.0],
        [("T1", "Light", "a", 1, 3, 1, True), ("T2", "Heavy", "a", 2, 2, 2, False),
         ("T3", "Moderate", "b", 1, 4, 3, True)],
        [{"id": "CREW-A", "skills": ["a"], "slots": [1, 2, 3, 4], "max": 2},
         {"id": "CREW-B", "skills": ["b", "a"], "slots": [2, 3, 4], "max": 3}],
        denied={("T3", "S2"): "restricted"})


GOOD = [Assignment("T1", 0, "CREW-A"), Assignment("T2", 1, "CREW-A"), Assignment("T3", 2, "CREW-B")]


def codes(problem, assigns):
    return {v.code for v in validate_schedule(problem, assigns).violations}


def test_valid_schedule_passes_all_eight_checks():
    rep = validate_schedule(_problem(), GOOD)
    assert rep.valid and len(rep.checks) == 8 and all(c.passed for c in rep.checks)


def test_c1_missing_and_duplicate_task():
    p = _problem()
    assert "C1" in codes(p, GOOD[:2])
    assert "C1" in codes(p, GOOD + [Assignment("T1", 2, "CREW-B")])


def test_c2_crew_double_booked():
    p = _problem()
    bad = [Assignment("T1", 1, "CREW-A"), Assignment("T2", 1, "CREW-A"), GOOD[2]]
    assert "C2" in codes(p, bad)


def test_c3_skill_mismatch_and_unavailable_crew():
    p = _problem()
    assert "C3" in codes(p, [GOOD[0], GOOD[1], Assignment("T3", 2, "CREW-A")])        # CREW-A lacks skill b
    assert "C3" in codes(p, [Assignment("T1", 0, "CREW-B"), GOOD[1], GOOD[2]])        # CREW-B unavailable at S1


def test_c4_window():
    p = _problem()
    assert "C4" in codes(p, [Assignment("T1", 3, "CREW-A"), GOOD[1], GOOD[2]])        # T1 deadline is S3


def test_c5_fixed_task_cannot_move():
    p = _problem()
    assert "C5" in codes(p, [GOOD[0], Assignment("T2", 2, "CREW-A"), GOOD[2]])


def test_c6_denied_and_missing_rules():
    p = _problem()
    assert "C6" in codes(p, [GOOD[0], GOOD[1], Assignment("T3", 1, "CREW-B")])        # explicit deny
    p2 = make_problem([26.0, 28.0], [("T1", "Light", "a", 1, 2, 1, True)],
                      [{"id": "C", "skills": ["a"], "slots": [1, 2], "max": 1}])
    from dataclasses import replace
    rules = dict(p2.rules)
    del rules[("T1", 1)]
    assert "C6" in codes(replace(p2, rules=rules), [Assignment("T1", 1, "C")])


def test_c7_max_tasks():
    p = make_problem(
        [26.0, 27.0, 28.0], [(f"T{i}", "Light", "a", 1, 3, i, True) for i in (1, 2, 3)],
        [{"id": "C1", "skills": ["a"], "slots": [1, 2, 3], "max": 2}])
    assert "C7" in codes(p, [Assignment(f"T{i}", i - 1, "C1") for i in (1, 2, 3)])


def test_c8_phantom_or_out_of_horizon():
    p = _problem()
    assert "C8" in codes(p, GOOD + [Assignment("GHOST", 0, "CREW-A")])
    assert "C8" in codes(p, [GOOD[0], GOOD[1], Assignment("T3", 9, "CREW-B")])
    assert "C8" in codes(p, [GOOD[0], GOOD[1], Assignment("T3", 2, "CREW-Z")])


def test_zero_max_tasks_crew_cannot_be_used():
    p = make_problem([26.0], [("T1", "Light", "a", 1, 1, 1, True)],
                     [{"id": "C", "skills": ["a"], "slots": [1], "max": 0}])
    assert "C7" in codes(p, [Assignment("T1", 0, "C")])
