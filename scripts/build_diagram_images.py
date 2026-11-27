"""Generate the slide-ready technical diagrams (SVG + 3840x2160 PNG) in deliverables/diagrams/.

    python scripts/build_diagram_images.py

Every diagram is a 1920x1080 dark-console-style SVG built from the REAL project: module and file names come from src/,
field names from src/schemas.py (TABLE_COLUMNS), statuses and the objective from src/optimizer.py / src/planning_score.py,
numbers from deliverables/evaluation_results.json, screenshots from scripts/capture_diagram_assets.py (the running app).
Text is measured with the Segoe UI font so that nothing overflows its box; an overflow or an overlap stops the build.
PNGs are rendered from the SVG with Edge via Playwright.
"""
from __future__ import annotations

import base64
import html
import json
import sys
from pathlib import Path

from PIL import Image, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.schemas import TABLE_COLUMNS, WORKLOAD_WEIGHT  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "deliverables" / "diagrams"
ASSETS = OUT / "assets"
RESULTS = json.loads((ROOT / "deliverables" / "evaluation_results.json").read_text(encoding="utf-8"))
SHOWCASE = next(r for r in RESULTS["results"] if r["case"] == "Showcase: original conditions")

W, H = 1920, 1080
BG, PANEL, PANEL2, LINE = "#0B1522", "#12233A", "#162B46", "#2C4766"
TEAL, TEAL_BG, AMBER, AMBER_BG = "#14B8A6", "#0F3A3F", "#F59E32", "#3D2C12"
RED, RED_BG, BLUE, TEXT, MUTED = "#F07167", "#3A1B20", "#6AA9FF", "#E8EFF7", "#A9BCD0"
KIND = {  # fill, stroke, title colour, body colour
    "neutral": (PANEL2, LINE, TEXT, MUTED), "teal": (TEAL_BG, TEAL, "#7FE5D9", TEXT),
    "amber": (AMBER_BG, AMBER, "#FFC375", TEXT), "red": (RED_BG, RED, "#FFA79F", TEXT),
    "blue": ("#14284A", BLUE, "#A9CBFF", TEXT), "plain": (PANEL, LINE, TEXT, MUTED),
}
_FONTS = {b: ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf" if b else r"C:\Windows\Fonts\segoeui.ttf", 200) for b in (False, True)}
FOOT = "SYNTHETIC DATA \u2014 NOT MMC DATA  \u00b7  Simulation only  \u00b7  Qualified human (EHS) review required  \u00b7  HeatWise AI, MMC Upstart 2026"


def tw(text: str, size: float, bold: bool = False) -> float:
    return _FONTS[bold].getlength(text) * size / 200


def wrap(text: str, size: float, bold: bool, maxw: float) -> list:
    lines = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split(" "):
            trial = (cur + " " + word).strip()
            if tw(trial, size, bold) <= maxw or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
    return lines


class Diagram:
    def __init__(self, name: str, title: str, subtitle: str):
        self.name, self.parts, self.boxes = name, [], []
        self.parts.append(f'<rect width="{W}" height="{H}" fill="{BG}"/>')
        self.parts.append(f'<rect x="0" y="0" width="{W}" height="8" fill="{TEAL}"/>')
        if tw(title, 40, True) > 1120:
            raise ValueError(f"[{name}] title collides with the label chips")
        self.text(40, 62, title, 40, TEXT, True)
        self.text(40, 98, subtitle, 21, MUTED)
        self.text(40, 1058, FOOT, 17, MUTED)

    # ---- primitives
    def text(self, x, y, s, size, fill=TEXT, bold=False, anchor="start", rotate=None):
        t = f' transform="rotate({rotate} {x} {y})"' if rotate else ""
        self.parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
                          f'font-weight="{700 if bold else 400}"{t}>{html.escape(s)}</text>')

    def rect(self, x, y, w, h, fill, stroke, sw=2, rx=14, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def container(self, x, y, w, h, label, kind="plain"):
        fill, stroke, tcol, _ = KIND[kind]
        self.rect(x, y, w, h, "#0F1D30", stroke, 2, 18, "10 6")
        self.text(x + 18, y + 28, label.upper(), 18, tcol if kind != "plain" else MUTED, True)

    def box(self, x, y, w, h, title, body="", kind="neutral", ts=22, bs=18, pad=14, center=False, sw=2):
        fill, stroke, tcol, bcol = KIND[kind]
        self.rect(x, y, w, h, fill, stroke, sw)
        inner = w - 2 * pad
        tl = wrap(title, ts, True, inner) if title else []
        bl = wrap(body, bs, False, inner) if body else []
        need = len(tl) * ts * 1.25 + (6 if tl and bl else 0) + len(bl) * bs * 1.32
        if need > h - 2 * 8 + 0.5:
            raise ValueError(f"[{self.name}] text overflows box '{title}': needs {need:.0f}px, has {h - 16}px")
        top = y + (h - need) / 2 if center else y + pad - 2
        cx = x + w / 2 if center else x + pad
        anc = "middle" if center else "start"
        cy = top
        for ln in tl:
            self.text(cx, cy + ts * 0.98, ln, ts, tcol, True, anc)
            cy += ts * 1.25
        if tl and bl:
            cy += 6
        for ln in bl:
            self.text(cx, cy + bs * 0.98, ln, bs, bcol, False, anc)
            cy += bs * 1.32
        self.boxes.append((self.name, title, x, y, w, h))

    def arrow(self, pts, color=MUTED, dash=False, sw=3.5):
        d = "M" + " L".join(f"{x} {y}" for x, y in pts)
        dd = ' stroke-dasharray="10 7"' if dash else ""
        self.parts.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}"{dd} stroke-linejoin="round" marker-end="url(#ah)"/>')

    def line(self, pts, color=MUTED, sw=3.5):
        d = "M" + " L".join(f"{x} {y}" for x, y in pts)
        self.parts.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" stroke-linejoin="round"/>')

    def image(self, x, y, w, h, path: Path, border=LINE):
        im = Image.open(path)
        data = base64.b64encode(path.read_bytes()).decode()
        cid = f"clip{len(self.parts)}"
        self.parts.append(f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8"/></clipPath>')
        self.parts.append(f'<image x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice" clip-path="url(#{cid})" '
                          f'href="data:image/png;base64,{data}"/>')
        self.rect(x, y, w, h, "none", border, 2, 8)
        return im.size

    def badge(self, cx, cy, label, fill=TEAL, fg=BG, r=22):
        self.parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}"/>')
        self.text(cx, cy + 8, str(label), 24, fg, True, "middle")

    # ---- output
    def svg(self) -> str:
        for i, a in enumerate(self.boxes):
            for b in self.boxes[i + 1:]:
                if a[2] < b[2] + b[4] and b[2] < a[2] + a[4] and a[3] < b[3] + b[5] and b[3] < a[3] + a[5]:
                    raise ValueError(f"[{self.name}] boxes overlap: '{a[1]}' and '{b[1]}'")
        defs = (f'<defs><marker id="ah" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">'
                f'<path d="M0 0 L10 5 L0 10 z" fill="context-stroke"/></marker></defs>')
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
                f'font-family="Segoe UI, Calibri, Arial, sans-serif">' + defs + "".join(self.parts) + "</svg>")


