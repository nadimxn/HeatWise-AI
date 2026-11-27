"""Generate deliverables/project_summary.md and project_summary.pdf (2 pages, written for judges) from the REAL results.

    python scripts/run_evaluation.py --tests && python scripts/verify_ui.py && python scripts/build_summary.py

Every figure comes from deliverables/evaluation_results.json (computed by the optimiser), the test summary stored there, and
deliverables/ui_verification_report.md. Team details come from docgen_common (supplied by the team). The workflow picture is
deliverables/diagrams/HeatWise_workflow_at_a_glance.png (exported from the draw.io set; dashed grey = FUTURE WORK, not built).
"""
from __future__ import annotations

import base64
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docgen_common import DISC, LABEL, ROOT, TEAM_LINE, inline, render_pdf  # noqa: E402

OUT = ROOT / "deliverables"
WORKFLOW_PNG = OUT / "diagrams" / "HeatWise_workflow_at_a_glance.png"
SYN_REAL = ("All results in this project are computed on synthetic, hypothetical inputs. They are not real occupational safety "
            "or health outcomes and do not predict any.")

R = json.loads((OUT / "evaluation_results.json").read_text(encoding="utf-8"))
ROWS = {r["case"]: r for r in R["results"]}
ENV, TESTS, TRADE = R["environment"], R["tests"], R["tradeoff"]
_ui = (OUT / "ui_verification_report.md").read_text(encoding="utf-8")
_m = re.search(r"\*\*(\d+) of (\d+) checks passed", _ui)
UI_CHECKS = f"{_m.group(1)} of {_m.group(2)}" if _m else "NOT EXECUTED"
N_TESTS = (re.search(r"(\d+) passed", TESTS.get("summary_line", "")) or [None, "NOT EXECUTED"])[1]
CURVE = TRADE["curve"]
f1 = lambda v: "n/a" if v is None else f"{v:.1f}"  # noqa: E731
pct = lambda v: "n/a" if v is None else f"{v:+.1f}%"  # noqa: E731


def row_cells(label: str, case: str) -> list:
    r = ROWS[case]
    moved = "—" if r.get("tasks_moved") is None or r["solver_status"] == "INFEASIBLE" else f"{int(r['tasks_moved'])}"
    base = f1(r.get("baseline_score_units")) if r.get("baseline_valid") else ("invalid" if r["solver_status"] != "INFEASIBLE" else "—")
    return [label, base, f1(r.get("optimised_score_units")), pct(r.get("pct_change")), r["solver_status"], moved]


