"""Final polish: journey strip, Overview entry point, presentation-mode result hero, readability floors."""
import re
from pathlib import Path

from streamlit.testing.v1 import AppTest

from src import ui_components as ui

ROOT = Path(__file__).resolve().parents[1]
APP = str(ROOT / "app.py")
CSS = (ROOT / "assets" / "heatwise.css").read_text(encoding="utf-8")


HERO_RE = r"<div class='hw-hero'>.*?Not a validated heat-risk assessment\.</div></div>"


def fresh() -> AppTest:
    return AppTest.from_file(APP, default_timeout=120).run()


def html_of(at) -> str:
    return " ".join(m.value for m in at.markdown)


def metrics(at):
    return {m.label: m.value for m in at.metric}


def steps_of(at) -> dict:
    """{step title: state label text} parsed from the rendered journey strip."""
    out = {}
    for m in re.finditer(r"<li class='hw-step (\w+)' title='[^']*'><span class='n'>(\d)</span><span class='b'>"
                         r"<b>([^<]+)</b><small class='st'>([^<]*)</small>", html_of(at)):
        out[m.group(3)] = (m.group(1), m.group(4))
    return out


# ------------------------------------------------------------------- journey strip
def test_journey_component_spells_out_state_and_escapes():
    out = ui.journey([("A <b>", "Where", "done", "<x>"), ("B", "W", "bogus-state", ""), ("C", "W", "warn", "n")])
    assert "Done · &lt;x&gt;" in out and "A &lt;b&gt;" in out and "<x>" not in out
    assert "hw-step todo" in out and "Waiting" in out                 # unknown state falls back safely
    assert out.count("<li") == 3 and "aria-label='Main user journey'" in out
    assert "title='Where'" in out                                     # the page of each step is in the tooltip
    for st in ui.STEP_LABEL.values():
        assert st                                                     # every state has a text label


def test_journey_follows_real_app_state():
    at = fresh()
    s = steps_of(at)
    assert list(s) == ["Enter tasks", "Set crew availability", "Enter WBGT", "Optimise schedule", "Review results"]
    assert s["Enter tasks"][0] == "done" and s["Set crew availability"][0] == "done" and s["Enter WBGT"][0] == "done"
    assert s["Enter WBGT"][1] == "Done \u00b7 synthetic demo"
    assert s["Optimise schedule"] == ("current", "Next") and s["Review results"][0] == "todo"
    at.button(key="optimise_btn").click().run()
    s = steps_of(at)
    assert s["Optimise schedule"][0] == "done" and "OPTIMAL" in s["Optimise schedule"][1]
    assert s["Review results"][0] == "ready"
    at.radio(key="sc_name").set_value("Midday higher WBGT").run()      # inputs changed -> result stale
    s = steps_of(at)
    assert s["Optimise schedule"][0] == "current" and s["Optimise schedule"][1] == "Next \u00b7 re-run"
    assert s["Review results"][0] == "todo"


def test_journey_marks_infeasible_run_as_needing_attention_not_done():
    at = fresh()
    at.radio(key="sc_name").set_value("Infeasible demo: required skill missing").run()
    at.button(key="optimise_btn").click().run()
    s = steps_of(at)
    assert s["Optimise schedule"][0] == "warn" and "INFEASIBLE" in s["Optimise schedule"][1]
    assert s["Review results"][0] == "todo"


def test_journey_flags_invalid_inputs():
    at = fresh()
    ed = at.session_state["working"]["heat_slots"].copy()
    ed.loc[0, "wbgt_c"] = "oops"
    at.session_state["base"] = {**at.session_state["base"], "heat_slots": ed}
    at.session_state["ver"] = at.session_state["ver"] + 1
    at.run()
    s = steps_of(at)
    assert s["Enter WBGT"][0] == "warn" and s["Optimise schedule"][0] == "todo"
    assert s["Enter tasks"][1] == "Waiting \u00b7 fix WBGT first" and s["Set crew availability"][0] == "todo"     # only the WBGT step is flagged


# ------------------------------------------------------- Overview entry point + state
def test_overview_buttons_switch_tabs_without_losing_state():
    at = fresh()
    assert at.button(key="go_lab").label == "Open AI Scheduling Lab"
    at.button(key="optimise_btn").click().run()
    normal = metrics(at)
    at.button(key="go_lab").click().run()
    assert not at.exception and at.session_state["main_tabs"] == "AI Scheduling Lab"
    assert metrics(at) == normal                                      # result and numbers preserved
    at.button(key="go_planner").click().run()
    assert at.session_state["main_tabs"] == "Task Planner" and metrics(at) == normal
    assert at.session_state["run"] is not None