def tag_row(d: Diagram, y: int):
    """The three standing safety labels (as in the app header)."""
    d.rect(1180, 30, 270, 38, AMBER, AMBER, 1, 19)
    d.text(1315, 56, "SYNTHETIC DATA", 19, "#2A1A00", True, "middle")
    d.rect(1465, 30, 190, 38, PANEL, LINE, 2, 19)
    d.text(1560, 56, "SIMULATION ONLY", 19, TEXT, True, "middle")
    d.rect(1670, 30, 230, 38, RED_BG, RED, 2, 19)
    d.text(1785, 56, "HUMAN REVIEW", 19, "#FFA79F", True, "middle")


# ================================================================================ 01 workflow
def d_workflow() -> Diagram:
    d = Diagram("workflow", "End-to-end workflow", "Input data \u2192 validation \u2192 AI optimisation \u2192 independent verification \u2192 results and explanations")
    tag_row(d, 0)
    steps = [("Input data", "Four synthetic CSV tables: heat slots, tasks, crews, assignment rules.", "neutral"),
             ("Data validation", "Every error reported with file, line and column. Nothing guessed or repaired.", "neutral"),
             ("AI optimisation", "Google OR-Tools CP-SAT. Pass 1: lowest experimental score. Pass 2: fewest moved tasks.", "teal"),
             ("Independent verification", "Separate code re-checks 8 hard constraints and recomputes the score.", "amber"),
             ("Results & explainability", "Before / after Gantt, score, trade-off, per-task reasons, CSV and JSON export.", "teal")]
    bw, gap, x0, y0, bh = 336, 40, 40, 260, 340
    for i, (t, b, k) in enumerate(steps):
        x = x0 + i * (bw + gap)
        d.badge(x + 38, y0 - 6, i + 1)
        d.box(x, y0 + 28, bw, bh, t, b, k, ts=33, bs=27, pad=22)
        if i < 4:
            d.arrow([(x + bw + 4, y0 + 28 + bh / 2), (x + bw + gap - 4, y0 + 28 + bh / 2)], AMBER, sw=5)
    d.box(40, 668, 1840, 120, "If something fails, HeatWise says so",
          "Invalid input \u2192 errors listed, run stops.   INFEASIBLE \u2192 no schedule, nothing relaxed.   UNKNOWN \u2192 no schedule (not a proof of infeasibility).   "
          "Validator disagrees \u2192 schedule withheld.", "amber", ts=26, bs=22, pad=20)
    d.box(40, 820, 1840, 120, "HUMAN REVIEW REQUIRED \u2014 NOT REVIEWED",
          "A qualified EHS professional reviews any plan against site WBGT measurements and official guidance. HeatWise never authorises work "
          "and is not a safety certification.", "red", ts=26, bs=22, pad=20)
    d.text(40, 990, "Everything runs locally on synthetic data. The AI is constraint-based optimisation: not machine learning, not an LLM.", 22, MUTED)
    return d


