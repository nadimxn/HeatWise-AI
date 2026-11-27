"""UI layer: stylesheet safety, palette contrast, HTML escaping, status semantics, presentation mode."""
import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src import optimizer
from src import ui_components as ui
from src.baseline import build_baseline
from src.data_loader import load_tables
from src.explanations import explain
from src.optimizer import OptimizationResult, optimise
from src.validator import validate_tables

ROOT = Path(__file__).resolve().parents[1]
APP = str(ROOT / "app.py")
CSS = (ROOT / "assets" / "heatwise.css").read_text(encoding="utf-8")
PRESENT_CSS = (ROOT / "assets" / "presentation.css").read_text(encoding="utf-8")


# ----------------------------------------------------------------- stylesheet hygiene
def test_css_files_exist_and_load():
    assert "--bg: #F6F8FB" in CSS and "--teal: #0E9488" in CSS and "--surface: #FFFFFF" in CSS and "--bg-side: #102A43" in CSS
    assert ui.load_css(False) == CSS and ui.load_css(True).endswith(PRESENT_CSS)


@pytest.mark.parametrize("text", [CSS, PRESENT_CSS])
def test_css_avoids_fragile_selectors_and_icon_font_overrides(text):
    code = re.sub(r"/\*.*?\*/", "", text, flags=re.S)          # ignore comments
    assert "emotion" not in code and 'class*="st-' not in code and "[class^=" not in code
    assert "font-family" not in code, "never set font-family: it breaks Streamlit's Material icon font"
    assert "@import" not in code and "url(" not in code, "no external resources / tracking"


def test_css_has_focus_hover_and_responsive_rules():
    assert ":focus-visible" in CSS and ":hover" in CSS
    assert "@media (max-width: 900px)" in CSS and "prefers-reduced-motion" in CSS


def test_no_external_requests_in_app_sources():
    for f in (ROOT / "app.py", ROOT / "src" / "ui_components.py"):
        src = f.read_text(encoding="utf-8")
        assert "http://" not in src and "https://" not in src


# ------------------------------------------------------------------------ contrast
@pytest.mark.parametrize("fg,bg", [("text", "bg"), ("text", "surface"), ("text", "surface_2"), ("muted", "surface"),
                                   ("muted", "bg"), ("side_text", "bg_side"), ("side_muted", "bg_side"),
                                   ("teal_700", "surface"), ("amber_700", "surface"), ("amber_700", "bg"),
                                   ("red", "surface"), ("green", "surface"), ("blue", "surface")])
def test_text_palette_pairs_meet_wcag_aa(fg, bg):
    assert ui.contrast_ratio(ui.PALETTE[fg], ui.PALETTE[bg]) >= 4.5


def test_button_and_chart_label_contrast():
    assert ui.contrast_ratio("#FFFFFF", ui.PALETTE["teal_700"]) >= 4.5       # primary button text
    from src import visualisations as viz
    for fill in (viz.TEAL, viz.ORANGE, viz.BLUE):                            # dark ink on the bright chart fills
        assert ui.contrast_ratio(ui.PALETTE["ink"], fill) >= 4.5, fill
    for wl in ("Light", "Moderate", "Heavy"):
        assert ui.contrast_ratio(viz.WL_TEXT[wl], viz.WL_COLOR[wl]) >= 4.5, wl
    # documented reason for the darker teal: plain brand teal is too light for white text
    assert ui.contrast_ratio("#FFFFFF", ui.PALETTE["teal"]) < 4.5


def test_streamlit_theme_and_charts_share_the_css_tokens():
    cfg = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    assert 'base = "light"' in cfg
    for key, token in (("backgroundColor", "bg"), ("secondaryBackgroundColor", "surface"), ("textColor", "text"),
                       ("primaryColor", "teal")):
        assert f'{key} = "{ui.PALETTE[token]}"' in cfg, key
    from src import visualisations as viz
    assert viz.SURFACE == ui.PALETTE["surface"] and viz.GRID == ui.PALETTE["border"]
    assert viz.TEAL == ui.PALETTE["teal"] and viz.ORANGE == ui.PALETTE["amber"] and viz.INK == ui.PALETTE["text"]
    assert f'--bg-side: {ui.PALETTE["bg_side"]}' in CSS
    for token in ("--bg", "--surface", "--border", "--text", "--teal", "--amber"):
        assert re.search(rf"{token}:\s*{ui.PALETTE[token[2:] if token != '--border' else 'border']}", CSS, re.I), token


def test_figures_use_light_surface_with_navy_text():
    from src import visualisations as viz
    from src.baseline import build_baseline
    p = validate_tables(load_tables(ROOT / "data")[0]).problem
    fig = viz.wbgt_figure(p)
    assert fig.layout.paper_bgcolor == viz.SURFACE and fig.layout.plot_bgcolor == viz.SURFACE
    assert fig.layout.font.color == viz.INK


# --------------------------------------------------------------- component safety
def test_dynamic_strings_are_html_escaped():
    evil = "<script>alert(1)</script>&\"'"
    for out in (ui.kpi_card(evil, evil, evil), ui.chip(evil), ui.page_header(evil, evil), ui.empty_state(evil, evil),
                ui.move_chip(evil, evil, evil, 5), ui.card(evil, ui.bullets([evil]))):
        assert "<script>" not in out


