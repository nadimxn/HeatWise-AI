import csv
import io
import json
from pathlib import Path

from src.data_loader import load_tables
from src.explanations import (
    ASSUMPTIONS, MISSING_VALIDATIONS, WEIGHTING_NOTE, explain, forbidden_claims,
)
from src.export import explanations_csv, result_dict, result_json, schedule_csv
from src.optimizer import optimise
from src.planning_score import compare_scores
from src.schemas import DISCLAIMER, HUMAN_REVIEW_STATE, SYNTHETIC_LABEL
from src.validator import validate_tables
from tests.helpers import baseline_of

ROOT = Path(__file__).resolve().parents[1]


def _showcase():
    p = validate_tables(load_tables(ROOT / "data")[0]).problem
    b = baseline_of(p)
    r = optimise(p, baseline_crews=b.crew_map)
    return p, b, r, explain(p, b, r)


def test_explanation_covers_every_task_and_marks_fixed_tasks():
    p, b, r, ex = _showcase()
    assert [t.task_id for t in ex.tasks] == [t.task_id for t in p.tasks]
    for t in ex.tasks:
        assert t.reason
        if not t.movable:
            assert "Fixed task" in t.reason and not t.moved


def test_moved_tasks_reasons_reference_real_slots_and_values():
    p, b, r, ex = _showcase()
    moved = [t for t in ex.tasks if t.moved]
    assert moved
    for t in moved:
        assert t.baseline_slot in t.reason and t.assigned_slot in t.reason


def test_counterfactual_alternatives_never_beat_a_proven_optimum():
    p, b, r, ex = _showcase()
    assert r.primary_proven
    seen = 0
    for t in ex.tasks:
        for a in t.alternatives:
            seen += 1
            if a.delta_total_tenths is not None:
                assert a.delta_total_tenths >= 0
    assert seen > 0


def test_restrictions_list_applied_rules():
    p, b, r, ex = _showcase()
    t04 = next(t for t in ex.tasks if t.task_id == "T04")
    assert any("loading gate" in why for rs in t04.restrictions for why in rs["reasons"])
    assert ("T04", "S1") in [(a, s) for a, s, _ in ex.denied_rules]


def test_generated_text_makes_no_safety_or_compliance_claims():
    p, b, r, ex = _showcase()
    texts = [r.headline, compare_scores(b.cost_tenths, r.cost_tenths, b.valid, r.primary_proven).message]
    for t in ex.tasks:
        texts.append(t.reason)
        texts += [a.note for a in t.alternatives]
        texts += [why for rs in t.restrictions for why in rs["reasons"]]
    for tx in texts:
        assert forbidden_claims(tx) == [], tx


def test_forbidden_claim_detector_works():
    assert forbidden_claims("This is a safe, approved and compliant schedule") == ["approved", "compliant", "safe"]
    assert forbidden_claims("lower proxy value") == []


def test_static_notes_state_limits():
    assert "no clinical interpretation" in WEIGHTING_NOTE
    assert any("hypothetical" in a for a in ASSUMPTIONS)
    assert any("EHS" in m for m in MISSING_VALIDATIONS)


def test_no_explanation_without_a_schedule():
    from tests.helpers import make_problem
    p = make_problem([26.0], [("T1", "Light", "zzz", 1, 1, 1, True)], [{"id": "C", "skills": ["a"], "slots": [1], "max": 1}])
    r = optimise(p)
    assert explain(p, baseline_of(make_problem([26.0], [("T1", "Light", "a", 1, 1, 1, True)],
                                               [{"id": "C", "skills": ["a"], "slots": [1], "max": 1}])), r) is None


def test_json_export_roundtrip_with_labels_and_review_state():
    p, b, r, ex = _showcase()
    data = json.loads(result_json(p, b, r, ex))
    assert data["label"] == SYNTHETIC_LABEL and data["disclaimer"] == DISCLAIMER
    assert data["review_state"] == HUMAN_REVIEW_STATE
    assert data["solver"]["status"] == "OPTIMAL" and len(data["schedule"]) == len(p.tasks)
    assert all(c["passed"] for c in data["hard_constraint_checks"])
    assert data["scores_units"]["optimised"] == r.cost_tenths / 10


def test_csv_exports_carry_headers_and_parse_back():
    p, b, r, ex = _showcase()
    for text in (schedule_csv(p, b, r), explanations_csv(ex)):
        lines = text.splitlines()
        assert lines[0] == f"# {SYNTHETIC_LABEL}" and f"# {DISCLAIMER}" in lines
        body = "\n".join(ln for ln in lines if not ln.startswith("#"))
        rows = list(csv.DictReader(io.StringIO(body)))
        assert len(rows) == len(p.tasks)


def test_export_of_failed_run_has_no_schedule_rows():
    from tests.helpers import make_problem
    pbad = make_problem([26.0], [("T1", "Light", "zzz", 1, 1, 1, True)], [{"id": "C", "skills": ["a"], "slots": [1], "max": 1}])
    pgood = make_problem([26.0], [("T1", "Light", "a", 1, 1, 1, True)], [{"id": "C", "skills": ["a"], "slots": [1], "max": 1}])
    r = optimise(pbad)
    d = result_dict(pbad, baseline_of(pgood), r, None)
    assert d["schedule"] == [] and d["solver"]["status"] == "INFEASIBLE" and d["messages"]


def test_app_has_no_approve_or_certify_controls():
    src = (ROOT / "app.py").read_text(encoding="utf-8").lower()
    for bad in ("approve safety", "st.button(\"approve", "certify", "mark as safe"):
        assert bad not in src
    assert DISCLAIMER.lower() in src or "DISCLAIMER" in (ROOT / "app.py").read_text(encoding="utf-8")