EVAL_ROWS = [
    row_cells("Four-slot fixture (hand-checked)", "Four-slot fixture (spec check)"),
    row_cells("Showcase day, original conditions", "Showcase: original conditions"),
    row_cells("Midday hypothetical WBGT +2.0 (S4, S5)", "Showcase: midday WBGT +2.0 (S4,S5)"),
    row_cells("One slot (S4) +4.0", "Showcase: single slot S4 +4.0"),
    row_cells("CREW-C unavailable", "Showcase: CREW-C unavailable"),
    row_cells("CREW-B unavailable", "Showcase: CREW-B unavailable"),
    row_cells("Skill ‘lifting’ removed from all crews", "Showcase: no 'lifting' skill (infeasible demo)"),
    row_cells("Judge challenge: S4 set to 35.0", "Judge challenge: S4 WBGT set to 35.0"),
    row_cells("Judge challenge: T04 locked at S5", "Judge challenge: T04 locked at S5"),
    row_cells("Judge challenge: T04 locked at S1 (rule-denied)", "Judge challenge: T04 locked at S1 (rule-denied)"),
]
SC = ROWS["Showcase: original conditions"]
N_INFEASIBLE = sum(1 for r in EVAL_ROWS if r[4] == "INFEASIBLE")
TRADE_TXT = "; ".join(f"at most {c['max_moves']} moves → {c['score_units']:.1f}" for c in CURVE if c["max_moves"] in (0, CURVE[len(CURVE) // 2]["max_moves"], CURVE[-1]["max_moves"]))

TAGLINE = "Protect Workers. Plan Smarter. Explain Every Decision."
IN_30S = (
    "On a hot day, *when* a job is done matters. **HeatWise AI** is a working planning demonstrator: give it a day's tasks, crews and hourly "
    "heat conditions and it re-plans the work under hard rules, moving heavy jobs towards cooler hours without ever breaking a skill, "
    "availability, deadline or site restriction. It then **checks its own answer with separate code** and **explains, task by task, why each "
    "job moved**. If no valid plan exists, it says so instead of guessing. Everything here runs on synthetic data, and a qualified human reviews any plan.")
PROBLEM = (
    "Picture an outdoor port-and-yard operation: ten one-hour tasks, three crews with different skills, and eight working hours. The "
    "**shift / work-planning coordinator** (our named user, at a *fictional* site: MMC-style context, not an MMC deployment) must respect crews, skills, "
    "deadlines and site rules. The heat profile of the day is a separate concern, a crew dropping out forces a manual re-juggle, and each move is hard "
    "to justify to a supervisor or an EHS reviewer. The coordinator keeps final responsibility; HeatWise supports the decision and never makes it.")
PILLARS = [
    ("1  Optimise", "Google OR-Tools CP-SAT re-sequences the tasks under 8 hard constraints that are never relaxed. Pass 1 finds the lowest experimental "
                    "planning-priority score; pass 2 keeps that score and moves as few tasks as possible."),
    ("2  Verify", "An independent pure-Python validator re-checks every constraint and recomputes the score. If the solver and the checker "
                  "disagree, the result is withheld. Impossible inputs give an explicit INFEASIBLE with reasons, never a made-up plan."),
    ("3  Explain", "For every task: where it was, where it moved, why, the next-best alternatives and what each would cost. Judges can "
                   "change one hypothetical WBGT value or lock a task and watch the optimiser genuinely re-solve; results export to CSV / JSON."),
]
HOW_CAPTION = ("**How it works, end to end.** Solid boxes are built and tested. The dashed grey box is **FUTURE WORK — not built**: today the coordinator "
               "supplies hypothetical WBGT values; real sensor data would still need calibrated instruments, EHS-defined rules and human review.")
TECH = (
    f"Python {ENV['python']}; Google OR-Tools {ENV['ortools']} (CP-SAT); Streamlit {ENV['streamlit']}; pandas {ENV['pandas']}; Plotly. The ‘AI’ is "
    "constraint-based optimisation: it is not machine learning, not an LLM, and needs no internet or paid API. It runs offline on a laptop "
    "at RM0. Pipeline: CSV data → validation → CP-SAT → independent validator → explanations and export → Streamlit UI "
    "(Operations Overview, Task Planner, AI Scheduling Lab, Explainability & EHS Review).")
EVAL_NOTE = [
    f"The four-slot fixture ({f1(ROWS['Four-slot fixture (spec check)']['baseline_score_units'])} → {f1(ROWS['Four-slot fixture (spec check)']['optimised_score_units'])}) "
    "matches a hand calculation and an exhaustive search. Trade-off (score vs moved tasks): " + TRADE_TXT + ". The objective never changes: score first, then moves.",
    f"Automated tests: `python -m pytest -q` → {TESTS['summary_line']} (Windows 11, Python {ENV['python']}). Real-browser checks (Edge): {UI_CHECKS} passed.",
    "Scores are values of an experimental planning proxy on hypothetical, synthetic inputs with a deliberately midday-heavy baseline. They are "
    "not measures of risk, illness, cost or compliance. " + SYN_REAL,
]
RESPONSIBLE = (
    "Seeded synthetic data (seed 2026) with fictitious crew IDs; no personal, biometric or medical data (PDPA 2010). The labels ‘SYNTHETIC DATA — NOT MMC DATA’ and "
    "‘Simulation only’ appear on every page, export and slide, and every result carries ‘HUMAN REVIEW REQUIRED — NOT REVIEWED’; there is deliberately no approval "
    "control. HeatWise does not predict heat illness, check exposure limits or authorise work. AI assistance (Claude Code; ChatGPT/OpenAI), Google OR-Tools and all "
    "libraries are declared in the declaration form. The DOSH 2016 guideline and NIOSH 2016-106 criteria document were checked against the official PDFs on 2026-10-29 "
    "(identity only); nothing in them is implemented.")
LIMITS = [
    "Tasks last exactly one slot; no rest cycles, acclimatisation or cumulative exposure.",
    "WBGT values are hypothetical; the proxy and its weights (1/2/4) are team-selected, unvalidated and have no clinical meaning; a lower score is not ‘safer’.",
    "The showcase percentages come from a hand-designed, deliberately midday-heavy baseline.",
    "Tested on small instances on one machine (Windows 11, Microsoft Edge); no scalability study; no pilot, no site WBGT data and no EHS review.",
]
FUTURE = [
    "Pilot with real planners on anonymised data.",
    "Calibrated site WBGT ingestion with EHS-defined review rules (the dashed path in the diagram).",
    "Multi-slot tasks and rest-cycle modelling; larger-scale performance tests.",
    "Expert review of the weights and constraints against official guidance.",
]
HEAD = [f"**{LABEL}.** {DISC} Human review is required.", TEAM_LINE]
TILES = [
    (f"{f1(SC['baseline_score_units'])} → {f1(SC['optimised_score_units'])}",
     f"experimental planning score on the showcase day ({pct(SC['pct_change'])}); a proxy on synthetic data, not a safety result"),
    (f"{int(SC['tasks_moved'])} of {int(SC['movable_tasks'])}", f"movable tasks moved; status {SC['solver_status']} (score and fewest moves proven) in {SC['solve_seconds']:.2f} s"),
    (f"{N_TESTS} tests", f"and {UI_CHECKS} real-browser checks pass; {N_INFEASIBLE} impossible cases return INFEASIBLE with no schedule"),
]


def data_uri() -> str:
    return "data:image/png;base64," + base64.b64encode(WORKFLOW_PNG.read_bytes()).decode()


# ------------------------------------------------------------------------------- markdown
def md() -> str:
    L = ["# HeatWise AI — Project Summary", "", f"**{TAGLINE}**", "",
         "**MMC Upstart 2026 Catalyst · AI with Purpose · Focus area 04: Industry 4.0 and Future of Work**", ""]
    L += [f"> {HEAD[0]}", "", HEAD[1], "", "## HeatWise AI in 30 seconds", "", IN_30S, "", "## 1. The problem and the user", "", PROBLEM, "",
          "## 2. Our solution: optimise, verify, explain", ""]
    L += [f"- **{h}.** {b}" for h, b in PILLARS]
    L += ["", "## 3. How it works", "", "![HeatWise AI workflow at a glance](diagrams/HeatWise_workflow_at_a_glance.png)", "", HOW_CAPTION, "",
          "## 4. Technology", "", TECH, "", "## 5. Results (real runs on synthetic data)", ""]
    L += [f"- **{a}** {b}" for a, b in TILES]
    L += ["", "| Case | Original | Optimised | Change | Status | Tasks moved |", "|---|---|---|---|---|---|"]
    L += ["| " + " | ".join(r) + " |" for r in EVAL_ROWS]
    L += [""] + [f"- {t}" for t in EVAL_NOTE] + ["", "## 6. Responsible AI and data", "", RESPONSIBLE, "", "## 7. Limitations", ""]
    L += [f"- {t}" for t in LIMITS] + ["", "## 8. Future scope (FUTURE WORK — not built)", ""] + [f"- {t}" for t in FUTURE]
    L += ["", "*Generated by `scripts/build_summary.py` from `deliverables/evaluation_results.json`; no figure is typed by hand.*", ""]
    return "\n".join(L)


# ---------------------------------------------------------------------------------- html
def html_doc(fs: float, img_w: int) -> str:
    def lis(items):
        return "<ul>" + "".join(f"<li>{inline(t)}</li>" for t in items) + "</ul>"

    rows = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in EVAL_ROWS)
    tiles = "".join(f"<div class='tile'><div class='big'>{inline(a)}</div><div class='small'>{inline(b)}</div></div>" for a, b in TILES)
    pillars = "".join(f"<div class='pill'><h3>{inline(h)}</h3><p>{inline(b)}</p></div>" for h, b in PILLARS)
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>HeatWise AI — Project Summary</title><style>
body{{font-family:'Segoe UI',Calibri,Arial,sans-serif;color:#102A43;font-size:{fs}pt;line-height:1.33;margin:0}}
h1{{font-size:{fs + 10}pt;margin:0;color:#102A43}} .tag{{font-size:{fs + 2}pt;color:#0B7A70;font-weight:600;margin:1px 0}}
.sub{{color:#4A5E73;font-size:{fs}pt;margin-bottom:4px}}
.banner{{background:#FEF3E2;border-left:4px solid #F59E32;padding:3px 8px;margin:4px 0;font-size:{fs - 0.6}pt}}
.meta{{font-size:{fs - 0.6}pt;color:#4A5E73;margin-bottom:2px}}
.lead{{background:#E8F6F4;border-left:4px solid #0E9488;padding:5px 9px;margin:5px 0;font-size:{fs + 0.4}pt}}
h2{{font-size:{fs + 1.6}pt;color:#0B7A70;border-bottom:1.5px solid #D6DEE8;margin:7px 0 2px 0;padding-bottom:1px}}
h3{{font-size:{fs + 0.5}pt;margin:0 0 1px 0;color:#102A43}}
p{{margin:2px 0}} ul{{margin:2px 0 2px 15px;padding:0}} li{{margin:1px 0}}
.pills{{display:flex;gap:7px}} .pill{{flex:1;border:1px solid #D6DEE8;border-top:3px solid #0E9488;border-radius:4px;padding:4px 7px}}
.pill:nth-child(2){{border-top-color:#F59E32}} .pill p{{font-size:{fs - 0.5}pt}}
.fig{{text-align:center;margin:3px 0 1px 0}} .fig img{{width:{img_w}px;border:1px solid #D6DEE8;border-radius:4px}}
.cap{{font-size:{fs - 0.8}pt;color:#4A5E73}}
.tiles{{display:flex;gap:7px;margin:3px 0}} .tile{{flex:1;background:#102A43;color:#fff;border-radius:5px;padding:4px 8px}}
.big{{font-size:{fs + 6}pt;font-weight:700;color:#FFC375}} .small{{font-size:{fs - 1}pt;color:#DCE6F0;line-height:1.25}}
table{{border-collapse:collapse;width:100%;font-size:{fs - 1}pt;margin:3px 0}}
th{{background:#102A43;color:#fff;text-align:left;padding:2px 5px}} td{{border-bottom:1px solid #D6DEE8;padding:1.5px 5px}}
td:nth-child(n+2){{white-space:nowrap}} code{{font-size:{fs - 1}pt;background:#EDF1F6;padding:0 2px}}
.two{{display:flex;gap:14px}} .two>div{{flex:1}} .fw{{font-size:{fs - 1.5}pt;background:#FEF3E2;border:1px solid #F59E32;border-radius:3px;padding:0 4px;color:#5A3300}}
.pb{{break-before:page}}
</style></head><body><h1>HeatWise AI — Project Summary</h1>
<div class="tag">{TAGLINE}</div>
<div class="sub">MMC Upstart 2026 Catalyst · AI with Purpose · Focus area 04: Industry 4.0 and Future of Work</div>
<div class="banner">{inline(HEAD[0])}</div><div class="meta">{inline(HEAD[1])}</div>
<h2>HeatWise AI in 30 seconds</h2><div class="lead">{inline(IN_30S)}</div>
<h2>1. The problem and the user</h2><p>{inline(PROBLEM)}</p>
<h2>2. Our solution: optimise, verify, explain</h2><div class="pills">{pillars}</div>
<h2>3. How it works</h2><div class="fig"><img src="{data_uri()}" alt="HeatWise AI workflow at a glance"></div><div class="cap">{inline(HOW_CAPTION)}</div>
<div class="pb"></div>
<h2>4. Technology</h2><p>{inline(TECH)}</p>
<h2>5. Results (real runs on synthetic data)</h2><div class="tiles">{tiles}</div>
<table><tr><th>Case</th><th>Original</th><th>Optimised</th><th>Change</th><th>Status</th><th>Moved</th></tr>{rows}</table>{lis(EVAL_NOTE)}
<h2>6. Responsible AI and data</h2><p>{inline(RESPONSIBLE)}</p>
<div class="two"><div><h2>7. Limitations</h2>{lis(LIMITS)}</div>
<div><h2>8. Future scope <span class="fw">FUTURE WORK — not built</span></h2>{lis(FUTURE)}</div></div></body></html>"""


def main() -> None:
    (OUT / "project_summary.md").write_text(md(), encoding="utf-8")
    pages = None
    for fs, w in ((9.2, 720), (9.2, 680), (9.0, 640), (8.8, 600), (8.6, 560), (8.4, 520)):
        pages = render_pdf(html_doc(fs, w), OUT / "project_summary.pdf")
        if pages <= 2:
            print(f"wrote project_summary.md and project_summary.pdf ({pages} page(s), {fs} pt)")
            return
    raise SystemExit(f"project_summary.pdf exceeds 2 pages (last: {pages}); shorten the content")


if __name__ == "__main__":
    main()
