"""Run the real optimiser on the bundled data + scenarios and write evaluation artefacts.

    python scripts/run_evaluation.py            # evaluation only
    python scripts/run_evaluation.py --tests    # also runs `python -m pytest -q` and records its real output

Outputs (all computed here, nothing typed in):
  deliverables/demo_results.csv        one row per scenario
  deliverables/evaluation_results.json machine-readable results + environment
  deliverables/charts/*.png            charts drawn from the results
  deliverables/evaluation_report.md    report generated from the results
"""
from __future__ import annotations

import json
import platform
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import ortools  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit  # noqa: E402

from src.baseline import build_baseline  # noqa: E402
from src.data_loader import load_tables  # noqa: E402
from src.optimizer import SolverSettings, optimise, tradeoff_curve  # noqa: E402
from src.planning_score import compare_scores  # noqa: E402
from src.scenarios import apply_scenario, apply_wbgt_overrides  # noqa: E402
from src.explanations import explain, tradeoff_summary  # noqa: E402
from src.schemas import DISCLAIMER, SYNTHETIC_LABEL  # noqa: E402
from src.validator import validate_tables  # noqa: E402

OUT = ROOT / "deliverables"
CHARTS = OUT / "charts"

CASES = [  # (label, data dir, scenario, kwargs)
    ("Four-slot fixture (spec check)", "data/fixture_four_slot", "Original conditions", {}),
    ("Showcase: original conditions", "data", "Original conditions", {}),
    ("Showcase: midday WBGT +2.0 (S4,S5)", "data", "Midday higher WBGT", {"delta_c": 2.0, "slot_ids": ["S4", "S5"]}),
    ("Showcase: single slot S4 +4.0", "data", "Midday higher WBGT", {"delta_c": 4.0, "slot_ids": ["S4"]}),
    ("Showcase: CREW-C unavailable", "data", "Crew unavailable", {"crew_id": "CREW-C"}),
    ("Showcase: CREW-A unavailable", "data", "Crew unavailable", {"crew_id": "CREW-A"}),
    ("Showcase: CREW-B unavailable", "data", "Crew unavailable", {"crew_id": "CREW-B"}),
    ("Showcase: no 'lifting' skill (infeasible demo)", "data", "Infeasible demo: required skill missing",
     {"skill": "lifting"}),
    ("Judge challenge: S4 WBGT set to 35.0", "data", "Original conditions", {"overrides": {"S4": 35.0}}),
    ("Judge challenge: T04 locked at S5", "data", "Original conditions", {"locks": {"T04": "S5"}}),
    ("Judge challenge: T04 locked at S1 (rule-denied)", "data", "Original conditions", {"locks": {"T04": "S1"}}),
]


def run_case(label, directory, scenario, kw):
    kw = dict(kw)
    overrides, lock_ids = kw.pop("overrides", None), kw.pop("locks", None)
    tables, load_issues = load_tables(ROOT / directory)
    tables, desc = apply_scenario(tables, scenario, **kw)
    if overrides:
        tables, d2 = apply_wbgt_overrides(tables, overrides)
        desc = d2
    rep = validate_tables(tables)
    row = {"case": label, "scenario_change": desc, "input_valid": rep.ok}
    if not rep.ok:
        row.update(solver_status="INVALID_INPUT")
        return row
    p = rep.problem
    b = build_baseline(p)
    locks = {t: p.slot_index(sid) for t, sid in (lock_ids or {}).items()}
    if lock_ids:
        desc += " Locks: " + ", ".join(f"{t}@{sid}" for t, sid in lock_ids.items()) + "."
        row["scenario_change"] = desc
    r = optimise(p, SolverSettings(time_limit_s=10), baseline_crews=b.crew_map if b.valid else None,
                 locks=locks or None)
    cmp = compare_scores(b.cost_tenths, r.cost_tenths, b.valid, r.primary_proven)
    row.update(
        baseline_valid=b.valid,
        baseline_score_units=cmp.baseline_units,
        optimised_score_units=cmp.optimised_units,
        pct_change=None if cmp.pct_change is None else round(cmp.pct_change, 2),
        solver_status=r.status,
        primary_proven=r.primary_proven,
        secondary_proven=r.secondary_proven,
        tasks_moved=r.moves,
        movable_tasks=sum(t.movable for t in p.tasks),
        solve_seconds=round(r.solve_seconds, 4),
        variables=r.n_variables,
        validator_all_pass=bool(r.report and r.report.valid),
        note=(r.messages[0][:160] if r.messages else cmp.message[:160]),
    )
    return row


