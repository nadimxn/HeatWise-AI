"""Build deliverables/presentation.pptx (final 10-minute pitch) from the REAL evaluation results + real app captures.

    python scripts/run_evaluation.py --tests
    python scripts/verify_ui.py                  # optional: provides the browser-check count shown on slide 10
    python scripts/capture_deck_assets.py        # element screenshots of the running app (deliverables/deck_assets/)
    python scripts/build_presentation.py         # then export to PDF (PowerPoint) -> deliverables/presentation.pdf

Every number on the slides is read from deliverables/evaluation_results.json (computed by the optimiser) or from the test /
browser-verification reports; nothing is typed in by hand. Team details and the presenter are filled in; the submission date is 29-10-2026; only the demo driver stays a [FILL IN] placeholder.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_MARKER_STYLE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "deliverables"
ASSETS = OUT / "deck_assets"

NAVY, TEAL, AMBER = RGBColor(0x10, 0x2A, 0x43), RGBColor(0x0E, 0x94, 0x88), RGBColor(0xF5, 0x9E, 0x32)
INK, MUTED, WHITE = RGBColor(0x10, 0x2A, 0x43), RGBColor(0x4A, 0x5E, 0x73), RGBColor(0xFF, 0xFF, 0xFF)
BG, CARD, BORDER = RGBColor(0xF4, 0xF7, 0xFB), RGBColor(0xFF, 0xFF, 0xFF), RGBColor(0xD6, 0xDE, 0xE8)
AMBER_TINT, TEAL_TINT, GREY = RGBColor(0xFE, 0xF3, 0xE2), RGBColor(0xE4, 0xF4, 0xF2), RGBColor(0x83, 0x92, 0xA5)
LABEL = "SYNTHETIC DATA — NOT MMC DATA"
DISC = "Simulation only; site-specific WBGT measurements and qualified EHS review required before operational use."

R = json.loads((OUT / "evaluation_results.json").read_text(encoding="utf-8"))
ROWS = {r["case"]: r for r in R["results"]}
ENV, TESTS, TRADE = R["environment"], R.get("tests") or {}, R["tradeoff"]
FX = ROWS["Four-slot fixture (spec check)"]
SC = ROWS["Showcase: original conditions"]
MID = ROWS["Showcase: midday WBGT +2.0 (S4,S5)"]
WB = ROWS["Judge challenge: S4 WBGT set to 35.0"]
LOCK = ROWS["Judge challenge: T04 locked at S1 (rule-denied)"]
N_TESTS = (re.search(r"(\d+) passed", TESTS.get("summary_line", "")) or [None, "NOT EXECUTED"])[1]
_ui = OUT / "ui_verification_report.md"
_m = re.search(r"\*\*(\d+) of (\d+) checks passed", _ui.read_text(encoding="utf-8")) if _ui.exists() else None
UI_CHECKS = f"{_m.group(1)} of {_m.group(2)}" if _m else "NOT EXECUTED"
T04 = re.search(r"proxy contribution ([\d.]+) → ([\d.]+) units \(change ([+-][\d.]+)\)", TRADE["sample_explanation_T04"])
CURVE = TRADE["curve"]
f1 = lambda v: "n/a" if v is None else f"{v:.1f}"  # noqa: E731

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
_page = [0]


# ------------------------------------------------------------------ helpers
def shape(slide, x, y, w, h, fill=None, line=None, kind=MSO_SHAPE.RECTANGLE, lw=1.0):
    s = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(lw)
    s.shadow.inherit = False
    return s


def text(slide, x, y, w, h, lines, size=18, bold=False, color=INK, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         target=None, space=6):
    tb = target or slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.08)
    tf.margin_top = tf.margin_bottom = Inches(0.04)
    items = lines if isinstance(lines, list) else [lines]
    for i, ln in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space)
        segs = ln if isinstance(ln, list) else [(ln, bold)]
        for seg, b in segs:
            r = p.add_run()
            r.text = seg
            r.font.size, r.font.bold, r.font.color.rgb, r.font.name = Pt(size), b, color, "Calibri"
    return tb


def picture(slide, path, x, y, w, h, border=True):
    """Place an image scaled to fit inside the box (x,y,w,h), centred; returns the placed (x,y,w,h)."""
    iw, ih = Image.open(path).size
    sc = min(w / iw, h / ih)
    pw, ph = iw * sc, ih * sc
    px, py = x + (w - pw) / 2, y + (h - ph) / 2
    slide.shapes.add_picture(str(path), Inches(px), Inches(py), Inches(pw), Inches(ph))
    if border:
        shape(slide, px, py, pw, ph, None, BORDER, lw=0.75)
    return px, py, pw, ph


def base(title, notes, subtitle=None):
    s = prs.slides.add_slide(BLANK)
    _page[0] += 1
    bg = s.background.fill
    bg.solid()
    bg.fore_color.rgb = BG
    shape(s, 0, 0, 13.333, 0.12, TEAL)
    text(s, 0.5, 0.28, 12.3, 0.95, title, 28, True, NAVY, anchor=MSO_ANCHOR.MIDDLE)
    if subtitle:
        text(s, 0.5, 1.12, 12.3, 0.4, subtitle, 15, False, MUTED)
    shape(s, 0, 7.05, 13.333, 0.45, CARD)
    shape(s, 0, 7.05, 13.333, 0.02, BORDER)
    text(s, 0.4, 7.08, 11.8, 0.4, f"{LABEL}  ·  {DISC}", 10, False, MUTED, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 12.2, 7.08, 0.8, 0.4, str(_page[0]), 12, True, NAVY, PP_ALIGN.RIGHT, MSO_ANCHOR.MIDDLE)
    s.notes_slide.notes_text_frame.text = notes
    return s


def card(slide, x, y, w, h, head, lines, accent=TEAL, size=16, fill=CARD):
    shape(slide, x, y, w, h, fill, BORDER)
    shape(slide, x, y, 0.09, h, accent)
    text(slide, x + 0.2, y + 0.08, w - 0.3, 0.45, head, 18, True, NAVY)
    text(slide, x + 0.2, y + 0.55, w - 0.3, h - 0.6, lines, size, False, INK)


def chip(slide, x, y, w, label, fill, color, size=12):
    c = shape(slide, x, y, w, 0.36, fill, None, MSO_SHAPE.ROUNDED_RECTANGLE)
    text(slide, 0, 0, 0, 0, label, size, True, color, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, target=c, space=0)


def notes(time, role, body, avoid):
    return (f"TIME: {time}   PRESENTER: {role}\n\n{body}\n\nAVOID SAYING: {avoid}")


PRESENTER = "Moe Thuzar Win"
NO_CLAIMS = "'safe', 'approved', 'compliant', 'reduces risk', 'predicts heat illness'. Results are synthetic proxy values."

# ---------------------------------------------------------------- 1. title
s = prs.slides.add_slide(BLANK)
_page[0] += 1
bg = s.background.fill
bg.solid()
bg.fore_color.rgb = NAVY
shape(s, 0, 5.15, 13.333, 0.08, TEAL)
text(s, 0.8, 1.0, 11.8, 1.2, "HeatWise AI", 60, True, WHITE)
text(s, 0.8, 2.25, 11.8, 0.7, "Protect Workers. Plan Smarter. Explain Every Decision.", 28, False, RGBColor(0xC9, 0xE8, 0xE5))
text(s, 0.8, 3.2, 11.8, 1.3, ["An explainable heat-aware work-planning demonstrator for outdoor industrial operations",
                              "MMC Upstart 2026 Catalyst · AI with Purpose · Focus area: Industry 4.0 and Future of Work"],
     18, False, WHITE)
chip(s, 0.8, 4.45, 4.6, LABEL, AMBER, NAVY, 13)
chip(s, 5.55, 4.45, 2.5, "SIMULATION ONLY", NAVY, WHITE, 13)
shape(s, 5.55, 4.45, 2.5, 0.36, None, RGBColor(0x7F, 0x97, 0xAE), MSO_SHAPE.ROUNDED_RECTANGLE)
chip(s, 8.2, 4.45, 3.3, "HUMAN REVIEW REQUIRED", RGBColor(0xF6, 0xD5, 0xD2), RGBColor(0x7A, 0x1F, 0x18), 13)
text(s, 0.8, 5.45, 11.8, 1.6, ["Team Unicorn   ·   Programme: BCS & BDS",
                              "Leader: S M NADIM MAHMUD   ·   Members: Moe Thuzar Win, Hnin Shwe Yee Htun",
                              "Presenter: Moe Thuzar Win   ·   Submission date: 29-10-2026", DISC], 15, False,
     RGBColor(0xC9, 0xE8, 0xE5))
s.notes_slide.notes_text_frame.text = notes(
    "0:15", PRESENTER, "Introduce Team Unicorn and the one-line promise. State up front: this is a "
    "simulation and planning-research demonstrator running on synthetic data, and a qualified human must review any plan.",
    NO_CLAIMS)

# ---------------------------------------------------------------- 2. problem + user
s = base("Planners schedule outdoor work without seeing the heat — and can't explain their moves",
         notes("0:45", PRESENTER,
               "Problem: crews, skills, deadlines and site rules drive the plan; the heat profile of the day is a separate concern. "
               "Re-planning after a change is manual and hard to justify. Named user: the shift / work-planning coordinator at a "
               "fictional outdoor port-and-yard operation (MMC-style context, NOT an MMC deployment). Public guidance exists (DOSH 2016, "
               "NIOSH 2016-106); we did not implement it, and we verified only the identity of the two documents against the official PDFs.",
               "any statistic about illness, injuries or costs (none is claimed)."))
card(s, 0.5, 1.45, 6.1, 4.0, "The problem",
     ["• Crews, skills, deadlines and site rules drive today's plan; the heat profile of the day is a separate concern.",
      "• When a crew drops out or the day gets hotter, a planner re-juggles tasks by hand.",
      "• Moves are hard to justify to a supervisor or an EHS reviewer."], AMBER, 18)
card(s, 6.8, 1.45, 6.0, 4.0, "Named user",
     [[("Shift / work-planning coordinator", True), (" at a fictional outdoor port-and-yard operation (MMC-style context, not an MMC deployment).", False)],
      "Needs to:",
      "• re-plan quickly when inputs change",
      "• respect hard constraints (skills, availability, windows, fixed tasks, site rules, crew limits)",
      "• see WHY a task moved, and when no plan exists"], TEAL, 18)
shape(s, 0.5, 5.65, 12.3, 1.2, AMBER_TINT, AMBER)
text(s, 0.65, 5.7, 12.0, 1.1,
     [[("Public guidance exists and is not replaced: ", True),
       ("Malaysia DOSH heat-stress guideline (2016) and NIOSH criteria document 2016-106. HeatWise implements neither; their identity was "
        "verified against the official PDFs, their recommendations were not read here — the team reviews them before citing.", False)]],
     15, False, INK)

# ---------------------------------------------------------------- 3. solution
s = base("HeatWise re-plans under hard constraints — and shows why each task moved",
         notes("0:45", PRESENTER,
               "Three ideas: optimise, verify, explain. The optimiser is Google OR-Tools CP-SAT. A separate pure-Python validator re-checks every "
               "schedule and recomputes the score. Every explanation is generated from the computed schedule. The picture is a real capture of the "
               "optimised plan: thick outline = task moved, dotted outline = where it was.",
               NO_CLAIMS))
y = 1.5
for i, (head, body, col) in enumerate([
        ("1  Optimise", "Google OR-Tools CP-SAT, two passes: minimise an experimental heat-aware planning score, then moved tasks.", TEAL),
        ("2  Verify", "An independent pure-Python validator re-checks 8 hard constraints and recomputes the score.", AMBER),
        ("3  Explain", "Per-task reasons, restrictions and counterfactual re-solves; exports as CSV / JSON.", TEAL)]):
    card(s, 0.5, y + i * 1.78, 4.6, 1.65, head, [body], col, 15)
picture(s, ASSETS / "deck_gantt_after.png", 5.3, 1.5, 7.6, 4.2)
text(s, 5.3, 5.8, 7.6, 1.1, ["Real capture of the running app: optimised plan, one bar per task, labelled with its crew.",
                             "Thick outline = moved task · dotted outline = original slot · fill = workload category."],
     13, False, MUTED)

# ---------------------------------------------------------------- 4. how it works
s = base("How it works: two-pass CP-SAT, checked by an independent validator",
         notes("0:55", PRESENTER,
               "Data in four CSV tables, validated with every error reported. Pass 1 minimises the experimental score; if proven optimal, pass 2 "
               "fixes that score and minimises moved tasks. This is a true lexicographic solve, not a weighted sum. Unproven results are labelled "
               "'best found'; infeasible inputs produce no schedule and nothing is relaxed. The AI is constraint-based optimisation — not machine "
               "learning and not an LLM.",
               "that the score measures risk or injury."))
boxes = [("Input data\n(4 synthetic\nCSV tables)", 0.5), ("Data validation\n(all errors\nreported)", 3.0), ("AI optimisation\npass 1: min score\npass 2: min moves", 5.5), ("Independent\nverification\n(+ score recompute)", 8.0), ("Results &\nexplainability\n(+ CSV / JSON)", 10.5)]
for label, x in boxes:
    b = shape(s, x, 1.55, 2.3, 1.7, NAVY, None, MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, 0, 0, 0, 0, label.split("\n"), 15, True, WHITE, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, target=b, space=2)
for x in (2.8, 5.3, 7.8, 10.3):
    shape(s, x, 2.25, 0.2, 0.32, AMBER, None, MSO_SHAPE.RIGHT_ARROW)
card(s, 0.5, 3.55, 6.0, 2.35, "Objective (lexicographic)",
     ["Pass 1: minimise Σ workload weight (1/2/4) × relative hypothetical WBGT.",
      "Pass 2: at that proven score, move as few tasks as possible."], TEAL, 16)
card(s, 6.7, 3.55, 6.1, 2.35, "8 hard constraints — never relaxed",
     ["Exactly-once · one task per crew-slot · skills & availability · windows · fixed tasks · explicit allow-rules · crew max_tasks · single horizon."],
     AMBER, 16)
text(s, 0.5, 6.1, 12.3, 0.8,
     [[("The AI is constraint-based optimisation (Google OR-Tools CP-SAT) — ", True), ("not machine learning, not an LLM; no runtime internet or paid API. "
       f"Python {ENV['python']} · OR-Tools {ENV['ortools']} · Streamlit {ENV['streamlit']}.", False)]], 15, False, INK)

# ---------------------------------------------------------------- 5. live demo
s = base("Live demo: Choose scenario → Review tasks → Optimise → Compare → Explain",
         notes("3:00 (live)", PRESENTER + " + demo driver [FILL IN]",
               "Follow the journey strip at the top of the app: 1 choose a scenario; 2 review tasks (inputs valid); 3 press Optimise Schedule — a real "
               "CP-SAT solve; 4 compare before/after, heat vs workload and the trade-off curve; 5 open the explanations. Invite a judge to change one hypothetical "
               "WBGT value or lock a task, then re-run. Presentation mode shows the result large. Fallback: backup_demo_script.md.",
               NO_CLAIMS))
picture(s, ASSETS / "deck_overview_journey.png", 0.4, 1.45, 7.4, 5.35)
steps = [("1", "Choose scenario", "Original · Midday higher WBGT · Crew unavailable"),
         ("2", "Review tasks", "10 tasks, inputs valid, original plan valid"),
         ("3", "Optimise", "Press Optimise Schedule: real CP-SAT solve"),
         ("4", "Compare", "Before/after · heat vs workload · trade-off"),
         ("5", "Explain", "Per-task reasons · judge challenge · export")]
for i, (n, head, sub) in enumerate(steps):
    y0 = 1.5 + i * 0.86
    c = shape(s, 8.05, y0, 0.55, 0.55, TEAL, None, MSO_SHAPE.OVAL)
    text(s, 0, 0, 0, 0, n, 18, True, WHITE, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, target=c, space=0)
    text(s, 8.7, y0 - 0.06, 4.3, 0.4, head, 18, True, NAVY, space=0)
    text(s, 8.7, y0 + 0.3, 4.3, 0.4, sub, 13, False, MUTED, space=0)
picture(s, ASSETS / "deck_presentation_hero.png", 8.05, 5.75, 4.9, 1.2)

# ---------------------------------------------------------------- 6. results
s = base(f"Results on synthetic data: {f1(SC['baseline_score_units'])} → {f1(SC['optimised_score_units'])} — and what moving fewer tasks costs",
         notes("1:00", PRESENTER,
               f"All numbers come from the optimiser. Showcase day: {f1(SC['baseline_score_units'])} to {f1(SC['optimised_score_units'])} "
               f"({SC['pct_change']:+.1f}%), {int(SC['tasks_moved'])} of {int(SC['movable_tasks'])} movable tasks moved, status {SC['solver_status']}. "
               f"The four-slot fixture {f1(FX['baseline_score_units'])} to {f1(FX['optimised_score_units'])} matches a hand calculation and exhaustive search. "
               "The trade-off curve shows the lowest score reachable if at most k tasks may move; zero moves reproduces the original plan. "
               "The objective is unchanged: score first, then moves. Say clearly: these are values of an experimental proxy on hypothetical, synthetic "
               "inputs with a deliberately midday-heavy baseline.",
               "'X% safer', 'X% less risk', any statement about real workers."))
cd = CategoryChartData()
cd.categories = ["Four-slot fixture", "Showcase day", "Midday WBGT +2.0"]
cd.add_series("Original", [FX["baseline_score_units"], SC["baseline_score_units"], MID["baseline_score_units"]])
cd.add_series("Optimised", [FX["optimised_score_units"], SC["optimised_score_units"], MID["optimised_score_units"]])
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.4), Inches(1.5), Inches(6.3), Inches(4.0), cd)
ch = gf.chart
ch.has_legend, ch.legend.position, ch.legend.include_in_layout = True, XL_LEGEND_POSITION.BOTTOM, False
ch.legend.font.size = Pt(12)
ch.has_title = True
ch.chart_title.text_frame.text = "Experimental planning score (relative units)"
ch.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(14)
pl = ch.plots[0]
pl.has_data_labels = True
pl.data_labels.number_format, pl.data_labels.number_format_is_linked = "0.0", False
pl.data_labels.font.size = Pt(12)
for ser, col in zip(pl.series, (GREY, TEAL)):
    ser.format.fill.solid()
    ser.format.fill.fore_color.rgb = col
ch.category_axis.tick_labels.font.size = Pt(12)
ch.value_axis.tick_labels.font.size = Pt(11)
cd2 = CategoryChartData()
cd2.categories = [str(c["max_moves"]) for c in CURVE]
cd2.add_series("Lowest score with at most k moved tasks", [c["score_units"] for c in CURVE])
gf2 = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(6.8), Inches(1.5), Inches(6.1), Inches(4.0), cd2)
c2 = gf2.chart
c2.has_legend = False
c2.has_title = True
c2.chart_title.text_frame.text = "Trade-off: lowest score vs max moved tasks"
c2.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(14)
ser = c2.plots[0].series[0]
ser.format.line.color.rgb, ser.format.line.width = NAVY, Pt(2.5)
ser.marker.style, ser.marker.size = XL_MARKER_STYLE.CIRCLE, 8
ser.marker.format.fill.solid()
ser.marker.format.fill.fore_color.rgb = TEAL
ser.smooth = False
c2.plots[0].has_data_labels = True
c2.plots[0].data_labels.number_format, c2.plots[0].data_labels.number_format_is_linked = "0.0", False
c2.plots[0].data_labels.font.size = Pt(11)
c2.category_axis.tick_labels.font.size = Pt(12)
c2.category_axis.has_title = True
c2.category_axis.axis_title.text_frame.text = "maximum moved tasks allowed"
c2.category_axis.axis_title.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
c2.value_axis.tick_labels.font.size = Pt(11)
text(s, 0.5, 5.6, 12.3, 0.5,
     [[(f"{SC['solver_status']}", True), (f" · {int(SC['tasks_moved'])} of {int(SC['movable_tasks'])} movable tasks moved · solved in {SC['solve_seconds']} s · "
       f"fixture {f1(FX['baseline_score_units'])} → {f1(FX['optimised_score_units'])} verified by hand and by exhaustive search", False)]], 15, False, INK)
shape(s, 0.5, 6.15, 12.3, 0.78, AMBER_TINT, AMBER)
text(s, 0.65, 6.17, 12.0, 0.75,
     [[("Synthetic results only: ", True), ("values of an experimental planning proxy on hypothetical inputs. A lower score is not ‘safer’ and these are not real "
       "occupational safety or health outcomes.", False)]], 14, False, INK, MSO_ANCHOR.MIDDLE if False else MSO_ANCHOR.TOP)

# ---------------------------------------------------------------- 7. explanations
s = base("Every move is explained from the computed schedule",
         notes("0:45", PRESENTER,
               "Open one task, for example T04, the pallet-loading task. The card shows the original and proposed slot with their hypothetical WBGT, "
               "the workload category and priority, eligible crews, the constraints on that task, and the calculated change in the proxy contribution"
               + (f" ({T04.group(1)} to {T04.group(2)}, change {T04.group(3)})" if T04 else "") + ". Alternatives are real re-solves with the task forced into another slot. "
               "Every card ends with the reminder that a qualified EHS professional must review the plan; there is deliberately no approve button.",
               "'approved', 'cleared for work', 'recommended by the AI as safe'."))
_ex = Image.open(ASSETS / "deck_explanation_T04.png")                      # keep the readable top of the card:
_ex.crop((0, 0, _ex.width, int(_ex.height * 0.37))).save(ASSETS / "deck_explanation_T04_top.png")   # assignment, facts, reason
picture(s, ASSETS / "deck_explanation_T04_top.png", 0.5, 1.4, 12.3, 3.35)
bul = ["Original vs proposed slot, with hypothetical WBGT for each",
       "Workload category and planning-priority rank",
       "Eligible crews and the constraints on the task",
       (f"Calculated change in proxy contribution: {T04.group(1)} → {T04.group(2)} units ({T04.group(3)})" if T04 else
        "Calculated change in proxy contribution"),
       "Counterfactual alternatives: real re-solves",
       "‘Requires qualified EHS review’ on every card"]
text(s, 0.5, 4.85, 6.1, 1.5, [[("• ", True), (b, False)] for b in bul[:3]], 17, False, INK, space=6)
text(s, 6.8, 4.85, 6.0, 1.5, [[("• ", True), (b, False)] for b in bul[3:]], 17, False, INK, space=6)
shape(s, 0.5, 6.42, 12.3, 0.5, TEAL_TINT, TEAL)
text(s, 0.6, 6.44, 12.1, 0.45, "Generated from the schedule just computed; change an input and every sentence changes with it.", 15, False, INK)

# ---------------------------------------------------------------- 8. judge challenge
s = base("Change an input — the real optimiser recomputes, or says it cannot",
         notes("0:30", PRESENTER,
               f"Judge challenge: set one slot's hypothetical WBGT (here S4 to 35.0) and the optimiser re-solves from scratch: "
               f"{f1(SC['optimised_score_units'])} without the challenge, {f1(WB['optimised_score_units'])} with it. The two scores are on different hypothetical "
               "inputs, so they are not a before/after improvement. Locking a task into a slot that a rule denies gives INFEASIBLE with the reason; "
               "no constraint is relaxed and no schedule is shown.",
               NO_CLAIMS))
text(s, 0.5, 1.45, 7.2, 0.4, f"Hypothetical WBGT of S4 set to 35.0 → re-solved: {f1(SC['optimised_score_units'])} → {f1(WB['optimised_score_units'])}",
     16, True, NAVY)
picture(s, ASSETS / "deck_judge_impact.png", 0.5, 1.9, 7.2, 1.55)
text(s, 0.5, 3.7, 7.2, 0.4, "Lock T04 into S1, where a rule denies it →", 16, True, NAVY)
picture(s, ASSETS / "deck_infeasible_lock.png", 0.5, 4.15, 7.2, 0.5)
text(s, 0.5, 4.75, 7.2, 1.5, [[("Reason reported by the solver: ", True), (LOCK.get("note", ""), False)]], 14, False, INK)
card(s, 8.0, 1.5, 4.9, 4.9, "What this shows",
     ["• Anyone can change a hypothetical WBGT value or lock a task.",
      "• The result is recomputed, never cached.",
      "• An impossible request returns INFEASIBLE with a reason.",
      "• Nothing is relaxed silently; no schedule is shown for an infeasible problem.",
      "• Results are hidden as stale as soon as inputs change."], TEAL, 16)

# ---------------------------------------------------------------- 9. responsible AI
s = base("Responsible by design: synthetic data, human review, honest limits",
         notes("0:55", PRESENTER,
               "Data: synthetic and seeded (2026), fictitious crew IDs, no personal or biometric data. Human review: a persistent banner and a "
               "'HUMAN REVIEW REQUIRED' state; there is no approval control. Limits: the proxy and its weights are team-chosen and unvalidated, "
               "WBGT values are hypothetical, tasks last one slot. AI use is declared: Claude Code and ChatGPT (OpenAI) — see the declaration form. "
               "References: the identity of the DOSH 2016 and NIOSH 2016-106 documents was verified against the official PDFs; their recommendations were not read or implemented.",
               "that HeatWise complies with DOSH or NIOSH guidance."))
card(s, 0.5, 1.45, 6.1, 2.55, "Synthetic data & privacy",
     ["Seeded synthetic data (seed 2026), fictitious crew IDs; no names, identities, biometric or medical data (PDPA 2010). Runs offline; no paid keys."], TEAL, 18)
card(s, 6.8, 1.45, 6.0, 2.55, "Human review required",
     ["Persistent banner and ‘HUMAN REVIEW REQUIRED — NOT REVIEWED’ state; deliberately no approval button."], AMBER, 18)
card(s, 0.5, 4.2, 6.1, 2.7, "Honest limits",
     ["Weights 1/2/4 are team-selected and unvalidated; WBGT is hypothetical; one-slot tasks; unproven optima are labelled ‘best found’; infeasible → no schedule."], AMBER, 18)
card(s, 6.8, 4.2, 6.0, 2.7, "AI use & sources declared",
     ["Claude Code (built the repository) and ChatGPT/OpenAI (ideation, planning, review) declared; Google OR-Tools and all libraries listed. DOSH 2016 and NIOSH 2016-106: identity verified; recommendations not implemented."],
     TEAL, 17)

# ---------------------------------------------------------------- 10. feasibility
s = base("Feasible today at RM0 — and clear about what must be validated next",
         notes("0:40", PRESENTER,
               f"Built and tested: runs on a laptop, open-source libraries only, four editable CSV inputs, {N_TESTS} automated tests and {UI_CHECKS} real-browser "
               "checks. Everything under FUTURE WORK is NOT built: a pilot with real planners on anonymised data, calibrated site WBGT measurements with "
               "EHS-defined review rules, multi-slot tasks and rest-cycle modelling, scalability tests, expert review of the weights.",
               "any claim of deployment readiness, certification or savings."))
card(s, 0.5, 1.45, 6.1, 4.6, "Built and tested today",
     ["• Runs offline on a laptop; open-source libraries only",
      "• Four editable CSV inputs; reproducible synthetic data",
      f"• {N_TESTS} automated tests passed (Python {ENV['python']}, Windows 11)",
      f"• {UI_CHECKS} real-browser checks passed (Edge)",
      "• Independent validator + exhaustive-search cross-checks"], TEAL, 17)
card(s, 6.8, 1.45, 6.0, 4.6, "FUTURE WORK (not built)",
     ["• Pilot with real planners on anonymised data",
      "• Calibrated site WBGT measurements with EHS-defined review rules",
      "• Multi-slot tasks and rest-cycle modelling",
      "• Larger-scale performance tests",
      "• Expert review of weights and constraints against official guidance"], AMBER, 17)
shape(s, 0.5, 6.2, 12.3, 0.7, AMBER_TINT, AMBER)
text(s, 0.65, 6.23, 12.0, 0.65, "No real-world validation has been done: no pilot, no site WBGT data, no EHS review.", 15, True, INK)

# ---------------------------------------------------------------- 11. conclusion
s = base("Conclusion: a working, explainable, independently verified planning demonstrator",
         notes("0:30", PRESENTER,
               "Close with the one-line promise: change an input, press a button, get a recomputed plan — or an honest explanation of why none exists. "
               "Restate the safeguards: synthetic data, simulation only, qualified human review required. Invite questions (the programme allows Q&A time).",
               NO_CLAIMS))
card(s, 0.5, 1.5, 12.3, 1.8, "HeatWise AI in one line",
     ["Change an input, press a button, get a recomputed plan — or an honest explanation of why none exists."], TEAL, 22)
card(s, 0.5, 3.55, 12.3, 2.3, "Take-aways",
     ["• Real constraint optimisation with auditable hard constraints and an independent validator",
      "• Explanations and limits are part of the product, generated from the computed schedule",
      "• Simulation only: qualified EHS review and site measurements are required before any operational use"], AMBER, 18)
text(s, 0.5, 6.05, 12.3, 0.9, ["Questions?    Team Unicorn (BCS & BDS): S M NADIM MAHMUD (leader), Moe Thuzar Win, Hnin Shwe Yee Htun",
                                "Presenter: Moe Thuzar Win   ·   Date: 29-10-2026"], 16, True, NAVY)

# ---------------------------------------------------------------- appendix: technical diagrams (not part of the 10-minute pitch)
DIAG = OUT / "diagrams"
APPENDIX = [
    ("Appendix A1 — System architecture: what actually runs", "02_system_architecture.png",
     "Streamlit dashboard, Python modules in src/, Google OR-Tools CP-SAT and four local CSV files. There is no database, API server, cloud service or ML model."),
    ("Appendix A2 — How the CP-SAT optimisation works", "04_cpsat_optimisation_flow.png",
     "Two-pass lexicographic solve. FEASIBLE is shown as best found, never as OPTIMAL. INFEASIBLE and UNKNOWN give no schedule. The independent validator can reject a solution."),
    ("Appendix A3 — Responsible AI safeguards", "06_responsible_ai_safeguards.png",
     "Seven safeguards that exist in the code, and what the tool does not do. No automated work authorisation; human EHS review required."),
    ("Appendix A4 — Before / after schedule (real captures)", "07_before_after_schedule.png",
     "Unmodified captures of the running app on the synthetic showcase day. The score is an experimental planning proxy, not a safety result."),
    ("Appendix A5 — User journey in the working prototype", "05_user_journey.png",
     "Eight steps, each a real screen of the app. Includes the judge challenge and the CSV / JSON export."),
    ("Appendix A6 — Logical data model (CSV files, not a database)", "03_logical_data_model.png",
     "Four CSV files with logical references checked in Python by validate_tables. There are no SQL foreign keys."),
]
for title, img, note in APPENDIX:
    s = base(title, notes("0:00 (appendix, not presented)", PRESENTER,
                          note + " Appendix slide for questions; it is outside the timed 10-minute pitch.", NO_CLAIMS))
    picture(s, DIAG / img, 0.5, 1.3, 12.3, 5.65)

prs.save(OUT / "presentation.pptx")
print("saved", OUT / "presentation.pptx", "slides:", len(prs.slides))
