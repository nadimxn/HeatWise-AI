"""Generate deliverables/submission_checklist.md and deliverables/backup_demo_script.md from the REAL results.

    python scripts/build_submission_docs.py

Numbers come from deliverables/evaluation_results.json and deliverables/ui_verification_report.md. Nothing about the organisers'
deadline, portal or required formats is assumed: those are listed as items to CONFIRM.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "deliverables"
LABEL = "SYNTHETIC DATA — NOT MMC DATA"
DISC = "Simulation only; site-specific WBGT measurements and qualified EHS review required before operational use."
SYN_REAL = ("All results in this project are computed on synthetic, hypothetical inputs. They are not real occupational safety "
            "or health outcomes and do not predict any.")

R = json.loads((OUT / "evaluation_results.json").read_text(encoding="utf-8"))
ROWS = {r["case"]: r for r in R["results"]}
ENV, TESTS = R["environment"], R["tests"]
_m = re.search(r"\*\*(\d+) of (\d+) checks passed", (OUT / "ui_verification_report.md").read_text(encoding="utf-8"))
UI = f"{_m.group(1)} of {_m.group(2)}" if _m else "NOT EXECUTED"
SC, FX = ROWS["Showcase: original conditions"], ROWS["Four-slot fixture (spec check)"]
WB, LOCK = ROWS["Judge challenge: S4 WBGT set to 35.0"], ROWS["Judge challenge: T04 locked at S1 (rule-denied)"]
MID, CREWC = ROWS["Showcase: midday WBGT +2.0 (S4,S5)"], ROWS["Showcase: CREW-C unavailable"]
INF = ROWS["Showcase: no 'lifting' skill (infeasible demo)"]
f1 = lambda v: "n/a" if v is None else f"{v:.1f}"  # noqa: E731


def checklist() -> str:
    return f"""# Submission checklist

> **{LABEL}.** {DISC}
> {SYN_REAL}

Legend: [x] done and verified in this build · [ ] you (the team) must do or confirm. Team name, members, presenter and the submission date are filled in from the team. Signatures, the ChatGPT details and
the team code licence are intentionally **placeholders** (`[FILL IN]`) until the team supplies them.

## 0. Organiser confirmations REQUIRED (nothing below is assumed)
The event date (5 Nov 2026, Convocation Hall, AIU) is **not** the submission deadline.

| Item | What the organiser documents say | Status |
|---|---|---|
| **Submission deadline** | "Date, venue and registration details to be announced" (guidelines PDF); not stated anywhere else | **CONFIRM with organisers** |
| **Submission portal / email / link** | Not stated | **CONFIRM with organisers** |
| Presentation format | "Any format: PowerPoint, PDF, video, website or any creative format" — we provide PPTX and PDF | confirm acceptable |
| Project summary and declaration format | Not specified (a short summary and a one-page declaration form are required) — we provide PDF and Markdown | **CONFIRM** (must the declaration use an organiser template?) |
| File size limits / naming rules | Not stated | **CONFIRM** |
| How the working solution is delivered | "A prototype … ready to demonstrate"; ZIP versus repository link not stated; rule 07 asks for a shared repository with commit history | **CONFIRM**; the local Git repository has no remote configured |
| Pitch length | Guidelines: 10-minute presentation. Itinerary: 20 minutes per group including judges' Q&A | confirm |
| Equipment on the day (power, projector, internet) | Not stated; the app runs fully offline | confirm |

