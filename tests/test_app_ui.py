"""Headless UI tests with Streamlit's AppTest (runs the real app script, no mocks)."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def fresh() -> AppTest:
    return AppTest.from_file(APP, default_timeout=120).run()


def metrics(at):
    return {m.label: m.value for m in at.metric}


def test_app_starts_with_banner_label_and_no_exception():
    at = fresh()
    assert not at.exception
    html = " ".join(m.value for m in at.markdown)
    assert "SYNTHETIC DATA" in html and "Simulation only; site-specific WBGT measurements" in html


def test_optimise_button_runs_real_solver_and_shows_scores():
    at = fresh()
    at.button(key="optimise_btn").click().run()
    assert not at.exception
    m = metrics(at)
    assert m["Original score"] == "94.9" and m["Optimised score"] == "38.7" and m["Solver"] == "OPTIMAL"


def test_edit_marks_result_stale():
    at = fresh()
    at.button(key="optimise_btn").click().run()
    at.slider[0].set_value(5).run()                       # solver setting change invalidates the result
    assert any("stale" in w.value for w in at.warning)
    assert "Optimised score" not in metrics(at)


def test_judge_wbgt_challenge_recomputes():
    at = fresh()
    at.button(key="optimise_btn").click().run()
    at.selectbox(key="ch_slot").set_value("S4").run()
    at.number_input(key="ch_value").set_value(35.0).run()
    at.button(key="ch_apply_wbgt").click().run()
    assert not at.exception
    m = metrics(at)
    assert m["Original score"] == "134.9" and m["Optimised score"] == "48.7"
    assert m["Score without challenge"] == "38.7" and m["Score with challenge"] == "48.7"


def test_judge_lock_feasible_and_infeasible():
    at = fresh()
    at.selectbox(key="ch_task").set_value("T04").run()
    at.selectbox(key="ch_lock_slot").set_value("S1").run()          # denied by a rule
    at.button(key="ch_apply_lock").click().run()
    assert not at.exception
    assert any("INFEASIBLE" in e.value for e in at.error)
    assert "Optimised score" not in metrics(at)                     # no schedule shown
    at.selectbox(key="ch_lock_slot").set_value("S5").run()
    at.button(key="ch_apply_lock").click().run()
    from src.data_loader import load_tables
    from src.optimizer import optimise
    from src.validator import validate_tables
    p = validate_tables(load_tables(Path(APP).parent / "data")[0]).problem
    expected = optimise(p, locks={"T04": 4}).cost_tenths / 10          # independent of the UI
    assert metrics(at)["Solver"] == "OPTIMAL" and metrics(at)["Score with challenge"] == f"{expected:.1f}"
    assert expected == 51.5
    at.button(key="ch_clear").click().run()
    assert metrics(at)["Optimised score"] == "38.7"


@pytest.mark.parametrize("scenario,expect", [("Midday higher WBGT", "OPTIMAL"),
                                             ("Infeasible demo: required skill missing", None)])
def test_scenarios_run(scenario, expect):
    at = fresh()
    at.radio(key="sc_name").set_value(scenario).run()
    at.button(key="optimise_btn").click().run()
    assert not at.exception
    if expect:
        assert metrics(at)["Solver"] == expect
    else:
        assert any("INFEASIBLE" in e.value for e in at.error) and "Optimised score" not in metrics(at)