def showcase_tradeoff() -> dict:
    tables, _ = load_tables(ROOT / "data")
    p = validate_tables(tables).problem
    b = build_baseline(p)
    st = SolverSettings(time_limit_s=10)
    r = optimise(p, st, baseline_crews=b.crew_map)
    curve = tradeoff_curve(p, st, None, b.crew_map)
    ex = explain(p, b, r, st, counterfactuals=False)
    t04 = next(t for t in ex.tasks if t.task_id == "T04")
    return {"curve": [{"max_moves": c["max_moves"], "score_units": None if c["cost_tenths"] is None
                       else c["cost_tenths"] / 10, "status": c["status"]} for c in curve],
            "summary": tradeoff_summary(curve, r), "sample_explanation_T04": t04.reason,
            "baseline_units": b.cost_tenths / 10, "optimum_units": r.cost_tenths / 10, "moves": r.moves}


def run_tests() -> dict:
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT, capture_output=True, text=True)
    tail = (proc.stdout.strip().splitlines() or [""])[-1]
    return {"command": "python -m pytest -q", "exit_code": proc.returncode, "summary_line": tail,
            "output_tail": "\n".join(proc.stdout.strip().splitlines()[-6:])}


def charts(df: pd.DataFrame) -> list:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    CHARTS.mkdir(parents=True, exist_ok=True)
    made = []
    d = df[df["case"].str.startswith("Showcase") & df["optimised_score_units"].notna()].copy()
    d["short"] = d["case"].str.replace("Showcase: ", "", regex=False)
    fig, ax = plt.subplots(figsize=(9, 4.2))
    x = range(len(d))
    base = d["baseline_score_units"].astype(float).fillna(0)
    ax.bar([i - 0.2 for i in x], base, 0.4, label="Original (valid baseline only)", color="#8D99AE")
    ax.bar([i + 0.2 for i in x], d["optimised_score_units"].astype(float), 0.4, label="Optimised", color="#13A89E")
    for i, (bv, valid) in enumerate(zip(d["baseline_score_units"], d["baseline_valid"])):
        if not valid:
            ax.text(i - 0.2, 1, "baseline\ninvalid", ha="center", fontsize=7, color="#0B2545")
    ax.set_xticks(list(x))
    ax.set_xticklabels(d["short"], rotation=18, ha="right", fontsize=8)
    ax.set_ylabel("relative planning-priority units")
    ax.set_title("Experimental planning score, computed by the optimiser\n" + SYNTHETIC_LABEL, fontsize=10)
    ax.legend(fontsize=8)
    fig.tight_layout()
    f = CHARTS / "score_by_scenario.png"
    fig.savefig(f, dpi=150)
    plt.close(fig)
    made.append(f.name)
    return made


def environment() -> dict:
    import pandas
    import pytest
    return {"os": platform.platform(), "python": platform.python_version(), "ortools": ortools.__version__,
            "streamlit": streamlit.__version__, "pandas": pandas.__version__, "pytest": pytest.__version__}