# ================================================================================ 02 architecture
def d_architecture() -> Diagram:
    d = Diagram("architecture", "System architecture \u2014 what actually runs", "Streamlit dashboard \u2192 Python modules in src/ \u2192 Google OR-Tools CP-SAT. Local CSV files; no database, API server or cloud.")
    tag_row(d, 0)
    X0, CW = 40, 1790
    # UI
    d.container(X0, 128, CW, 160, "User interface \u00b7 Streamlit dashboard (app.py)", "blue")
    tabs = [("Operations Overview", "scenario picker, KPIs, journey"), ("Task Planner", "view / edit tables, upload CSV"),
            ("AI Scheduling Lab", "optimise, compare, trade-off, judge challenge"), ("Explainability & EHS Review", "reasons, review status, export")]
    for i, (t, b) in enumerate(tabs):
        d.box(60 + i * 350, 170, 330, 108, t, b, "blue", ts=21, bs=18, pad=12)
    d.box(1460, 170, 350, 108, "ui_components.py \u00b7 visualisations.py", "Plotly charts, dark console theme (assets/*.css)", "plain", ts=19, bs=18, pad=12)
    d.arrow([(900, 288), (900, 326)], MUTED)
    d.text(920, 314, "scenario \u00b7 edits \u00b7 CSV upload", 18, MUTED)
    # input
    d.container(X0, 330, CW, 160, "Input layer \u00b7 local CSV files (synthetic, seed 2026)", "neutral")
    items = [("heat_slots.csv", "hourly slots, hypothetical WBGT \u00b0C"), ("tasks.csv", "industrial tasks, skill, window"),
             ("crews.csv", "fictitious crews: skills, availability"), ("assignment_rules.csv", "explicit allow / deny task-slot pairs"),
             ("Provenance label", "data_origin = synthetic on every slot")]
    for i, (t, b) in enumerate(items):
        d.box(60 + i * 354, 370, 332, 110, t, b, "teal" if i < 4 else "amber", ts=22, bs=18, pad=12)
    d.arrow([(900, 490), (900, 530)], MUTED)
    # processing
    d.container(X0, 534, CW, 232, "Processing layer \u00b7 src/", "teal")
    proc = [("data_loader.py \u00b7 scenarios.py", "read CSVs as text; apply scenario or WBGT edit", "neutral"),
            ("validator.py \u00b7 validate_tables", "all errors reported; unknown ids rejected", "neutral"),
            ("baseline.py \u00b7 planning_score.py", "original-plan check; experimental score", "neutral"),
            ("optimizer.py \u00b7 CP-SAT", "Google OR-Tools: min score, then fewest moves", "amber"),
            ("validator.py \u00b7 validate_schedule", "independent re-check; score recomputed", "amber"),
            ("explanations.py", "per-task reasons; counterfactual re-solves", "neutral")]
    for i, (t, b, k) in enumerate(proc):
        x = 60 + i * 296
        d.box(x, 574, 270, 180, t, b, k, ts=20, bs=18, pad=12)
        if i < 5:
            d.arrow([(x + 272, 664), (x + 294, 664)], AMBER, sw=3.5)
    d.arrow([(900, 766), (900, 806)], MUTED)
    # output
    d.container(X0, 810, CW, 150, "Output layer \u00b7 shown in the dashboard", "neutral")
    outs = [("Optimised schedule", "task \u2192 slot and crew"), ("Original vs optimised", "score, moves, solver status"),
            ("Interactive Gantt charts", "before / after, heat vs workload"), ("Trade-off analysis", "score vs moved tasks"),
            ("Explainable advice", "reasons, alternatives, restrictions"), ("Review status + export", "HUMAN REVIEW REQUIRED; CSV / JSON")]
    for i, (t, b) in enumerate(outs):
        d.box(60 + i * 296, 848, 270, 100, t, b, "red" if i == 5 else "teal", ts=19, bs=17, pad=10)
    # return arrow output -> UI
    d.arrow([(1832, 885), (1862, 885), (1862, 208), (1832, 208)], BLUE, sw=3.5)
    d.text(1892, 540, "results shown in the 4 tabs", 18, MUTED, False, "middle", rotate=-90)
    d.box(40, 972, 1790, 66, "", "No database, API server, cloud service or ML model exists in this prototype. State lives in the Streamlit session; the only \u2018AI\u2019 is constraint-based optimisation (Google OR-Tools CP-SAT).",
          "amber", bs=19, pad=14, center=True)
    return d