## 1. Deliverables prepared and verified in this build
| Deliverable | File | Status |
|---|---|---|
| Final presentation (11 timed pitch slides + 6 appendix diagram slides, speaker notes) | `deliverables/presentation.pptx`, `deliverables/presentation.pdf` | [x] built from real results; team/presenter/date placeholders |
| Project summary (2 pages) | `deliverables/project_summary.pdf` (+ `.md`) | [x] generated from `evaluation_results.json` |
| AI and Data Declaration Form (1 page) | `deliverables/declaration_form.pdf` (+ `.md`) | [x] lists Claude Code, ChatGPT/OpenAI, Google OR-Tools, all libraries and data sources; placeholders kept |
| Submission checklist (this file) | `deliverables/submission_checklist.md` | [x] |
| Short backup demo script | `deliverables/backup_demo_script.md` | [x] |
| Full pitch script | `deliverables/demo_script.md` | [x] |
| Working solution | `app.py`, `src/`, `data/`, `assets/`, `scripts/`, `tests/` | [x] runs offline (`streamlit run app.py`) |
| Evaluation + evidence | `evaluation_report.md`, `demo_results.csv`, `ui_*_report.md`, `submission_readiness_report.md`, `references.md`, `screenshots/` | [x] generated from real runs |
| Licence inventory | `LICENSE_NOTICES.md` | [x] from installed package metadata |
| Clean submission directory + ZIP | `submission_package/` (git-ignored build output) | [x] see `submission_package/PACKAGE_VERIFICATION.md` |

## 2. Verified by real runs (numbers read from the result files)
- [x] Automated tests: `python -m pytest -q` → `{TESTS['summary_line']}` ({ENV['os']}, Python {ENV['python']}).
- [x] Real-browser checks (Edge, 6 viewport sizes incl. projector sizes): {UI} passed.
- [x] Evaluation: showcase {f1(SC['baseline_score_units'])} → {f1(SC['optimised_score_units'])} ({SC['pct_change']:+.1f}%, {SC['solver_status']}); fixture {f1(FX['baseline_score_units'])} → {f1(FX['optimised_score_units'])} (hand calculation + exhaustive search); infeasible cases return no schedule.
- [x] Package installed into a fresh virtual environment from `requirements*.txt` and its tests re-run from the extracted ZIP (details in `submission_package/PACKAGE_VERIFICATION.md`, which is generated outside the ZIP).
- [x] No secrets, virtual environments, Git internals or caches in the package (automated scan; see the verification file).
- [x] Git repository already exists (branch `main`, clean working tree, several commits, tags `pre-redesign` and `pre-dark-theme`). **Do not run `git init` again.**
- [x] DOSH 2016 and NIOSH 2016-106: identity checked against the official PDFs on 2026-10-28 and re-checked on 2026-10-29 (identical SHA-256); see `references.md`.

## 3. The team must complete before submitting
- [ ] Team name, members, presenter and submission date are filled in (Team Unicorn, 29-10-2026). Still to do: **signatures and the signing date** in the declaration, the demo driver on the live-demo slide notes, and each member's role if the organisers want roles.
- [ ] ChatGPT details in the declaration: exact model/plan, who used it, whether any ChatGPT-suggested wording or code was copied into a repository file, and where the conversation records are kept. Add any other AI tool (undeclared AI tools or data can cost up to 10 points).
- [ ] Read the **bodies** of the DOSH 2016 guideline and the NIOSH 2016-106 document yourselves before citing or relying on any content: only identity and front matter were verified (**UNVERIFIED — CHECK BEFORE SUBMISSION** for the rest).
- [ ] Decide whether a **shared remote** is required (rule 07). The local repository exists, no remote is configured and all commits are by one author; push to a team-hosted repository and add members' own commits if required.
- [ ] Choose a licence for the team's own code (`LICENSE_NOTICES.md`); re-check library licences before redistribution.
- [ ] Record the ~2-minute backup screen capture (none exists yet) and rehearse with every member presenting (`demo_script.md`, `backup_demo_script.md`).
- [ ] Every member can explain every part of the code (guideline 04).
- [ ] Run the app and the tests on the presentation machine (browser checks so far: Edge on one Windows 11 laptop only).
- [ ] Re-generate the documents if any input changes (see README, "Final submission package").

## 4. Safeguards that must stay in everything you submit
- [x] "{LABEL}" label and the notice "{DISC}"
- [x] "HUMAN REVIEW REQUIRED — NOT REVIEWED"; there is deliberately no approval control.
- [x] "{SYN_REAL}"
- [x] A lower score is a lower value of an experimental proxy, not ‘safer’; the tool is not a heat-illness predictor, work-authorisation tool or exposure-limit checker.
"""


def backup() -> str:
    return f"""# Backup demo script (about 3 minutes)

