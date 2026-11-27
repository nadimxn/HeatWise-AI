"""Generate deliverables/diagrams/HeatWise_AI_Diagrams.drawio (open in diagrams.net / draw.io).

    python scripts/build_diagrams.py

Seven pages: 1 workflow at a glance, 2 architecture, 3 how the optimiser works (flowchart), 4 activity diagram (swimlanes),
5 sequence diagram (judge challenge), 6 data model + constraints, 7 FUTURE WORK: IoT WBGT integration.

Honesty rule baked into the styling: SOLID shapes = built and tested in this prototype; DASHED GREY shapes = FUTURE WORK (not built).
The prototype has NO IoT device: WBGT values are hypothetical synthetic inputs. The generator validates the XML (unique ids, edge
endpoints, text fit, FUTURE WORK labelling) before writing.
"""
from __future__ import annotations

import math
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "deliverables" / "diagrams" / "HeatWise_AI_Diagrams.drawio"
FOOT = "SYNTHETIC DATA — NOT MMC DATA · Simulation only · Qualified human (EHS) review required"

NAVY, TEAL, AMBER, MUTED = "#102A43", "#0E9488", "#F59E32", "#4A5E73"
BASE = "whiteSpace=wrap;html=1;fontSize={fs};fontFamily=Segoe UI;"
KIND = {
    "navy": "rounded=1;arcSize=10;fillColor=#102A43;strokeColor=#102A43;fontColor=#FFFFFF;",
    "teal": "rounded=1;arcSize=10;fillColor=#0E9488;strokeColor=#0B7A70;fontColor=#FFFFFF;",
    "light": "rounded=1;arcSize=10;fillColor=#FFFFFF;strokeColor=#102A43;strokeWidth=2;fontColor=#102A43;",
    "amber": "rounded=1;arcSize=10;fillColor=#FEF3E2;strokeColor=#F59E32;strokeWidth=2;fontColor=#5A3300;",
    "human": "rounded=1;arcSize=10;fillColor=#FBEDEC;strokeColor=#B3372F;strokeWidth=2;fontColor=#7A1F18;",
    "future": "rounded=1;arcSize=10;dashed=1;dashPattern=8 5;fillColor=#F2F4F7;strokeColor=#8392A5;strokeWidth=2;fontColor=#4A5E73;",
    "data": "shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=12;fillColor=#E4F4F2;strokeColor=#0E9488;strokeWidth=2;fontColor=#102A43;",
    "decision": "rhombus;fillColor=#FEF3E2;strokeColor=#F59E32;strokeWidth=2;fontColor=#5A3300;",
    "terminator": "ellipse;fillColor=#102A43;strokeColor=#102A43;fontColor=#FFFFFF;",
    "text": "text;align=left;verticalAlign=middle;fontColor=#102A43;strokeColor=none;fillColor=none;",
    "note": "shape=note;size=14;fillColor=#FFFBE6;strokeColor=#F59E32;fontColor=#5A3300;align=left;verticalAlign=top;spacing=6;",
    "banner": "rounded=1;arcSize=20;fillColor=#FEF3E2;strokeColor=#F59E32;strokeWidth=2;fontColor=#5A3300;fontStyle=1;",
    "tag": "rounded=1;arcSize=30;dashed=1;fillColor=#FFFFFF;strokeColor=#B3372F;strokeWidth=2;fontColor=#B3372F;fontStyle=1;",
    "lane": "swimlane;horizontal=0;startSize=40;fillColor=#F4F7FB;strokeColor=#9FB3C8;fontColor=#102A43;fontStyle=1;",
    "band": "swimlane;horizontal=0;startSize=34;fillColor=#F4F7FB;strokeColor=#9FB3C8;fontColor=#102A43;fontStyle=1;",
    "head": "rounded=1;arcSize=10;fillColor=#102A43;strokeColor=#102A43;fontColor=#FFFFFF;fontStyle=1;",
    "lifeline": "endArrow=none;dashed=1;dashPattern=6 6;strokeColor=#8392A5;strokeWidth=2;",
}
EDGE = "html=1;rounded=1;edgeStyle=orthogonalEdgeStyle;endArrow=block;endFill=1;strokeColor=#102A43;strokeWidth=2;fontSize=11;fontFamily=Segoe UI;fontColor=#102A43;labelBackgroundColor=#FFFFFF;"
EDGE_FUT = EDGE.replace("strokeColor=#102A43", "strokeColor=#8392A5") + "dashed=1;dashPattern=8 5;"
EDGE_RED = EDGE.replace("strokeColor=#102A43", "strokeColor=#B3372F")


def fmt(text: str) -> str:
    """\n -> <br>, **bold** -> <b>; everything else escaped (labels use html=1)."""
    out = escape(text)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    return out.replace("\n", "<br>")