# ================================================================================ 03 data model
def d_data_model() -> Diagram:
    d = Diagram("data_model", "Logical data model \u2014 four CSV files, not a database", "Field names from src/schemas.py. Links are logical references checked in Python by validator.validate_tables(); no SQL foreign keys exist.")
    tag_row(d, 0)

    def entity(x, y, w, name, fields, kind="teal"):
        fill, stroke, tcol, bcol = KIND[kind]
        rowh, head = 38, 52
        h = head + rowh * len(fields)
        d.rect(x, y, w, h, PANEL, stroke, 2.5, 14)
        d.rect(x, y, w, head, fill, stroke, 2.5, 14)
        d.text(x + 16, y + 35, name, 25, tcol, True)
        pos = {}
        for i, (fname, mark) in enumerate(fields):
            fy = y + head + i * rowh
            d.text(x + 16, fy + 27, fname, 20, TEXT)
            if mark:
                d.text(x + w - 16, fy + 27, mark, 18, AMBER if mark.startswith("FK") else "#7FE5D9", True, "end")
            pos[fname] = fy + rowh / 2
            if i:
                d.line([(x + 8, fy), (x + w - 8, fy)], "#233B58", 1)
        d.boxes.append((d.name, name, x, y, w, h))
        return pos, h

    cols = TABLE_COLUMNS
    slot_p, hs = entity(780, 260, 360, "heat_slots.csv", [(c, "PK" if c == "slot_id" else "") for c in cols["heat_slots"]], "teal")
    task_marks = {"task_id": "PK", "earliest_slot": "FK*", "deadline_slot": "FK*", "baseline_slot": "FK*", "required_skill": "skill name"}
    task_p, ht = entity(40, 130, 560, "tasks.csv", [(c, task_marks.get(c, "")) for c in cols["tasks"]], "teal")
    crew_marks = {"crew_id": "PK", "skills": "skill names", "available_slots": "FK* list"}
    crew_p, hc = entity(1320, 130, 560, "crews.csv", [(c, crew_marks.get(c, "")) for c in cols["crews"]], "teal")
    rule_marks = {"task_id": "FK*", "slot_id": "FK*"}
    rule_p, hr = entity(40, 640, 560, "assignment_rules.csv", [(c, rule_marks.get(c, "")) for c in cols["assignment_rules"]], "teal")
    sched = [("task_id", "→ tasks"), ("slot_id", "→ heat_slots"), ("crew_id", "→ crews"), ("moved (vs baseline_slot)", "")]
    sch_p, hsch = entity(1320, 640, 560, "Schedule rows (output)", sched, "amber")
    # tasks -> heat_slots (three slot references, all inside heat_slots' height)
    for f_ in ("earliest_slot", "deadline_slot", "baseline_slot"):
        d.arrow([(602, task_p[f_]), (778, task_p[f_])], AMBER, sw=3)
    d.text(616, task_p["earliest_slot"] - 14, "slot_id reference", 18, AMBER)
    # crews.available_slots -> heat_slots
    d.arrow([(1318, crew_p["available_slots"]), (1142, crew_p["available_slots"])], AMBER, sw=3)
    d.text(1150, crew_p["available_slots"] - 14, "list of slot_id", 18, AMBER)
    # rules -> tasks, rules -> heat_slots
    d.arrow([(320, 638), (320, 130 + ht + 4)], AMBER, sw=3)
    d.text(334, 612, "task_id → tasks.task_id", 18, AMBER)
    ys = rule_p["slot_id"]
    d.arrow([(602, ys), (700, ys), (700, 495), (778, 495)], AMBER, sw=3)
    d.text(612, ys + 34, "slot_id → heat_slots.slot_id", 18, AMBER)
    d.box(760, 540, 520, 156, "crews.skills ↔ tasks.required_skill", "Matched by skill-name text, not by a key. A crew may take a task only if its skills include the task’s required_skill.",
          "plain", ts=20, bs=18, pad=12)
    d.text(1330, 626, "produced in memory by the optimiser; exported as heatwise_schedule.csv", 17, MUTED)
    d.box(40, 890, 1840, 130, "How to read this",
          "PK = identifier. FK* = logical reference, checked by the validator (unknown ids are errors; duplicate ids and duplicate task-slot rules are errors; "
          "a task-slot pair with no rule row is treated as NOT allowed). The schedule rows are produced in memory by the optimiser and exported as "
          "heatwise_schedule.csv; they are not an input file. Each task appears once in a valid schedule; each crew\u2019s load is limited by max_tasks.",
          "neutral", ts=22, bs=19, pad=16)
    return d


