from src.optimizer import optimise
from src.planning_score import (
    baseline_cost_tenths, compare_scores, relative_tenths, schedule_cost_tenths, to_units, wbgt_to_tenths,
    workload_weight,
)
from src.schemas import Assignment
from tests.helpers import baseline_of, fixture_problem, make_problem


def test_weights_are_one_two_four():
    assert [workload_weight(w) for w in ("Light", "Moderate", "Heavy")] == [1, 2, 4]


def test_tenths_rounding_half_up_and_relative_centering():
    assert wbgt_to_tenths(26.0) == 260 and wbgt_to_tenths(26.25) == 263 and wbgt_to_tenths(26.24) == 262
    p = fixture_problem()
    assert relative_tenths(p.slots) == [0, 20, 40, 10]


def test_fixture_scores_computed_by_hand():
    p = fixture_problem()
    # baseline in slot order: Moderate(2)*0 + Light(1)*20 + Heavy(4)*40 + Moderate(2)*10 = 200 tenths = 20.0
    assert baseline_cost_tenths(p) == 200 and to_units(200) == 20.0
    best = [Assignment("F1", 3, "CREW-X"), Assignment("F2", 2, "CREW-X"),
            Assignment("F3", 0, "CREW-X"), Assignment("F4", 1, "CREW-X")]
    # Heavy@S1 (0) + Moderate@S4 (2*10) + Moderate@S2 (2*20) + Light@S3 (1*40) = 100
    assert schedule_cost_tenths(p, best) == 100


def test_cost_recomputed_independently_from_solver():
    p = fixture_problem()
    r = optimise(p)
    manual = 0
    rel = [0, 20, 40, 10]
    wt = {"Light": 1, "Moderate": 2, "Heavy": 4}
    for a in r.assignments:
        manual += wt[p.task(a.task_id).workload] * rel[a.slot_index]
    assert manual == r.cost_tenths == schedule_cost_tenths(p, r.assignments)
    assert baseline_of(p).cost_tenths == baseline_cost_tenths(p)


def test_uniform_shift_of_all_wbgt_does_not_change_scores():
    a = fixture_problem()
    b = make_problem([36.0, 38.0, 40.0, 37.0], [(t.task_id, t.workload, "general", 1, 4, t.baseline + 1, True)
                                                for t in a.tasks],
                     [{"id": "CREW-X", "skills": ["general"], "slots": [1, 2, 3, 4], "max": 4}])
    assert relative_tenths(a.slots) == relative_tenths(b.slots)
    assert optimise(a).cost_tenths == optimise(b).cost_tenths


def test_zero_baseline_has_no_division_and_no_improvement_claim():
    p = make_problem([28.0] * 3, [("A", "Heavy", "g", 1, 3, 1, True)],
                     [{"id": "C", "skills": ["g"], "slots": [1, 2, 3], "max": 1}])
    b, r = baseline_of(p), optimise(p)
    assert b.cost_tenths == 0 and r.cost_tenths == 0
    cmp = compare_scores(b.cost_tenths, r.cost_tenths, True, True)
    assert cmp.kind == "baseline_zero" and cmp.pct_change is None
    assert "no improvement" in cmp.message.lower()


def test_equal_scores_do_not_claim_improvement():
    cmp = compare_scores(100, 100, True, True)
    assert cmp.kind == "equal" and cmp.pct_change == 0.0 and "no improvement" in cmp.message.lower()


def test_lower_score_wording_is_not_a_safety_claim():
    cmp = compare_scores(200, 100, True, True)
    assert cmp.kind == "lower" and round(cmp.pct_change, 1) == -50.0
    low = cmp.message.lower()
    for bad in ("safe", "approved", "compliant", "certified", "guarantee"):
        assert bad not in low
    assert "proxy" in low


def test_unproven_optimum_is_labelled_best_found():
    cmp = compare_scores(200, 100, True, False)
    assert "optimality not proven" in cmp.message


def test_invalid_baseline_blocks_improvement_figures():
    cmp = compare_scores(None, 100, False, True)
    assert cmp.kind == "baseline_invalid" and cmp.pct_change is None and cmp.baseline_units is None


def test_higher_score_is_flagged_not_hidden():
    assert compare_scores(100, 150, True, True).kind == "higher"