class Page:
    def __init__(self, name: str, w: int, h: int):
        self.name, self.w, self.h = name, w, h
        self.cells: list = []
        self.ids: set = set()
        self.meta: dict = {}

    def _id(self, i: str) -> str:
        if i in self.ids:
            raise ValueError(f"duplicate id {i} on page {self.name}")
        self.ids.add(i)
        return i

    def box(self, i, text, x, y, w, h, kind="light", fs=13, extra="", parent="1"):
        style = KIND[kind] + BASE.format(fs=fs) + extra
        self.cells.append(dict(t="v", id=self._id(i), value=fmt(text), style=style, x=x, y=y, w=w, h=h, kind=kind, fs=fs,
                               raw=text, parent=parent))
        return i

    def edge(self, src, tgt, label="", style=EDGE, points=None, exit=None, entry=None, sp=None, tp=None, i=None):
        i = i or f"e{len(self.cells)}"
        st = style
        if exit:
            st += f"exitX={exit[0]};exitY={exit[1]};exitDx=0;exitDy=0;"
        if entry:
            st += f"entryX={entry[0]};entryY={entry[1]};entryDx=0;entryDy=0;"
        self.cells.append(dict(t="e", id=self._id(i), value=fmt(label), style=st, src=src, tgt=tgt, points=points or [], sp=sp, tp=tp,
                               raw=label))
        return i

    def title(self, text, sub=None):
        self.box("title", text, 40, 14, self.w - 80, 38, "text", 24, "fontStyle=1;")
        if sub:
            self.box("subtitle", sub, 40, 52, self.w - 80, 26, "text", 14, f"fontColor={MUTED};")
        self.box("footer", FOOT, 40, self.h - 34, self.w - 80, 22, "text", 11, f"fontColor={MUTED};")

    def xml(self, idx: int) -> str:
        rows = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
        for c in self.cells:
            if c["t"] == "v":
                rows.append(f'<mxCell id="{c["id"]}" value="{escape(c["value"], {chr(34): "&quot;"})}" style="{c["style"]}" vertex="1" '
                            f'parent="{c["parent"]}"><mxGeometry x="{c["x"]}" y="{c["y"]}" width="{c["w"]}" height="{c["h"]}" as="geometry"/></mxCell>')
            else:
                src = f' source="{c["src"]}"' if c["src"] else ""
                tgt = f' target="{c["tgt"]}"' if c["tgt"] else ""
                geo = '<mxGeometry relative="1" as="geometry">'
                if c["sp"]:
                    geo += f'<mxPoint x="{c["sp"][0]}" y="{c["sp"][1]}" as="sourcePoint"/>'
                if c["tp"]:
                    geo += f'<mxPoint x="{c["tp"][0]}" y="{c["tp"][1]}" as="targetPoint"/>'
                if c["points"]:
                    geo += '<Array as="points">' + "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in c["points"]) + "</Array>"
                geo += "</mxGeometry>"
                rows.append(f'<mxCell id="{c["id"]}" value="{escape(c["value"], {chr(34): "&quot;"})}" style="{c["style"]}" edge="1" parent="1"{src}{tgt}>{geo}</mxCell>')
        return (f'<diagram id="page{idx}" name="{escape(self.name)}"><mxGraphModel dx="1422" dy="820" grid="1" gridSize="10" guides="1" tooltips="1" '
                f'connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{self.w}" pageHeight="{self.h}" math="0" shadow="0"><root>'
                + "".join(rows) + "</root></mxGraphModel></diagram>")


def future_tag(p: Page, i, x, y, w=330, text="FUTURE WORK — NOT BUILT"):
    p.box(i, text, x, y, w, 28, "tag", 12)