# ================================================================================ 04 cp-sat flow
def d_cpsat() -> Diagram:
    d = Diagram("cpsat", "How the CP-SAT optimisation works", "Two-pass lexicographic solve with an independent check. The score is an experimental planning proxy, not a validated heat-risk metric.")
    tag_row(d, 0)
    row1 = [("1  Read validated tables", "Problem = slots, tasks, crews, allow-rules (validate_tables passed).", "neutral"),
            ("2  Pre-checks", "Honour judge locks? Does every task have an eligible slot and crew? If not: INFEASIBLE, no schedule.", "neutral"),
            ("3  Decision variables", "Boolean x[task, slot, crew] = 1 if the task runs in that slot with that crew.", "neutral"),
            ("4  Hard constraints", "Skill, availability, window, allow-rules, fixed tasks, exactly once, one task per crew-slot, crew max_tasks.", "amber"),
            ("5  Objective (pass 1)", "Minimise experimental score = \u03a3 workload weight \u00d7 relative WBGT (tenths).", "teal")]
    bw, gap = 352, 20
    for i, (t, b, k) in enumerate(row1):
        x = 40 + i * (bw + gap)
        d.box(x, 130, bw, 190, t, b, k, ts=24, bs=20, pad=14)
        if i < 4:
            d.arrow([(x + bw + 2, 225), (x + bw + gap - 2, 225)], AMBER, sw=3.5)
    d.arrow([(1824, 322), (1824, 346), (216, 346), (216, 368)], AMBER, sw=3.5)
    # pass 1 + decision
    d.box(40, 372, 350, 150, "6  Pass 1: solve", "CP-SAT, time-limited per pass. Minimises the score only.", "teal", ts=23, bs=18, pad=14)
    d.arrow([(392, 447), (448, 447)], AMBER, sw=3.5)
    cx, cy = 600, 447
    d.parts.append(f'<polygon points="{cx},{cy - 98} {cx + 148},{cy} {cx},{cy + 98} {cx - 148},{cy}" fill="{AMBER_BG}" stroke="{AMBER}" stroke-width="3"/>')
    d.text(cx, cy - 8, "Pass-1", 22, "#FFC375", True, "middle")
    d.text(cx, cy + 20, "status?", 22, "#FFC375", True, "middle")
    d.line([(748, 447), (790, 447)], AMBER, 3.5)
    d.line([(790, 447), (790, 696)], AMBER, 3.5)
    outs = [(372, "OPTIMAL \u2192 pass 2", "Score proven minimal. Fix it, then minimise (n+1)\u00b7moved tasks + crew changes (warm start). If that step is not proven in time, the result says ‘fewest-moves tie-break not proven’.", "teal", 150),
            (534, "FEASIBLE (time limit)", "Best schedule found; optimality NOT proven. Labelled \u2018best found\u2019; pass 2 is skipped.", "amber", 100),
            (646, "INFEASIBLE", "No schedule satisfies all hard constraints. Conflicting group diagnosed; nothing relaxed.", "red", 100)]
    for y, t, b, k, hh in outs:
        d.box(830, y, 590, hh, t, b, k, ts=22, bs=18, pad=14)
        d.arrow([(790, y + hh / 2), (828, y + hh / 2)], AMBER if k != "red" else RED, sw=3.5)
    d.box(830, 758, 590, 100, "UNKNOWN or MODEL_INVALID", "No schedule. UNKNOWN is not a proof of infeasibility; raise the time limit or fix the model.", "red", ts=22, bs=18, pad=14)
    d.arrow([(790, 696), (790, 808), (828, 808)], RED, sw=3.5)
    # validator
    d.box(1480, 372, 400, 150, "7  Independent validator", "Re-checks all 8 hard constraints (and any locks), recomputes the score from raw data.", "amber", ts=22, bs=18, pad=14)
    d.line([(1422, 447), (1450, 447)], AMBER, 3.5)
    d.line([(1450, 447), (1450, 584)], AMBER, 3.5)
    d.arrow([(1450, 447), (1478, 447)], AMBER, sw=3.5)
    d.line([(1422, 584), (1450, 584)], AMBER, 3.5)
    d.arrow([(1680, 524), (1680, 566)], AMBER, sw=3.5)
    d.box(1480, 570, 400, 120, "8  Agrees with the solver?", "Same status, valid schedule, identical score.", "neutral", ts=22, bs=18, pad=14)
    d.box(1480, 730, 400, 150, "Yes: return the result", "Schedule + status label (OPTIMAL or FEASIBLE) + per-task explanations + CSV / JSON export.", "teal", ts=22, bs=18, pad=14)
    d.arrow([(1580, 692), (1580, 728)], TEAL, sw=3.5)
    d.text(1592, 716, "yes", 19, "#7FE5D9", True)
    d.box(1480, 910, 400, 120, "No: SOLUTION_REJECTED", "The schedule is withheld; the disagreement is shown.", "red", ts=22, bs=18, pad=14)
    d.arrow([(1810, 692), (1810, 790), (1900, 790), (1900, 970), (1882, 970)], RED, sw=3.5)
    d.text(1822, 716, "no", 19, "#FFA79F", True)
    # left panels
    d.box(40, 548, 700, 232, "Objective (matches src/planning_score.py)",
          f"experimental score = \u03a3 over tasks of workload weight \u00d7 (slot WBGT \u2212 lowest slot WBGT), in tenths of \u00b0C.  "
          f"Weights: Light {WORKLOAD_WEIGHT['Light']}, Moderate {WORKLOAD_WEIGHT['Moderate']}, Heavy {WORKLOAD_WEIGHT['Heavy']} (team-selected, unvalidated).  "
          "Pass 2 never worsens this score: it is fixed first (lexicographic, not a weighted sum).", "neutral", ts=22, bs=19, pad=16)
    d.box(40, 800, 700, 130, "Experimental planning proxy",
          "Not a validated heat-risk, heat-illness or injury-prediction metric. A lower score is not \u2018safer\u2019; WBGT values are hypothetical synthetic inputs.",
          "red", ts=22, bs=19, pad=16)
    d.box(40, 950, 700, 80, "", "Teal = normal path \u00b7 amber = checks and limits \u00b7 red = no schedule shown", "plain", bs=19, pad=14, center=True)
    d.box(830, 878, 590, 152, "Status vocabulary", "OPTIMAL = proven. FEASIBLE = found, not proven. INFEASIBLE = proven none. UNKNOWN = limit reached, nothing found. "
          "MODEL_INVALID, SOLUTION_REJECTED = no schedule shown.", "plain", ts=21, bs=18, pad=14)
    return d


