"""Light industrial redesign: simple workflow, guided task/crew/WBGT editing, optional (disconnected) IoT panel, schedule views.

Everything runs through the real app script (Streamlit AppTest). The optimiser, scoring and validators are unchanged: these tests
check that user edits reach them correctly and that the presentation never invents a device, a connection or a safety claim."""
import json
import re
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src import sensor_adapter as sa
from src.wbgt_input import merge_wbgt_edits, to_edit_view

ROOT = Path(__file__).resolve().parents[1]
APP = str(ROOT / "app.py")
RESULTS = {r["case"]: r for r in json.loads((ROOT / "deliverables" / "evaluation_results.json").read_text(encoding="utf-8"))["results"]}
NO_DEVICE = "No IoT device connected. Manual WBGT input is active."


def fresh() -> AppTest:
    return AppTest.from_file(APP, default_timeout=120).run()


def metrics(at):
    return {m.label: m.value for m in at.metric}


def html_of(at) -> str:
    return " ".join(m.value for m in at.markdown)


def btn(at, label):
    return next(b for b in at.button if b.label == label)


def optimise(at):
    at.button(key="optimise_btn").click().run()
    assert not at.exception, [e.value for e in at.exception]
    return at.session_state["run"]["result"]


# ------------------------------------------------------------------------ workflow + one-click pipeline
def test_five_tabs_and_the_five_step_workflow():
    at = fresh()
    assert not at.exception
    assert [t.label for t in at.tabs[:5]] == ["Operations Overview", "Task Planner", "WBGT Input", "AI Scheduling Lab",
                                              "Explainability & EHS Review"]
    steps = re.findall(r"<b>([^<]+)</b><small class='st'>", html_of(at))
    assert steps == ["Enter tasks", "Set crew availability", "Enter WBGT", "Optimise schedule", "Review results"]
    assert "Intelligent Work Scheduling for Heat-Exposed Industrial Operations" in html_of(at)


def test_one_click_generates_the_unchanged_synthetic_result_and_verifies_it():
    at = fresh()
    assert at.button(key="optimise_btn").label == "Generate Optimised Schedule"
    res = optimise(at)
    sc = RESULTS["Showcase: original conditions"]
    m = metrics(at)
    assert m["Original score"] == f"{sc['baseline_score_units']:.1f}" == "94.9"
    assert m["Optimised score"] == f"{sc['optimised_score_units']:.1f}" == "38.7"
    assert m["Solver"] == sc["solver_status"] == "OPTIMAL" and m["Tasks moved"] == "8 of 8"
    assert res.report.valid and all(c.passed for c in res.report.checks)          # independent verification ran and passed


def test_proposed_schedule_table_has_the_requested_columns_and_one_row_per_task():
    at = fresh()
    optimise(at)
    tables = [d.value for d in at.dataframe if list(d.value.columns)[:3] == ["Task", "Task name", "Assigned crew"]]
    assert tables, "proposed schedule table not shown"
    df = tables[0]
    assert list(df.columns) == ["Task", "Task name", "Assigned crew", "Scheduled time", "Workload", "Moved", "Status"]
    assert len(df) == 10 and set(df["Status"]) <= {"Moved", "Unchanged", "Fixed task", "Locked by judge challenge"}
    assert (df["Status"] == "Moved").sum() == 8 and (df["Status"] == "Fixed task").sum() == 2
    assert df["Scheduled time"].str.match(r"^\d\d:\d\d–\d\d:\d\d \(S\d+\)$").all()


def test_three_schedule_views_show_current_proposed_or_both_and_the_score_is_labelled_experimental():
    at = fresh()
    optimise(at)
    assert at.radio(key="sched_view").value == "Proposed Schedule"
    n_prop = len(at.get("plotly_chart"))
    at.radio(key="sched_view").set_value("Compare Both").run()
    assert len(at.get("plotly_chart")) == n_prop + 1
    at.radio(key="sched_view").set_value("Current Schedule").run()
    assert len(at.get("plotly_chart")) == n_prop
    text = html_of(at) + " ".join(c.value for c in at.caption)
    assert "Experimental planning score" in text and "not a verified safety improvement" in text


def test_exports_are_easy_to_find_after_a_run():
    at = fresh()
    optimise(at)
    labels = [b.proto.label for b in at.get("download_button")]
    assert labels == ["Schedule (CSV)", "Explanations (CSV)", "Full result (JSON)"]


# --------------------------------------------------------------------------- optional IoT panel
def test_default_source_is_manual_and_the_panel_says_no_device_is_connected():
    at = fresh()
    assert at.radio(key="data_source").value == sa.MANUAL
    h = html_of(at)
    assert NO_DEVICE in h
    for fact in ("Selected data source", "Active data source", "Device connection status", "Not connected", "Device identifier",
                 "(none configured)", "Last data update", "(no device data received)", "Data provenance", "no device-supplied data",
                 "Sensor reading units", "Wet Bulb Globe Temperature", "Connection instructions", "FUTURE WORK"):
        assert fact in h, fact
    assert at.button(key="iot_connect").disabled