# =================================================================================== page 1
def page1() -> Page:
    p = Page("1 Workflow at a glance", 1700, 960)
    p.title("HeatWise AI — workflow at a glance", "Explainable heat-aware work planning: re-plans tasks under hard constraints, verifies the result, explains every move")
    p.box("banner", "SYNTHETIC DATA — NOT MMC DATA · Simulation only · WBGT values are HYPOTHETICAL inputs today · Qualified human (EHS) review required",
          40, 88, 1620, 36, "banner", 14)
    # row 1: inputs
    p.box("planner", "**Named user**\nShift / work-planning coordinator (fictional port-and-yard operation)", 40, 150, 240, 96, "light")
    p.box("choose", "**1  Choose scenario / edit inputs**\nOverview · Task Planner · upload CSV", 340, 150, 260, 96, "teal")
    p.box("store", "**4 synthetic CSV tables**\nheat_slots (HYPOTHETICAL WBGT) · tasks · crews · assignment_rules", 690, 134, 330, 126, "data")
    future_tag(p, "fut_tag", 1290, 122, 360)
    p.box("iot", "**IoT WBGT sensors on site**\n(calibrated instruments)", 1290, 156, 360, 62, "future")
    p.box("gw", "**Gateway + data-quality checks + EHS-defined ingestion rules**\n→ measured WBGT per slot", 1290, 246, 360, 80, "future")
    p.edge("planner", "choose")
    p.edge("choose", "store", "scenario / edits")
    p.edge("iot", "gw", "", EDGE_FUT)
    p.edge("gw", "store", "NOT BUILT: today the planner supplies hypothetical values", EDGE_FUT, points=[(1150, 286), (1150, 197)], exit=(0, 0.5), entry=(1, 0.5))
    # row 2: engine
    xs = [40, 310, 580, 850, 1120, 1390]
    labs = ["**2  Validate inputs**\nevery error reported; nothing guessed", "**3  Original plan check**\ninvalid baseline is flagged",
            "**4  CP-SAT pass 1**\nminimise experimental score", "**5  CP-SAT pass 2**\nfewest moved tasks at that score",
            "**6  Independent validator**\n8 hard constraints + score recompute", "**7  Explanations**\nreasons + counterfactual re-solves"]
    for k, (x, t) in enumerate(zip(xs, labs)):
        p.box(f"e{k + 1}", t, x, 360, 230, 100, "navy", 13)
    p.edge("store", "e1", "", points=[(855, 310), (155, 310)], exit=(0.5, 1), entry=(0.5, 0))
    for k in range(1, 6):
        p.edge(f"e{k}", f"e{k + 1}")
    # row 3
    p.box("status", "**Solver status shown honestly**\nOPTIMAL · FEASIBLE (best found) · INFEASIBLE (no schedule, nothing relaxed) · UNKNOWN (not a proof of infeasibility)",
          40, 550, 520, 112, "amber")
    p.box("results", "**8  Results**\nBefore/after Gantt · score · heat vs workload · trade-off curve · CSV/JSON export", 640, 550, 420, 112, "teal")
    p.box("judge", "**Judge challenge**\nchange a hypothetical WBGT value or lock a task → real re-solve", 1260, 550, 340, 112, "light")
    p.edge("e3", "status", "", points=[(695, 505), (300, 505)], exit=(0.5, 1), entry=(0.5, 0))
    p.edge("e6", "results", "", points=[(1505, 505), (850, 505)], exit=(0.5, 1), entry=(0.5, 0))
    p.edge("results", "judge", "re-solves from scratch", style=EDGE + "startArrow=block;startFill=1;")
    # row 4
    p.box("human", "**HUMAN REVIEW REQUIRED — NOT REVIEWED**\nEHS professional reviews against site WBGT measurements and official guidance. No approve button; not a certification.",
          640, 730, 560, 110, "human")
    p.box("decision", "Decisions and any operational use happen **outside** HeatWise", 1290, 745, 330, 80, "light")
    p.edge("results", "human", "", EDGE_RED)
    p.edge("human", "decision", "", EDGE_RED)
    # legend
    p.box("lg1", "Built and tested in this prototype", 60, 760, 230, 50, "light", 12)
    p.box("lg2", "FUTURE WORK (not built)", 330, 760, 230, 50, "future", 12)
    p.box("lg3", "Human decision (outside the tool)", 60, 826, 230, 50, "human", 12)
    p.box("lg4", "Key: solid = exists today · dashed grey = future idea", 330, 830, 230, 40, "text", 12, f"fontColor={MUTED};")
    return p


# =================================================================================== page 2
def page2() -> Page:
    p = Page("2 Architecture", 1500, 900)
    p.title("System architecture — what actually runs", "Streamlit app → Python modules → Google OR-Tools CP-SAT → synthetic CSV data (offline; no cloud, no paid API)")
    layers = [("band1", "User interface", 90, 150), ("band2", "Application logic (src/)", 258, 230), ("band3", "Solver", 506, 100),
              ("band4", "Data", 624, 110), ("band5", "Quality and evidence", 752, 100)]
    for i, t, y, h in layers:
        p.box(i, t, 40, y, 1420, h, "band", 13)
    p.box("app", "**app.py (Streamlit)**\n4 tabs: Operations Overview · Task Planner · AI Scheduling Lab · Explainability & EHS Review", 90, 118, 420, 112, "teal")
    p.box("uic", "**ui_components.py + assets/*.css**\ndark console theme, journey strip, presentation mode", 540, 118, 320, 112, "light")
    p.box("viz", "**visualisations.py**\nPlotly charts (Gantt, heat vs workload, trade-off)", 890, 118, 270, 112, "light")
    p.box("state", "**Session state**\nstale-result detection, judge challenge", 1190, 118, 240, 112, "light")
    row1 = [("loader", "**data_loader.py**\nCSV → tables", 90, 200), ("validator", "**validator.py**\ndata checks + independent schedule validator", 310, 240),
            ("baseline", "**baseline.py**\noriginal-plan validity", 570, 190), ("scen", "**scenarios.py**\nWBGT / crew / skill overlays", 780, 210),
            ("score", "**planning_score.py**\nexperimental proxy score", 1010, 200), ("export", "**export.py**\nCSV / JSON", 1230, 200)]
    for i, t, x, w in row1:
        p.box(i, t, x, 290, w, 80, "navy", 12)
    p.box("opt", "**optimizer.py** — two-pass lexicographic CP-SAT model, judge-challenge locks, infeasibility diagnostics, trade-off curve", 90, 392, 520, 80, "navy", 12)
    p.box("expl", "**explanations.py** — per-task reasons, counterfactual re-solves, trade-off text", 640, 392, 420, 80, "navy", 12)
    p.box("schemas", "**schemas.py** — dataclasses and shared safety constants (labels, disclaimer, weights)", 1090, 392, 340, 80, "navy", 12)
    p.box("cpsat", "**Google OR-Tools CP-SAT** — the project's ‘AI’: constraint-based optimisation. Not machine learning, not an LLM.", 90, 540, 1340, 52, "amber", 14)
    p.box("csv", "**data/*.csv** — synthetic, seed 2026 (heat_slots, tasks, crews, assignment_rules)", 90, 660, 470, 56, "data", 12)
    p.box("gen", "**scripts/generate_synthetic_data.py**\nreproducible generator", 590, 660, 360, 56, "light", 12)
    p.box("fut", "**FUTURE WORK — not built:** IoT WBGT ingestion into heat_slots", 980, 654, 450, 68, "future", 12)
    p.box("q1", "**tests/** — pytest suite: unit, exhaustive-search cross-checks, UI flows", 90, 786, 450, 52, "light", 12)
    p.box("q2", "**scripts/verify_ui.py** — real-browser checks at several screen sizes", 570, 786, 430, 52, "light", 12)
    p.box("q3", "**scripts/run_evaluation.py** — evaluation report, demo_results.csv", 1030, 786, 400, 52, "light", 12)
    p.edge("opt", "cpsat")
    p.edge("gen", "csv", "writes", exit=(0, 0.5), entry=(1, 0.5))
    return p