def test_assignment_card_escapes_task_content_and_shows_required_fields():
    tables = load_tables(ROOT / "data")[0]
    tables["tasks"].loc[3, "task_name"] = "<img src=x onerror=alert(1)>"
    p = validate_tables(tables).problem
    b = build_baseline(p)
    r = optimise(p, baseline_crews=b.crew_map)
    ex = explain(p, b, r, counterfactuals=False)
    t = next(x for x in ex.tasks if x.task_id == "T04")
    times = {s.slot_id: f"{s.start}–{s.end}" for s in p.slots}
    card = ui.assignment_card(t, times)
    for needle in ("Original assignment", "Proposed assignment", f"{t.baseline_wbgt_c:.1f}",
                   f"{t.assigned_wbgt_c:.1f}", t.workload, "priority rank", "Proxy contribution",
                   f"{t.delta_contribution_tenths / 10:+.1f}", "EHS professional", "not an approval for work"):
        assert needle in card, needle
    assert "<img" not in card


def test_ui_text_makes_no_safety_or_approval_claims():
    from src.explanations import forbidden_claims
    for out in (ui.shell_header(), ui.review_banner(), ui.hypothetical_notice(), ui.task_review_notice()):
        text = re.sub(r"<[^>]+>", " ", out).replace("not a heat-illness predictor", "")   # mandated negation
        assert forbidden_claims(text) == [], out
    for s in ui.STATUS_STYLE:
        assert forbidden_claims(ui.status_meaning(s)) == []


# ---------------------------------------------------------------- status semantics
def test_each_solver_status_has_distinct_label_and_unknown_is_not_infeasible():
    labels = {s: ui.STATUS_STYLE[s][1] for s in ("OPTIMAL", "FEASIBLE", "INFEASIBLE", "UNKNOWN")}
    classes = {s: ui.STATUS_STYLE[s][0] for s in labels}
    assert len(set(labels.values())) == 4 and len(set(classes.values())) == 4
    assert labels == {"OPTIMAL": "OPTIMAL", "FEASIBLE": "FEASIBLE", "INFEASIBLE": "INFEASIBLE", "UNKNOWN": "UNKNOWN"}
    assert "NOT prove infeasibility" in ui.status_meaning("UNKNOWN")
    assert "optimality NOT proven" in ui.status_meaning("FEASIBLE")
    assert "proven" in ui.status_meaning("OPTIMAL").lower() and "infeasible" not in ui.status_meaning("OPTIMAL").lower()
    assert ui.status_badge("UNKNOWN") != ui.status_badge("INFEASIBLE")


def test_unknown_status_renders_as_info_not_error(monkeypatch):
    def fake_optimise(problem, settings=None, baseline_crews=None, locks=None):
        return OptimizationResult(status="UNKNOWN", headline="UNKNOWN — no feasible schedule was found within "
                                  "the 10s per-pass limit; this does not prove infeasibility.", settings=settings)

    monkeypatch.setattr(optimizer, "optimise", fake_optimise)
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.button(key="optimise_btn").click().run()
    assert not at.exception
    assert any("UNKNOWN" in i.value for i in at.info)
    assert not any("UNKNOWN" in e.value for e in at.error)
    html = " ".join(m.value for m in at.markdown)
    assert "hw-badge unknown" in html and "hw-badge infeasible" not in html
    assert "Optimised score" not in {m.label for m in at.metric}


def test_infeasible_status_renders_as_error_with_infeasible_badge():
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.radio(key="sc_name").set_value("Infeasible demo: required skill missing").run()
    at.button(key="optimise_btn").click().run()
    assert any("INFEASIBLE" in e.value for e in at.error)
    html = " ".join(m.value for m in at.markdown)
    assert "hw-badge infeasible" in html and "hw-badge unknown" not in html


# ------------------------------------------------------------- presentation mode
def metrics(at):
    return {m.label: m.value for m in at.metric}


def test_presentation_mode_changes_look_not_numbers():
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.button(key="optimise_btn").click().run()
    normal = metrics(at)
    at.toggle(key="present").set_value(True).run()
    assert not at.exception
    assert metrics(at) == normal                              # identical numbers
    assert any(".hw-kpi .v { font-size: 3rem; }" in m.value for m in at.markdown)   # presentation CSS injected
    assert "Simulation only; site-specific WBGT measurements" in " ".join(m.value for m in at.markdown)
    at.toggle(key="present").set_value(False).run()
    assert metrics(at) == normal and not any(".hw-hero .stat.main .v { font-size: 5.4rem; }" in m.value
                                             for m in at.markdown)       # rule that exists only in presentation.css


def test_state_is_preserved_across_tab_style_reruns_and_stale_detection():
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.button(key="optimise_btn").click().run()
    assert metrics(at)["Optimised score"] == "38.7"
    at.toggle(key="present").set_value(True).run()            # a rerun must not drop the result
    assert metrics(at)["Optimised score"] == "38.7"
    at.radio(key="sc_name").set_value("Midday higher WBGT").run()
    assert any("stale" in w.value for w in at.warning) and "Optimised score" not in metrics(at)


def test_planner_shows_visible_validation_status_and_never_edits_values():
    at = AppTest.from_file(APP, default_timeout=120).run()
    html = " ".join(m.value for m in at.markdown)
    assert "Input status" in html and "VALID" in html
    before = {k: v.copy() for k, v in at.session_state["working"].items()}
    at.button(key="optimise_btn").click().run()
    after = at.session_state["working"]
    assert all(before[k].equals(after[k]) for k in before)   # running the optimiser never alters user data