def test_the_ui_never_shows_a_connected_state_or_fake_readings():
    at = fresh()
    at.radio(key="data_source").set_value(sa.IOT_NOT_CONNECTED).run()
    h = html_of(at)
    assert re.search(r"Device connection status</div><div class='v'>Not connected<", h)
    assert not re.search(r">Connected<", h) and "live reading" not in h.lower() and "streaming" not in h.lower()
    assert "Manual WBGT Input" in re.search(r"Active data source</div><div class='v'>([^<]+)<", h).group(1)


def test_selecting_the_iot_option_does_not_change_inputs_or_results():
    at = fresh()
    base_before = {k: v.copy() for k, v in at.session_state["base"].items()}
    at.radio(key="data_source").set_value(sa.IOT_NOT_CONNECTED).run()
    assert any(NO_DEVICE in i.value for i in at.info)                            # shown on the WBGT Input tab too
    for k, v in at.session_state["base"].items():
        assert v.equals(base_before[k]), k                                       # nothing was overwritten
    optimise(at)
    assert metrics(at)["Original score"] == "94.9" and metrics(at)["Optimised score"] == "38.7"


# -------------------------------------------------------------------------------- WBGT input
def test_merge_keeps_unchanged_values_and_labels_user_entered_values():
    base = pd.DataFrame({"slot_id": ["S1", "S2"], "start_time": ["09:00", "10:00"], "end_time": ["10:00", "11:00"],
                         "wbgt_c": ["25.80", "27.2"], "data_origin": ["synthetic", "synthetic"]})
    view = to_edit_view(base)
    assert list(view.columns) == ["Time slot", "Start", "End", "WBGT (\u00b0C)"]
    same = merge_wbgt_edits(base, view)
    assert same.equals(base)                                                      # no edit: text and provenance untouched ('25.80' kept)
    edited = view.copy()
    edited.loc[1, "WBGT (\u00b0C)"] = 31.5
    out = merge_wbgt_edits(base, edited)
    assert out.loc[0, "wbgt_c"] == "25.80" and out.loc[0, "data_origin"] == "synthetic"
    assert out.loc[1, "wbgt_c"] == "31.5" and out.loc[1, "data_origin"] == "user-entered"
    edited.loc[1, "WBGT (\u00b0C)"] = float("nan")                                  # cleared -> blank so the validator reports it
    assert merge_wbgt_edits(base, edited).loc[1, "wbgt_c"] == ""
    new_row = pd.concat([view, pd.DataFrame([{"Time slot": "S3", "Start": "11:00", "End": "12:00", "WBGT (\u00b0C)": 28.0}])], ignore_index=True)
    assert merge_wbgt_edits(base, new_row).loc[2].tolist() == ["S3", "11:00", "12:00", "28.0", "user-entered"]
    blank = pd.concat([view, pd.DataFrame([{"Time slot": None, "Start": None, "End": None, "WBGT (\u00b0C)": None}])], ignore_index=True)
    assert len(merge_wbgt_edits(base, blank)) == 2                                # fully blank rows are dropped


def test_a_non_numeric_original_value_is_kept_so_the_validator_can_report_it():
    base = pd.DataFrame({"slot_id": ["S1"], "start_time": ["09:00"], "end_time": ["10:00"], "wbgt_c": ["oops"],
                         "data_origin": ["synthetic"]})
    assert merge_wbgt_edits(base, to_edit_view(base)).loc[0, "wbgt_c"] == "oops"


def test_an_edited_wbgt_value_reaches_the_optimiser_and_matches_the_judge_challenge_result():
    at = fresh()
    base = at.session_state["base"]
    view = to_edit_view(base["heat_slots"])
    view.loc[view["Time slot"] == "S4", "WBGT (\u00b0C)"] = 35.0
    at.session_state["base"] = {**base, "heat_slots": merge_wbgt_edits(base["heat_slots"], view)}
    at.session_state["ver"] = at.session_state["ver"] + 1
    at.run()
    h = html_of(at)
    assert "Mixed sources: synthetic, user-entered" in h and "1 of 8 slots changed by you" in h
    assert "not verified site measurements" in " ".join(c.value for c in at.caption)
    optimise(at)
    ch = RESULTS["Judge challenge: S4 WBGT set to 35.0"]                           # same inputs, computed by the optimiser earlier
    assert metrics(at)["Original score"] == f"{ch['baseline_score_units']:.1f}" == "134.9"
    assert metrics(at)["Optimised score"] == f"{ch['optimised_score_units']:.1f}" == "48.7"