# =================================================================================== page 3
def page3() -> Page:
    p = Page("3 How the optimiser works", 1700, 1420)
    p.title("How it works — from CSV to a verified, explained plan", "Every outcome is shown honestly: no hidden relaxation, no schedule when none exists")
    cx, w = 570, 260
    p.box("s0", "Planner presses **Optimise Schedule**", cx, 96, w, 54, "terminator", 13)
    p.box("s1", "Load the 4 CSV tables (as text)", cx, 176, w, 50, "navy", 13)
    p.box("d1", "Inputs valid?", cx, 252, w, 92, "decision", 14)
    p.box("x1", "Show every error with file / line / column and **STOP**. Nothing is guessed or repaired.", 950, 262, 340, 72, "amber", 12)
    p.box("s2", "Build the original plan: derive crews for the original slots, validate it", cx, 372, w, 66, "navy", 13)
    p.box("d2", "Original plan valid?", cx, 462, w, 92, "decision", 14)
    p.box("x2", "Flag **baseline invalid**: no improvement % is computed from it. Optimisation still runs.", 950, 472, 340, 72, "amber", 12)
    p.box("d3", "Every task has an eligible slot and crew?", cx, 580, w, 110, "decision", 13)
    p.box("x3", "**INFEASIBLE**: reasons per task, no schedule, nothing relaxed.", 950, 594, 340, 72, "human", 12)
    p.box("s4", "**CP-SAT pass 1**: minimise experimental score = Σ workload weight × relative hypothetical WBGT (bounded time)", cx, 710, w, 92, "navy", 12)
    p.box("d4", "Solver status?", cx, 828, w, 100, "decision", 14)
    p.box("x4", "**FEASIBLE**: keep the validated candidate, label ‘best found; optimality not proven’, skip pass 2.", 150, 836, 330, 84, "amber", 12)
    p.box("x5", "**INFEASIBLE**: diagnostics of the conflicting constraint group. No schedule.", 950, 812, 340, 60, "human", 12)
    p.box("x6", "**UNKNOWN / MODEL_INVALID**: no schedule. UNKNOWN is not a proof of infeasibility; raise the time limit.", 950, 886, 340, 76, "human", 12)
    p.box("s5", "**CP-SAT pass 2**: fix the score at the proven optimum, minimise moved tasks (then crew changes)", cx, 980, w, 84, "navy", 12)
    p.box("s6", "**Independent validator** re-checks 8 hard constraints and recomputes the score", cx, 1092, w, 70, "navy", 12)
    p.box("d5", "Agrees with the solver?", cx, 1188, w, 90, "decision", 14)
    p.box("x7", "**RESULT WITHHELD** (SOLUTION_REJECTED): no schedule is shown.", 950, 1198, 340, 62, "human", 12)
    p.box("s7", "**Explanations**: per-task reasons, counterfactual re-solves, trade-off curve", cx, 1306, w, 60, "navy", 12)
    p.box("s8", "Show results + HUMAN REVIEW REQUIRED", cx, 1380, w, 40, "terminator", 12)
    spine = [("s0", "s1"), ("s1", "d1"), ("d1", "s2"), ("s2", "d2"), ("d2", "d3"), ("d3", "s4"), ("s4", "d4"), ("d4", "s5"), ("s5", "s6"), ("s6", "d5"), ("d5", "s7"), ("s7", "s8")]
    yes = {("d1", "s2"), ("d2", "d3"), ("d3", "s4"), ("d5", "s7")}
    for a, b in spine:
        p.edge(a, b, "yes" if (a, b) in yes else ("OPTIMAL" if (a, b) == ("d4", "s5") else ""))
    p.edge("d1", "x1", "no", EDGE_RED)
    p.edge("d2", "x2", "no", EDGE_RED)
    p.edge("d3", "x3", "no", EDGE_RED)
    p.edge("d4", "x4", "FEASIBLE", EDGE, exit=(0, 0.5), entry=(1, 0.5))
    p.edge("d4", "x5", "INFEASIBLE", EDGE_RED, exit=(1, 0.5), entry=(0, 0.5))
    p.edge("d4", "x6", "UNKNOWN", EDGE_RED, exit=(1, 0.5), entry=(0, 0.5), points=[(900, 878), (900, 924)])
    p.edge("x4", "s6", "", EDGE, exit=(0.5, 1), entry=(0, 0.5), points=[(315, 1127)])
    p.edge("d5", "x7", "no", EDGE_RED)
    # side panels
    p.box("pf", "**Experimental proxy (no clinical meaning)**\nscore = Σ over tasks of workload weight × relative_wbgt_tenths(slot)\nweights: Light 1 · Moderate 2 · Heavy 4 (team-selected, unvalidated)\nrelative WBGT = slot WBGT − the day's lowest (hypothetical values)",
          1340, 120, 320, 190, "note", 12)
    p.box("pc", "**8 hard constraints (never relaxed)**\n1 each task exactly once\n2 one task per crew per slot\n3 crew available and skilled\n4 earliest / deadline window\n5 fixed tasks stay put\n6 only explicitly allowed task-slot pairs\n7 crew max_tasks\n8 single one-slot horizon, no phantom allocations",
          1340, 340, 320, 250, "note", 12)
    p.box("pl", "**Judge-challenge locks** are extra hard constraints, re-checked by the validator (C9).", 1340, 620, 320, 70, "note", 12)
    return p