# ================================================================================ 05 user journey
def d_journey() -> Diagram:
    d = Diagram("journey", "User journey in the working prototype", "A planning coordinator, step by step. Every step exists in the app; each picture is a real screenshot of the running dashboard (synthetic data).")
    tag_row(d, 0)
    steps = [("Open HeatWise AI", "Opens on Operations Overview with the safety labels visible.", "journey_1_open.png"),
             ("Select a synthetic scenario", "Original, midday higher WBGT, crew unavailable, or the infeasible demo.", "journey_2_scenario.png"),
             ("Review / edit tasks", "Task Planner: view and edit the tables, or upload CSV files.", "journey_3_review_tasks.png"),
             ("Run optimisation", "AI Scheduling Lab: press Optimise Schedule (a real CP-SAT solve).", "journey_4_optimise.png"),
             ("Compare original and proposed", "Before / after Gantt charts, score and moved tasks.", "journey_5_compare.png"),
             ("Inspect task explanations", "Why each task moved, alternatives and restrictions.", "journey_6_explain.png"),
             ("Test the judge challenge", "Change one hypothetical WBGT value or lock a task; it re-solves.", "journey_7_judge.png"),
             ("Export or review results", "Schedule CSV, explanations CSV, result JSON; EHS review notes.", "journey_8_export.png")]
    cw, gap, ch = 440, 30, 396
    for i, (t, b, img) in enumerate(steps):
        col, row = i % 4, i // 4
        x, y = 35 + col * (cw + gap), 128 + row * (ch + 46)
        d.rect(x, y, cw, ch, PANEL, LINE, 2, 14)
        d.badge(x + 34, y + 36, i + 1, TEAL if i < 7 else AMBER)
        for k, ln in enumerate(wrap(t, 23, True, cw - 100)):
            d.text(x + 72, y + 32 + k * 28, ln, 23, TEXT, True)
        d.image(x + 20, y + 76, 400, 225, ASSETS / img)
        d.boxes.append((d.name, t, x, y, cw, ch))
        yy = y + 330
        for ln in wrap(b, 21, False, cw - 40):
            d.text(x + 20, yy, ln, 21, MUTED)
            yy += 28
        if col < 3:
            d.arrow([(x + cw + 3, y + 190), (x + cw + gap - 3, y + 190)], AMBER, sw=4)
    d.arrow([(1755, 128 + ch + 3), (1755, 128 + ch + 24), (255, 128 + ch + 24), (255, 128 + ch + 43)], AMBER, sw=4)
    return d