def test_manual_wbgt_validation_messages_are_clear_for_missing_and_invalid_values():
    at = fresh()
    base = at.session_state["base"]
    hs = base["heat_slots"].copy()
    hs.loc[0, "wbgt_c"] = ""
    hs.loc[1, "wbgt_c"] = "hot"
    at.session_state["base"] = {**base, "heat_slots": hs}
    at.session_state["ver"] = at.session_state["ver"] + 1
    at.run()
    err = " ".join(e.value for e in at.error)
    assert "WBGT value is missing" in err and "'hot' is not a number" in err
    assert "optimise_btn" not in [getattr(b, "key", None) for b in at.button]         # no schedule can be generated from invalid inputs
    assert "Cannot optimise" in err and "run" not in at.session_state


def test_out_of_range_wbgt_is_a_warning_not_a_silent_change():
    at = fresh()
    base = at.session_state["base"]
    hs = base["heat_slots"].copy()
    hs.loc[2, "wbgt_c"] = "75"
    at.session_state["base"] = {**base, "heat_slots": hs}
    at.session_state["ver"] = at.session_state["ver"] + 1
    at.run()
    assert any("typo-guard" in w.value for w in at.warning)
    assert at.session_state["working"]["heat_slots"].loc[2, "wbgt_c"] == "75"        # the user's value is kept exactly


def test_editing_inputs_marks_an_earlier_result_stale():
    at = fresh()
    optimise(at)
    base = at.session_state["base"]
    hs = base["heat_slots"].copy()
    hs.loc[3, "wbgt_c"] = "33.0"
    at.session_state["base"] = {**base, "heat_slots": hs}
    at.session_state["ver"] = at.session_state["ver"] + 1
    at.run()
    assert "Result is stale" in html_of(at)
    assert "Enter tasks" in html_of(at)


# ----------------------------------------------------------------------- guided task editing
def test_adding_a_task_with_the_guided_form_reaches_the_optimiser():
    at = fresh()
    at.text_input(key="nt_name").input("Crane cable check")
    at.selectbox(key="nt_skill").select("inspection")
    btn(at, "Add task").click()
    at.run()
    assert not at.exception
    tasks = at.session_state["base"]["tasks"]
    assert len(tasks) == 11 and tasks.iloc[-1].to_dict() == {
        "task_id": "T11", "task_name": "Crane cable check", "workload": "Light", "required_skill": "inspection",
        "duration_slots": "1", "earliest_slot": "S1", "deadline_slot": "S8", "baseline_slot": "S1", "movable": "true"}
    rules = at.session_state["base"]["assignment_rules"]
    assert (rules["task_id"] == "T11").sum() == 8                                  # explicit, visible allow-rules (missing = not allowed)
    assert any("Added task T11" in s.value for s in at.success)
    res = optimise(at)
    assert res.has_schedule and res.report.valid and "T11" in {a.task_id for a in res.assignments}
    assert len(res.assignments) == 11
    assert any(d.value["Task"].eq("T11").any() for d in at.dataframe if "Task name" in d.value.columns)


@pytest.mark.parametrize("name,earliest,deadline,original,fragment", [
    ("", "S1", "S8", "S1", "Enter a task name"),
    ("X", "S5", "S2", "S3", "earliest slot must not come after the deadline"),
    ("X", "S2", "S4", "S7", "original slot must lie between")])
def test_task_form_rejects_inconsistent_input_and_changes_nothing(name, earliest, deadline, original, fragment):
    at = fresh()
    before = at.session_state["base"]["tasks"].copy()
    at.text_input(key="nt_name").input(name)
    at.selectbox(key="nt_earliest").select(earliest)
    at.selectbox(key="nt_deadline").select(deadline)
    at.selectbox(key="nt_original").select(original)
    btn(at, "Add task").click()
    at.run()
    assert any(fragment in e.value for e in at.error)
    assert at.session_state["base"]["tasks"].equals(before)


def test_removing_a_task_removes_its_rules_and_the_optimiser_sees_nine_tasks():
    at = fresh()
    at.selectbox(key="rm_task").select("T09")
    btn(at, "Remove task and its rules").click()
    at.run()
    assert not at.exception
    assert len(at.session_state["base"]["tasks"]) == 9
    assert "T09" not in set(at.session_state["base"]["assignment_rules"]["task_id"])
    res = optimise(at)
    assert res.has_schedule and len(res.assignments) == 9 and res.report.valid