# =================================================================================== page 4
def page4() -> Page:
    p = Page("4 Activity diagram", 1700, 960)
    p.title("Activity diagram — who does what", "Planner, HeatWise app, optimiser/validator and the human EHS reviewer")
    lanes = [("l1", "Planner", 90, 200), ("l2", "HeatWise app (UI)", 290, 200), ("l3", "Optimiser and validator", 490, 250), ("l4", "EHS reviewer (human)", 740, 180)]
    for i, t, y, h in lanes:
        p.box(i, t, 40, y, 1620, h, "lane", 14)
    c = [260, 520, 780, 1040, 1300, 1560]
    ww = 200
    X = lambda k: c[k] - ww // 2  # noqa: E731
    p.box("start", "", 90, 175, 28, 28, "terminator", 10)
    p.box("p1", "**Choose scenario**\nOriginal · midday higher WBGT · crew unavailable · infeasible demo", X(0), 130, ww, 100, "teal", 12)
    p.box("p2", "**Review / edit** tasks, crews and rules (or upload CSV)", X(1), 130, ww, 100, "teal", 12)
    p.box("p3", "**Press Optimise Schedule**", X(2), 130, ww, 100, "teal", 12)
    p.box("p4", "**Compare** results; **judge challenge**: change a WBGT value or lock a task", X(4), 130, ww, 100, "teal", 12)
    p.box("u1", "**Validate** inputs and original plan; show journey strip (Done / Next)", X(1), 330, ww, 100, "navy", 12)
    p.box("u3", "**Show reasons**: no schedule, nothing relaxed; user edits inputs", X(3), 330, ww, 100, "amber", 12)
    p.box("u4", "**Show results**: status badge, KPIs, Gantt before/after, heat vs workload, trade-off", X(4), 330, ww, 100, "navy", 12)
    p.box("u5", "**Explanations** per task + CSV / JSON export", X(5), 330, ww, 100, "navy", 12)
    p.box("o1", "**CP-SAT** pass 1: min score, pass 2: min moves (bounded time)", X(2), 560, ww, 100, "navy", 12)
    p.box("o2", "Status OPTIMAL or FEASIBLE?", X(3), 560, ww, 100, "decision", 12)
    p.box("o3", "**Independent validator** + explanations (counterfactual re-solves)", X(4), 560, ww, 100, "navy", 12)
    p.box("h1", "**HUMAN REVIEW REQUIRED**: EHS professional checks the plan against site WBGT measurements and guidance", X(5), 770, ww, 120, "human", 12)
    p.box("h2", "**Decision outside HeatWise** (no approve button; not a certification)", X(4), 770, ww, 120, "human", 12)
    p.edge("start", "p1")
    p.edge("p1", "p2")
    p.edge("p2", "u1", "inputs")
    p.edge("p2", "p3", "")
    p.edge("p3", "o1", "", exit=(0.5, 1), entry=(0.5, 0))
    p.edge("o1", "o2")
    p.edge("o2", "o3", "yes")
    p.edge("o2", "u3", "no: INFEASIBLE / UNKNOWN", EDGE_RED, exit=(0.5, 0), entry=(0.5, 1))
    p.edge("u3", "p2", "fix inputs", EDGE_FUT, points=[(1040, 112), (520, 112)], exit=(0.5, 0), entry=(0.5, 0))
    p.edge("o3", "u4", "", exit=(0.5, 0), entry=(0.5, 1))
    p.edge("u4", "p4", "", exit=(0.5, 0), entry=(0.5, 1))
    p.edge("p4", "p3", "re-run: re-solves from scratch", EDGE_FUT, points=[(1300, 100), (780, 100)], exit=(0.5, 0), entry=(0.5, 0))
    p.edge("u4", "u5")
    p.edge("u5", "h1", "", EDGE_RED)
    p.edge("h1", "h2", "decision", EDGE_RED)
    return p