# ================================================================================ 06 responsible AI
def d_responsible() -> Diagram:
    d = Diagram("responsible", "Responsible AI safeguards", "How HeatWise avoids unsupported recommendations: seven safeguards that exist in the code, and what the tool deliberately does not do.")
    tag_row(d, 0)
    d.box(40, 128, 1840, 84, "Synthetic-data provenance", "Every heat slot carries data_origin; every screen and export shows \u2018SYNTHETIC DATA \u2014 NOT MMC DATA\u2019. WBGT values are hypothetical inputs, not measurements.",
          "amber", ts=22, bs=19, pad=14, center=True)
    gates = [("1  Input validation", "validate_tables reports every error with file, line, column. Missing rule = not allowed.", "neutral"),
             ("2  Hard constraints", "8 constraints, never relaxed. No valid plan means INFEASIBLE and no schedule.", "neutral"),
             ("3  Solver status", "OPTIMAL, FEASIBLE (best found), UNKNOWN and INFEASIBLE are shown as different states.", "neutral"),
             ("4  Independent validation", "Separate code re-checks and recomputes the score. Disagreement: SOLUTION_REJECTED.", "teal"),
             ("5  Task explanations", "Each move is explained from the computed schedule; wording is tested for unsupported claims.", "teal"),
             ("6  Human EHS review", "Every screen and export says HUMAN REVIEW REQUIRED \u2014 NOT REVIEWED. No approve button.", "red"),
             ("7  Decision outside", "No automated work authorisation. Plans are proposals for a qualified person.", "red")]
    bw, gap = 237, 30
    for i, (t, b, k) in enumerate(gates):
        x = 40 + i * (bw + gap)
        d.box(x, 236, bw, 330, t, b, k, ts=23, bs=20, pad=14)
        if i < 6:
            d.arrow([(x + bw + 2, 400), (x + bw + gap - 2, 400)], AMBER, sw=4)
    d.box(40, 600, 900, 340, "What HeatWise does not do",
          "\u2022 It does not predict heat illness or injury.\n\u2022 It does not check legal exposure limits or certify DOSH / NIOSH compliance.\n"
          "\u2022 It does not guarantee or measure worker safety.\n\u2022 It does not authorise work.\n\u2022 It does not use real measurements: WBGT values are hypothetical.",
          "red", ts=28, bs=25, pad=20)
    d.box(980, 600, 900, 340, "The score is an experimental planning proxy",
          "\u2022 Weights Light 1, Moderate 2, Heavy 4 are team-selected and unvalidated.\n\u2022 A lower score does not mean \u2018safer\u2019.\n"
          "\u2022 Results are computed on synthetic inputs; they do not predict real outcomes.\n\u2022 Real use needs site WBGT measurements, expert review of the weights and a pilot.",
          "amber", ts=28, bs=25, pad=20)
    return d