def test_tabs_are_keyed_for_navigation_and_buttons_only_touch_the_tab_key():
    src = (ROOT / "app.py").read_text(encoding="utf-8")
    assert 'key="main_tabs", on_change="rerun"' in src
    body = src[src.index("def go_tab"):src.index("def show_status")]
    assert body.count("st.session_state") == 1                        # the callback changes nothing else


# ---------------------------------------------------------- presentation-mode hero
def test_hero_only_in_presentation_mode_and_numbers_match_metrics():
    at = fresh()
    at.button(key="optimise_btn").click().run()
    assert "hw-hero" not in html_of(at).replace(".hw-hero", "")            # no hero element in normal mode
    m = metrics(at)
    at.toggle(key="present").set_value(True).run()
    assert not at.exception
    h = re.search(HERO_RE, html_of(at), re.S)
    assert h, "hero not rendered"
    hero = h.group(0)
    assert f">{m['Optimised score']}<" in hero and f">{m['Original score']}<" in hero
    assert ">-59.2%<" in hero and ">8 of 8<" in hero and "hw-badge optimal" in hero
    assert "Not a validated heat-risk assessment" in hero and "proxy" in hero
    assert metrics(at) == m                                                # numbers identical
    at.toggle(key="present").set_value(False).run()
    assert "<div class='hw-hero'>" not in html_of(at)


def test_hero_is_placed_above_the_run_controls_in_presentation_mode():
    at = fresh()
    at.button(key="optimise_btn").click().run()
    at.toggle(key="present").set_value(True).run()
    order = [m.value for m in at.markdown]
    hero_i = next(i for i, v in enumerate(order) if "<div class='hw-hero'>" in v)
    chips_i = next(i for i, v in enumerate(order) if "Time limit" in v and "hw-chip" in v)   # run-panel chips
    status_i = next(i for i, v in enumerate(order) if "<div class='hw-status-line'>" in v)   # not the CSS text
    assert hero_i < chips_i < status_i


def test_hero_values_track_a_judge_challenge_recompute():
    at = fresh()
    at.toggle(key="present").set_value(True).run()
    at.selectbox(key="ch_slot").set_value("S4").run()
    at.number_input(key="ch_value").set_value(35.0).run()
    at.button(key="ch_apply_wbgt").click().run()
    hero = re.search(HERO_RE, html_of(at), re.S).group(0)
    assert ">48.7<" in hero and ">134.9<" in hero and metrics(at)["Optimised score"] == "48.7"


def test_hero_component_handles_invalid_baseline_without_claiming_improvement():
    out = ui.result_hero("OPTIMAL", 45.1, None, None, 8, 8, "No improvement is computed.")
    assert "invalid baseline" in out and ">n/a<" in out and "hw-badge optimal" in out


# -------------------------------------------------------------- readability floors
def _rem(selector: str) -> float:
    m = re.search(re.escape(selector) + r"[^{}]*\{[^}]*?font-size:\s*([\d.]+)rem", CSS)
    assert m, selector
    return float(m.group(1))


def test_secondary_text_meets_projector_readability_floors():
    floors = {'[data-testid="stCaptionContainer"]': 1.0, ".hw-kpi .n": 0.95, ".hw-side-h": 0.8, ".hw-chip": 0.9,
              ".hw-card p, .hw-card li": 1.0, ".hw-foot": 0.9, ".hw-section": 0.85, ".hw-slotbox .w": 1.0,
              ".hw-facts": 1.0, ".hw-status-line .t": 1.0, ".hw-hypo": 1.0, ".hw-notice": 1.0}
    for sel, floor in floors.items():
        assert _rem(sel) >= floor, f"{sel}: {_rem(sel)}rem < {floor}rem"


def test_header_is_compact_but_keeps_the_three_labels_and_disclaimer():
    from src.schemas import DISCLAIMER
    head = ui.shell_header()
    for label in ("SYNTHETIC DATA", "SIMULATION ONLY", "HUMAN REVIEW REQUIRED", DISCLAIMER):
        assert label in head
    assert "padding-top: .5rem" in CSS and "margin: 2px 0 8px 0" in CSS
    assert "hw-tag" not in head and "Protect Workers" in ui.brand_block()       # tagline lives in the sidebar brand