# =================================================================================== page 5
def page5() -> Page:
    p = Page("5 Sequence: judge challenge", 1500, 1000)
    p.title("Sequence — a judge changes an input, the real optimiser recomputes", "Example from the bundled data: S4 hypothetical WBGT set to 35.0 → optimum 38.7 without the challenge, 48.7 with it")
    xs = {"j": 160, "ui": 480, "opt": 800, "val": 1120, "exp": 1340}
    names = {"j": "Judge / planner", "ui": "HeatWise UI (Streamlit)", "opt": "Optimiser (CP-SAT)", "val": "Independent validator", "exp": "Explainer"}
    for k, x in xs.items():
        p.box(f"h_{k}", names[k], x - 100, 96, 200, 46, "head", 13)
        p.edge(None, None, "", KIND["lifeline"], sp=(x, 142), tp=(x, 880), i=f"life_{k}")

    def msg(i, a, b, y, text, dashed=False, red=False):
        st = (EDGE_RED if red else EDGE) + "edgeStyle=none;"
        if dashed:
            st += "dashed=1;dashPattern=6 4;"
        p.edge(None, None, text, st, sp=(xs[a], y), tp=(xs[b], y), i=i)

    msg("m1", "j", "ui", 180, "1  set S4 hypothetical WBGT = 35.0 °C")
    p.box("n1", "Apply override to the data; input signature changes → the previous result becomes **STALE**", xs["ui"] + 12, 196, 250, 64, "note", 11)
    msg("m2", "ui", "opt", 290, "2  optimise(problem, locks)")
    p.box("n2", "Pass 1: minimise score.\nPass 2: fewest moves.", xs["opt"] + 12, 306, 190, 50, "note", 11)
    msg("m3", "opt", "val", 390, "3  extracted schedule")
    msg("m4", "val", "opt", 430, "4  8 constraints pass; cost recomputed, agrees", dashed=True)
    msg("m5", "ui", "opt", 490, "5  re-solve the same scenario WITHOUT the challenge")
    msg("m6", "opt", "ui", 530, "6  reference result (38.7)", dashed=True)
    msg("m7", "ui", "exp", 590, "7  explain(schedule): reasons + alternatives")
    msg("m8", "exp", "opt", 640, "8  force a task into another slot (re-solve)")
    msg("m9", "opt", "exp", 680, "9  best total score or INFEASIBLE", dashed=True)
    msg("m10", "exp", "ui", 730, "10  per-task explanation cards", dashed=True)
    msg("m11", "ui", "j", 790, "11  impact panel + HUMAN REVIEW REQUIRED", dashed=True)
    p.box("n4", "Impact panel: 38.7 without vs 48.7 with the challenge. These are different hypothetical inputs, not an improvement.", 160, 820, 760, 40, "note", 11)
    p.box("n3", "If a lock is impossible (e.g. T04 → S1, denied by a rule) the UI shows **INFEASIBLE** with the reason. Nothing is relaxed.", 160, 900, 760, 40, "note", 11)
    return p


# =================================================================================== page 6
def table(p: Page, i, title, fields, x, y, w=330, kind_fill="#FFFFFF"):
    h = 30 + 24 * len(fields)
    p.cells.append(dict(t="v", id=p._id(i), value=fmt(title), style="swimlane;fontStyle=1;childLayout=stackLayout;horizontal=1;startSize=30;horizontalStack=0;"
                        "resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=0;marginBottom=0;html=1;fontSize=13;fontFamily=Segoe UI;"
                        "fillColor=#102A43;strokeColor=#102A43;fontColor=#FFFFFF;", x=x, y=y, w=w, h=h, kind="table", fs=13, raw=title, parent="1"))
    for k, f in enumerate(fields):
        p.cells.append(dict(t="v", id=p._id(f"{i}_f{k}"), value=fmt(f), style="text;strokeColor=#9FB3C8;fillColor=#FFFFFF;align=left;verticalAlign=middle;"
                            "spacingLeft=6;rounded=0;html=1;fontSize=12;fontFamily=Segoe UI;fontColor=#102A43;", x=0, y=30 + 24 * k, w=w, h=24, kind="field",
                            fs=12, raw=f, parent=i))
    return h