# ----------------------------------------------------------------------- guided crew editing
def test_crew_availability_edit_reaches_the_optimiser_infeasible_case_is_reported_not_hidden():
    at = fresh()
    at.selectbox(key="cr_pick").select("CREW-B").run()
    at.multiselect(key="cr_slots").set_value(["S2"])
    btn(at, "Save crew").click()
    at.run()
    row = at.session_state["base"]["crews"].set_index("crew_id").loc["CREW-B"]
    assert row["available_slots"] == "S2"
    res = optimise(at)
    assert res.status == "INFEASIBLE" and not res.has_schedule                      # two maintenance tasks, one maintenance crew, one slot
    assert "No schedule was produced and no constraint was relaxed" in html_of(at) + " ".join(m.value for m in at.markdown)


def test_crew_availability_edit_is_respected_when_a_plan_exists():
    at = fresh()
    at.selectbox(key="cr_pick").select("CREW-B").run()
    at.multiselect(key="cr_slots").set_value(["S3", "S5", "S6"])
    at.number_input(key="cr_max").set_value(3)
    btn(at, "Save crew").click()
    at.run()
    res = optimise(at)
    assert res.has_schedule and res.report.valid
    p = at.session_state["run"]["problem"]
    b_slots = {p.slots[a.slot_index].slot_id for a in res.assignments if a.crew_id == "CREW-B"}
    assert b_slots and b_slots <= {"S3", "S5", "S6"} and sum(a.crew_id == "CREW-B" for a in res.assignments) <= 3


def test_adding_and_removing_a_crew():
    at = fresh()
    at.selectbox(key="cr_pick").select("(new crew)").run()
    at.text_input(key="cr_new_id").input("CREW-D")
    at.multiselect(key="cr_skills").set_value(["maintenance", "lifting"])
    at.multiselect(key="cr_slots").set_value(["S1", "S2", "S3", "S4"])
    at.number_input(key="cr_max").set_value(4)
    btn(at, "Save crew").click()
    at.run()
    crews = at.session_state["base"]["crews"]
    assert crews.iloc[-1].to_dict() == {"crew_id": "CREW-D", "skills": "maintenance;lifting", "available_slots": "S1;S2;S3;S4", "max_tasks": "4"}
    res = optimise(at)
    assert res.has_schedule and res.report.valid
    at.selectbox(key="rm_crew").select("CREW-B")
    btn(at, "Remove crew").click()
    at.run()
    assert "CREW-B" not in set(at.session_state["base"]["crews"]["crew_id"])
    res = optimise(at)
    assert not res.has_schedule or "CREW-B" not in {a.crew_id for a in res.assignments}


def test_crew_form_requires_skills_and_slots_and_a_unique_id():
    at = fresh()
    before = at.session_state["base"]["crews"].copy()
    at.selectbox(key="cr_pick").select("(new crew)").run()
    at.text_input(key="cr_new_id").input("CREW-A")
    btn(at, "Save crew").click()
    at.run()
    err = " ".join(e.value for e in at.error)
    assert "already exists" in err and "at least one skill" in err and "at least one available time slot" in err
    assert at.session_state["base"]["crews"].equals(before)


# ---------------------------------------------------------------------- preserved features
def test_judge_challenge_still_lives_in_an_advanced_section_and_still_recomputes():
    at = fresh()
    assert any("Judge challenge" in e.label for e in at.expander)
    optimise(at)
    at.selectbox(key="ch_slot").select("S4")
    at.number_input(key="ch_value").set_value(35.0)
    at.button(key="ch_apply_wbgt").click().run()
    assert not at.exception and metrics(at)["Score with challenge"] == "48.7" and metrics(at)["Score without challenge"] == "38.7"


def test_explanations_still_come_from_the_computed_schedule_and_keep_the_review_banner():
    at = fresh()
    optimise(at)
    h = html_of(at)
    assert "HUMAN REVIEW REQUIRED" in h and "Original assignment" in h and "Proposed assignment" in h
    assert any("T04" in e.label for e in at.expander)


def test_light_theme_is_configured():
    cfg = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    assert 'base = "light"' in cfg and 'primaryColor = "#0E9488"' in cfg


def test_technical_material_is_collapsed_under_advanced_settings_by_default():
    at = fresh()
    optimise(at)
    adv = {e.label: e for e in at.expander if e.label.startswith("Advanced settings")}
    assert set(adv) >= {l for l in adv if "solver details, trade-off analysis and graphs" in l}
    labels = " | ".join(adv)
    for topic in ("allow / deny rules, CSV upload and reset", "Judge challenge and scenario testing",
                  "solver details, trade-off analysis and graphs", "score contribution chart"):
        assert topic in labels, topic
    assert all(not e.proto.expanded for e in adv.values()), "advanced settings must start collapsed"
    # the schedule itself stays on the main page: the proposed-schedule table is not inside an expander
    assert any(list(d.value.columns)[:3] == ["Task", "Task name", "Assigned crew"] for d in at.dataframe)