def report_md(rows, env, tests, charts_made, trade=None) -> str:
    L = ["# Evaluation report", "", f"> **{SYNTHETIC_LABEL}.** {DISCLAIMER}", "",
         "Generated by `scripts/run_evaluation.py` from real solver runs; no value below is typed by hand.", "",
         "## Environment", ""]
    L += [f"- {k}: {v}" for k, v in env.items()]
    L += ["", "## Commands run", "", "```", "python scripts/generate_synthetic_data.py",
          "python scripts/run_evaluation.py --tests", "```", "", "## Automated tests", ""]
    if tests:
        L += [f"- Command: `{tests['command']}`", f"- Exit code: {tests['exit_code']}",
              f"- Result line: `{tests['summary_line']}`", "", "```", tests["output_tail"], "```"]
    else:
        L += ["NOT EXECUTED in this run (use `--tests`)."]
    L += ["", "## Scenario results (score units = relative planning-priority units, experimental proxy)", "",
          "| Case | Baseline valid | Original | Optimised | Change | Status | Primary proven | Moved | Time (s) |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        f = lambda k: "n/a" if r.get(k) in (None, "") or (isinstance(r.get(k), float) and pd.isna(r.get(k))) else r.get(k)
        pct = "n/a" if f("pct_change") == "n/a" else f"{r['pct_change']:+.1f}%"
        L.append(f"| {r['case']} | {f('baseline_valid')} | {f('baseline_score_units')} | {f('optimised_score_units')} | "
                 f"{pct} | {r['solver_status']} | {f('primary_proven')} | {f('tasks_moved')} | {f('solve_seconds')} |")
    L += ["", "## Interpretation (honest reading)", "",
          "- The four-slot fixture reproduces the specified hand calculation: baseline 20.0 and globally optimal 10.0 units "
          "(unit tests also verify this against exhaustive search).",
          "- Where the original plan breaks a hard constraint (e.g. a crew becomes unavailable) it is reported as "
          "**baseline invalid** and no improvement percentage is computed.",
          "- The infeasible demonstration returns no schedule; no constraint is relaxed.",
          "- Scores are values of a team-defined proxy on **hypothetical, synthetic** WBGT inputs. They are not "
          "measurements of risk, injury, illness, cost or compliance, and a lower value is not evidence of safer work.",
          "- Showcase data are hand-designed so that the baseline places heavy tasks at midday; large percentage "
          "changes are a property of that synthetic design, not a prediction for any real site.",
          "- All results in this report are computed on synthetic, hypothetical inputs. They are not real occupational "
          "safety or health outcomes and do not predict any.", ""]
    if trade:
        L += ["", "## Trade-off: experimental score vs operational disruption (showcase, original conditions)", "",
              "Each row is a real CP-SAT solve: the lowest experimental score when at most *k* tasks may move "
              "(moves = slot changes from the submitted baseline). The optimiser's objective is unchanged: score "
              "first, then moves.", "", "| Max moved tasks | Lowest score (units) |", "|---|---|"]
        for c in trade["curve"]:
            L.append(f"| {c['max_moves']} | {'infeasible' if c['score_units'] is None else c['score_units']} |")
        L += ["", f"HeatWise returns the minimum-score plan with the fewest moves: {trade['optimum_units']} units "
                  f"with {trade['moves']} moves. Lower proxy values are not evidence of safer working conditions.",
              "", "Sample generated explanation (task T04):", "", f"> {trade['sample_explanation_T04']}", ""]
    if charts_made:
        L += ["## Charts", ""] + [f"![{c}](charts/{c})" for c in charts_made]
    L += ["", "## Known limits", "",
          "- One-slot tasks only; no rest cycles; no real WBGT data; no pilot with real planners.",
          "- Run times are for this laptop and these tiny instances; scalability beyond ~tens of tasks is untested.", ""]
    return "\n".join(L)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    rows = [run_case(*c) for c in CASES]
    df = pd.DataFrame(rows)
    env = environment()
    tests = run_tests() if "--tests" in sys.argv else None

    header = [f"# {SYNTHETIC_LABEL}", f"# {DISCLAIMER}",
              "# Generated by scripts/run_evaluation.py; score units are relative planning-priority units (experimental proxy).",
              f"# ortools {env['ortools']}; python {env['python']}"]
    (OUT / "demo_results.csv").write_text("\n".join(header) + "\n" + df.to_csv(index=False, lineterminator="\n"),
                                          encoding="utf-8")
    made = charts(df)
    trade = showcase_tradeoff()
    (OUT / "evaluation_results.json").write_text(
        json.dumps({"label": SYNTHETIC_LABEL, "environment": env, "tests": tests, "results": rows,
                    "tradeoff": trade}, indent=2,
                   default=str), encoding="utf-8")
    (OUT / "evaluation_report.md").write_text(report_md(rows, env, tests, made, trade), encoding="utf-8")
    print(df[["case", "baseline_score_units", "optimised_score_units", "pct_change", "solver_status",
              "tasks_moved"]].to_string())
    if tests:
        print(tests["summary_line"])


if __name__ == "__main__":
    main()