def page6() -> Page:
    p = Page("6 Data model and constraints", 1600, 900)
    p.title("Data model and rules — four small synthetic CSV tables", "No personal data. Crew IDs are fictitious. WBGT values are hypothetical.")
    table(p, "t_slots", "heat_slots.csv", ["slot_id (key)", "start_time, end_time", "wbgt_c  ← HYPOTHETICAL (not measured)", "data_origin (= synthetic)"], 40, 110, 340)
    table(p, "t_tasks", "tasks.csv", ["task_id (key), task_name", "workload  Light / Moderate / Heavy", "required_skill", "duration_slots (must be 1)",
                                      "earliest_slot, deadline_slot", "baseline_slot (original plan)", "movable (false = fixed task)"], 560, 110, 380)
    table(p, "t_crews", "crews.csv", ["crew_id (key)  fictitious, e.g. CREW-A", "skills  (semicolon list)", "available_slots  (semicolon list)", "max_tasks  (per day)"], 1060, 110, 360)
    table(p, "t_rules", "assignment_rules.csv", ["task_id  → tasks", "slot_id  → heat_slots", "allowed (true / false)", "reason  (hypothetical planning restriction)"], 560, 400, 380)
    p.edge("t_tasks", "t_slots", "window, baseline", exit=(0, 0.2), entry=(1, 0.3))
    p.edge("t_crews", "t_slots", "available slots", exit=(0.5, 0), entry=(0.5, 0), points=[(1240, 96), (210, 96)])
    p.edge("t_crews", "t_tasks", "skill must match", exit=(0, 0.35), entry=(1, 0.35))
    p.edge("t_rules", "t_tasks", "", exit=(0.5, 0), entry=(0.5, 1))
    p.box("outs", "**Outputs of a run**\nschedule (task → slot, crew) · experimental score · moved tasks · solver status · explanations · CSV / JSON export", 1060, 400, 360, 120, "teal")
    p.box("hc", "**8 hard constraints (never relaxed)**\n1 exactly once · 2 one task per crew-slot · 3 skilled and available · 4 window · 5 fixed tasks stay · 6 explicit allow-rules only (missing = not allowed) · 7 crew max_tasks · 8 single one-slot horizon",
          40, 400, 400, 170, "amber", 12)
    p.box("sc", "**Experimental proxy (no clinical meaning)**\nscore = Σ workload weight × relative_wbgt_tenths(slot)\nweights: Light 1, Moderate 2, Heavy 4 (team-selected, unvalidated)\nobjective: minimise score first, then moved tasks", 40, 610, 400, 130, "note", 12)
    p.box("syn", "**Synthetic data, seed 2026** — generated by scripts/generate_synthetic_data.py. 8 hourly slots, 10 tasks (2 fixed), 3 crews on the showcase day; a 4-slot fixture is used for the hand-checked test.", 560, 640, 860, 70, "light", 12)
    return p


# =================================================================================== page 7
def page7() -> Page:
    p = Page("7 FUTURE WORK: IoT WBGT", 1700, 700)
    p.title("FUTURE WORK — how real IoT WBGT sensors could feed HeatWise (NOT BUILT)", "The prototype uses hypothetical synthetic WBGT values only. Nothing on this page exists in the current system, except the optimiser box.")
    p.box("warn", "FUTURE WORK — NOT BUILT. No IoT device, sensor feed, gateway or network link exists in this prototype, and none was tested.", 40, 90, 1620, 40, "banner", 15)
    xs = [40, 270, 500, 730, 960, 1230, 1460]
    labs = ["**Site WBGT sensors**\ncalibrated instruments", "**Edge gateway / data link**\n(example: MQTT or HTTPS)", "**Data-quality checks**\nrange, gaps, calibration status",
            "**EHS-defined ingestion rules** + human confirmation", "**Hourly slot values**\n→ heat_slots.csv (data_origin = measured)"]
    for k in range(4):
        p.box(f"f{k + 1}", labs[k], xs[k], 180, 200, 100, "future", 12)
    p.box("f5", labs[4], xs[4], 180, 240, 100, "future", 12)
    p.box("f6", "**HeatWise optimiser (unchanged)**\nsame hard constraints, validator and explanations", xs[5], 180, 200, 100, "navy", 12)
    p.box("f7", "**Planner + EHS review**\nhuman decision", xs[6], 180, 190, 100, "human", 12)
    for a, b in [("f1", "f2"), ("f2", "f3"), ("f3", "f4"), ("f4", "f5")]:
        p.edge(a, b, "", EDGE_FUT)
    p.edge("f5", "f6", "", EDGE_FUT)
    p.edge("f6", "f7", "", EDGE_RED)
    p.box("req", "**Required before any real use**\n• calibrated instruments and maintenance\n• ingestion and review rules defined by qualified EHS staff (not invented by the project)\n• privacy: no personal or biometric data\n• a secured data link and device management\n• a pilot on anonymised data and expert review of the weights",
          40, 340, 620, 190, "future", 12)
    p.box("fail", "**Failure handling (design intent)**\n• sensor offline → show the data gap; never fill it silently\n• out-of-range or uncalibrated reading → reject and flag\n• every plan still needs human review",
          700, 340, 460, 190, "future", 12)
    p.box("same", "**What would NOT change**\n• 8 hard constraints, never relaxed\n• independent validation of every schedule\n• no approve button; not a certification\n• ‘experimental proxy’ wording: a lower score is not ‘safer’",
          1200, 340, 460, 190, "navy", 12)
    p.box("today", "**Today (built):** the planner edits hypothetical WBGT values in heat_slots (Task Planner or judge challenge). This is the only WBGT input.",
          40, 580, 1620, 60, "light", 13)
    return p