> **{LABEL}.** {DISC}

Use when the live app cannot run, the screen fails, or time is cut. Say the same qualifiers in every plan: *synthetic data, simulation
only, experimental proxy score, qualified human review required.* Presenter: **Moe Thuzar Win**.

## Plan A — live app (offline, nothing to download)
```
.venv\\Scripts\\python.exe -m streamlit run app.py
```
Open http://localhost:8501. If the port is busy add `--server.port 8502`. Follow the strip at the top: Choose scenario → Review tasks →
Optimise → Compare → Explain. Press **Optimise Schedule** (about 0.03 s). Expected on the bundled data:
**{f1(SC['baseline_score_units'])} → {f1(SC['optimised_score_units'])}** ({SC['pct_change']:+.1f}%), {int(SC['tasks_moved'])} of {int(SC['movable_tasks'])} movable tasks moved, status **{SC['solver_status']}**.
Say what the screen shows; if a number differs, trust the screen.

## Plan B — no app: the real captures
Open `screenshots/` (real captures of the running app) or slides 5–8 of the deck in this order:
1. `01_operations_overview.png` — scenario, journey strip, KPI cards (hypothetical WBGT, synthetic).
2. `03_scheduling_lab_before_after.png` — before/after plan, score {f1(SC['baseline_score_units'])} → {f1(SC['optimised_score_units'])}.
3. `04_explainability.png` — one task explained (original/proposed slot and WBGT, constraints, change in contribution).
4. `07_judge_challenge_wbgt.png` — S4 hypothetical WBGT set to 35.0 → re-solved {f1(SC['optimised_score_units'])} → {f1(WB['optimised_score_units'])}.
5. `08_judge_challenge_impossible_lock.png` — an impossible lock gives INFEASIBLE with the reason; nothing is relaxed.
Say: “These are captures of the running app, not a recording of live output.” (No screen recording exists yet — record one after the final run.)

## Plan C — evidence only
- Show `deliverables/evaluation_report.md` and `demo_results.csv` (generated by `scripts/run_evaluation.py`).
- If a terminal works: `python -m pytest -q` (about a minute) — last verified: `{TESTS['summary_line']}`.
- Show `deliverables/ui_verification_report.md`: {UI} real-browser checks passed.

## 30-second spoken fallback
“HeatWise AI re-plans outdoor tasks under hard constraints with Google OR-Tools CP-SAT, checks every plan with an independent validator and
explains each move. On synthetic data the experimental planning score falls from {f1(SC['baseline_score_units'])} to {f1(SC['optimised_score_units'])}; infeasible inputs give no
schedule and nothing is relaxed. It is a simulation: qualified EHS review and site measurements are required before any real use.”

## If asked
- *Is it safe or compliant?* No claim. Simulation only; the score is an experimental proxy on hypothetical WBGT; DOSH/NIOSH recommendations are not implemented.
- *Real data?* None. Synthetic (seed 2026); a pilot with anonymised data is FUTURE WORK.
- *Is it really optimising?* Yes: CP-SAT, cross-checked against exhaustive search and an independent validator; inputs changed live are re-solved, never cached.
- *Midday +2.0 °C?* {f1(MID['baseline_score_units'])} → {f1(MID['optimised_score_units'])}; with CREW-C unavailable the original plan is invalid (no % claimed) and the re-plan scores {f1(CREWC['optimised_score_units'])}; with the ‘lifting’ skill removed the result is {INF['solver_status']}.
- *Which AI tools?* Claude Code built the repository; ChatGPT/OpenAI was used for ideation and planning; see the declaration form.
"""


def main() -> None:
    (OUT / "submission_checklist.md").write_text(checklist(), encoding="utf-8")
    (OUT / "backup_demo_script.md").write_text(backup(), encoding="utf-8")
    print("wrote submission_checklist.md and backup_demo_script.md")


if __name__ == "__main__":
    main()