# ================================================================================ 07 before / after
def d_before_after() -> Diagram:
    s = SHOWCASE
    d = Diagram("before_after", "Before / after schedule",
                "Real captures from the running app (showcase day, synthetic data). Charts are unmodified screenshots; numbers come from evaluation_results.json.")
    tag_row(d, 0)
    kp = Image.open(ASSETS / "ba_kpis.png").size
    kw = 1180
    kh = round(kw * kp[1] / kp[0])
    d.image(40, 126, kw, kh, ASSETS / "ba_kpis.png")
    d.box(1250, 126, 630, kh, "Solver status and data origin",
          f"{s['solver_status']}: score proven, fewest moves proven. {s['tasks_moved']} of {s['movable_tasks']} movable tasks moved. Data origin: synthetic.",
          "plain", ts=24, bs=22, pad=16)
    y = 126 + kh + 22
    bs_ = Image.open(ASSETS / "ba_before.png").size
    cw = 906
    ch = round(cw * bs_[1] / bs_[0])
    as_ = Image.open(ASSETS / "ba_after.png").size
    d.image(40, y, cw, ch, ASSETS / "ba_before.png")
    d.image(40 + cw + 28, y, cw, round(cw * as_[1] / as_[0]), ASSETS / "ba_after.png")
    y2 = y + ch + 30
    d.text(40, y2, "Same workload colours in both charts: Light teal, Moderate blue, Heavy amber. Labels show the crew; thick outline = moved task; dotted = original slot.", 20, MUTED)
    yb = y2 + 22
    hb = min(1040 - yb, 120)
    d.box(40, yb, 900, hb, "Experimental planning-priority score",
          f"{s['baseline_score_units']:.1f} → {s['optimised_score_units']:.1f}  ({s['pct_change']:.1f}%): a change in a proxy on synthetic data only.", "teal", ts=24, bs=22, pad=16)
    d.box(980, yb, 900, hb, "Not a safety result",
          "Not evidence of better worker health or industrial safety. Human EHS review required.", "red", ts=24, bs=22, pad=16)
    return d


DIAGRAMS = [("01_end_to_end_workflow", d_workflow), ("02_system_architecture", d_architecture), ("03_logical_data_model", d_data_model),
            ("04_cpsat_optimisation_flow", d_cpsat), ("05_user_journey", d_journey), ("06_responsible_ai_safeguards", d_responsible),
            ("07_before_after_schedule", d_before_after)]

MERMAID = """%% HeatWise AI - logical data model (editable Mermaid ER source). CSV files, NOT a SQL database.
%% Field names come from src/schemas.py TABLE_COLUMNS. Relationships are logical references checked by
%% validator.validate_tables(); there are no database foreign keys.
erDiagram
    HEAT_SLOTS {
        string slot_id PK
        string start_time
        string end_time
        float  wbgt_c "hypothetical, not measured"
        string data_origin "synthetic"
    }
    TASKS {
        string task_id PK
        string task_name
        string workload "Light | Moderate | Heavy"
        string required_skill "matched by name to crews.skills"
        int    duration_slots "must be 1"
        string earliest_slot FK
        string deadline_slot FK
        string baseline_slot FK
        bool   movable
    }
    CREWS {
        string crew_id PK "fictitious"
        string skills "semicolon list"
        string available_slots "semicolon list of slot_id"
        int    max_tasks
    }
    ASSIGNMENT_RULES {
        string task_id FK
        string slot_id FK
        bool   allowed
        string reason
    }
    SCHEDULE_ROW {
        string task_id FK
        string slot_id FK
        string crew_id FK
        bool   moved
    }
    TASKS }o--|| HEAT_SLOTS : "earliest / deadline / baseline slot"
    CREWS }o--o{ HEAT_SLOTS : "available_slots (list)"
    ASSIGNMENT_RULES }o--|| TASKS : "task_id"
    ASSIGNMENT_RULES }o--|| HEAT_SLOTS : "slot_id (one rule per task-slot pair)"
    SCHEDULE_ROW }o--|| TASKS : "scheduled exactly once if a plan exists"
    SCHEDULE_ROW }o--|| HEAT_SLOTS : "slot_id"
    SCHEDULE_ROW }o--|| CREWS : "crew_id (limited by max_tasks)"
"""


def render_pngs(names) -> None:
    from playwright.sync_api import sync_playwright
    from capture_screenshots import launch

    with sync_playwright() as p:
        browser = launch(p)
        page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=2)
        for n in names:
            svg = (OUT / f"{n}.svg").read_text(encoding="utf-8")
            page.set_content(f"<html><body style='margin:0;background:#0B1522'>{svg}</body></html>")
            page.evaluate("document.fonts.ready")
            page.screenshot(path=str(OUT / f"{n}.png"), clip={"x": 0, "y": 0, "width": W, "height": H})
            print("rendered", n)
        browser.close()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    names = []
    for n, fn in DIAGRAMS:
        (OUT / f"{n}.svg").write_text(fn().svg(), encoding="utf-8")
        names.append(n)
    (OUT / "03_logical_data_model.mmd").write_text(MERMAID, encoding="utf-8")
    render_pngs(names)


if __name__ == "__main__":
    main()