PAGES = [page1, page2, page3, page4, page5, page6, page7]


# ============================================================================= validation
def validate(pages) -> list:
    problems = []
    for p in pages:
        ids = {c["id"] for c in p.cells}
        for c in p.cells:
            if c["t"] == "e":
                for end in ("src", "tgt"):
                    if c[end] and c[end] not in ids:
                        problems.append(f"{p.name}: edge {c['id']} {end} {c[end]} missing")
                if not ((c["src"] and c["tgt"]) or (c["sp"] and c["tp"])):
                    problems.append(f"{p.name}: edge {c['id']} has no endpoints")
            else:
                if c["kind"] in ("field",):
                    continue
                if c["w"] <= 0 or c["h"] <= 0:
                    problems.append(f"{p.name}: {c['id']} non-positive size")
                if c["kind"] in ("text", "terminator", "band", "lane", "table", "lifeline"):
                    continue
                fs = c["fs"]
                inner_w = c["w"] - 18 if c["kind"] not in ("decision",) else c["w"] * 0.55
                cpl = max(8, inner_w / (fs * 0.56))
                lines = sum(max(1, math.ceil(len(seg) / cpl)) for seg in re.sub(r"\*\*", "", c["raw"]).split("\n"))
                need = lines * fs * 1.32 + 12
                avail = c["h"] if c["kind"] != "decision" else c["h"] * 0.62
                if need > avail:
                    problems.append(f"{p.name}: text may overflow in {c['id']} (needs ~{need:.0f}px, has {avail:.0f}px)")
        # overlap check between real boxes (ignore containers, text, notes placed on lifelines)
        boxes = [c for c in p.cells if c["t"] == "v" and c["kind"] not in ("text", "lane", "band", "field", "tag", "banner", "note", "table") and c["parent"] == "1"]
        for a in range(len(boxes)):
            for b in range(a + 1, len(boxes)):
                A, B = boxes[a], boxes[b]
                if A["x"] < B["x"] + B["w"] and B["x"] < A["x"] + A["w"] and A["y"] < B["y"] + B["h"] and B["y"] < A["y"] + A["h"]:
                    problems.append(f"{p.name}: {A['id']} overlaps {B['id']}")
    # honesty: everything IoT-ish must be future-styled or explicitly labelled
    for p in pages:
        for c in p.cells:
            if c["t"] == "v" and re.search(r"\bIoT\b|sensor|gateway", c["raw"], re.I) and c["kind"] not in ("future", "tag", "text", "banner", "note", "light", "navy"):
                problems.append(f"{p.name}: IoT element {c['id']} is not future-styled")
            if c["t"] == "v" and c["kind"] != "text" and re.search(r"\bIoT\b|sensors? on site|gateway", c["raw"], re.I):
                if c["kind"] not in ("future", "tag", "banner") and not re.search(r"FUTURE|not built|NOT BUILT|No IoT|no IoT", c["raw"]):
                    problems.append(f"{p.name}: {c['id']} mentions IoT without a FUTURE WORK label")
    return problems


def build() -> Path:
    pages = [f() for f in PAGES]
    problems = validate(pages)
    if problems:
        print("\n".join(problems))
        raise SystemExit(f"{len(problems)} diagram problem(s)")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    xml = '<mxfile host="app.diagrams.net" agent="HeatWise AI diagram generator" version="24.7.0" type="device">' + \
          "".join(p.xml(i + 1) for i, p in enumerate(pages)) + "</mxfile>"
    OUT.write_text('<?xml version="1.0" encoding="UTF-8"?>\n' + xml, encoding="utf-8")
    return OUT


if __name__ == "__main__":
    path = build()
    print("wrote", path.relative_to(ROOT), f"({path.stat().st_size / 1024:.0f} KB, {len(PAGES)} pages)")
    sys.exit(0)
