<div align="center">

# HeatWise AI

**An explainable heat-aware work planning system for industrial operations**

*Protect Workers. Plan Smarter. Explain Every Decision.*

![Python](https://img.shields.io/badge/python-3.12%2B-0E9488?style=flat-square)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-102A43?style=flat-square)
![OR-Tools](https://img.shields.io/badge/solver-OR%20Tools%20CP%20SAT-F59E32?style=flat-square)
![Data](https://img.shields.io/badge/data-synthetic%20only-4A5E73?style=flat-square)
![Licence](https://img.shields.io/badge/licence-MIT-15803D?style=flat-square)

</div>

![HeatWise AI operations overview](docs/images/overview.png)

> **SYNTHETIC DATA — NOT MMC DATA.**
> **Simulation only; site-specific WBGT measurements and qualified EHS review required before operational use.**
> HeatWise is a planning-research demonstrator. It is **not** a heat-illness predictor, a work-authorisation system or an
> exposure-limit compliance checker, and it never labels a schedule "safe", "approved" or "compliant".

Built for **MMC Upstart 2026 Catalyst: Igniting Future Innovation** (theme *AI with Purpose*, focus area 04 *Industry 4.0 and
Future of Work*), School of Computing & Informatics, AIU. The business case is a **fictional** outdoor port and industrial yard
planner; it is not an MMC deployment.

## Contents
[What it does](#what-it-does) · [Screenshots](#screenshots) · [Quick start](#quick-start) · [Project layout](#project-layout) ·
[Documentation](#documentation) · [Technical reference](#technical-reference) · [Licence](#licence)

## What it does
Outdoor industrial work is planned around deadlines, crews and rules. Heat is rarely part of that plan, replanning is manual
and decisions are hard to explain. HeatWise takes the day's tasks, crews and hourly WBGT values and:

1. **Plans.** Enter or edit tasks, crews and WBGT values in guided tables, with validation as you type.
2. **Optimises.** One button asks Google OR-Tools CP-SAT for a rule-following schedule that lowers an experimental heat
   and workload planning score, then moves as few tasks as possible.
3. **Verifies.** An independent pure-Python validator re-checks every schedule before it is shown.
4. **Explains.** Every moved task comes with its reasons, constraints, alternatives and a human review reminder.

The "AI" is constraint-based planning and optimisation. It is not machine learning and not a language model, and the app
needs no internet connection or account.

## Screenshots
| Task planner | AI Scheduling Lab |
|:-:|:-:|
| ![Task planner](docs/images/task-planner.png) | ![AI Scheduling Lab](docs/images/scheduling-lab.png) |
| **WBGT input** | **Explainability and review** |
| ![WBGT input](docs/images/wbgt-input.png) | ![Explainability](docs/images/explainability.png) |

## Quick start
```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run app.py
```
Then open http://localhost:8501. On macOS or Linux, run `source .venv/bin/activate` first and use `pip` and `python`
directly. To run the tests, install `requirements-dev.txt` instead and run `python -m pytest -q`.

## Project layout
```
app.py                 Streamlit application (five tabs)
src/                   optimiser, validator, scoring, explanations, export, UI helpers
assets/                stylesheets (light industrial theme, presentation mode)
data/                  synthetic CSV inputs and a small test fixture
tests/                 automated tests (optimiser, validator, interface, documents)
scripts/               data generation, evaluation, screenshots, document builders
docs/                  IoT integration notes and README images
deliverables/          diagrams, reports, evaluation results and the pitch deck
screenshots/           earlier interface captures
.streamlit/            theme and server settings
```

## Documentation
| Topic | Where |
|:-|:-|
| Technical diagrams (architecture, data model, solver flow) | `deliverables/diagrams/` |
| Evaluation results on synthetic data | `deliverables/evaluation_report.md` |
| Final pitch deck | `deliverables/HeatWise_AI_Final_10_Slide_Pitch.pdf` |
| Project summary | `deliverables/project_summary.md` |
| Optional environmental data source (not connected) | `docs/IOT_INTEGRATION.md` |
| Third-party licences | `LICENSE_NOTICES.md` |
| How to contribute | `CONTRIBUTING.md` |
| Release notes | `CHANGELOG.md` |

## Technical reference

## Problem and named user
A **shift / work-planning coordinator** sequences tasks across a few crews and hourly slots. Heat is rarely part of that
sequence, re-planning is manual, and decisions are hard to explain. HeatWise re-sequences tasks under hard constraints using a
transparent *hypothetical*-WBGT planning proxy, verifies the result independently, and explains each decision.

## What the "AI" is
**Constraint-based automated planning / optimisation with Google OR-Tools CP-SAT.** It is not machine learning, not a disease-risk
model and not an LLM. There is no runtime LLM, paid API, internet access or cloud account.

## Architecture (what actually runs)
```
data/*.csv  →  data_loader  →  validator.validate_tables  →  Problem
                                                               │
baseline.build_baseline  ←─────────────────────────────────────┤
                                                               ▼
optimizer.optimise   (CP-SAT pass 1: minimise score, pass 2: minimise moves)
                                                               ▼
validator.validate_schedule (independent, pure Python) + planning_score recompute
                                                               ▼
explanations (with counterfactual re-solves)  →  export (CSV / JSON)
                                                               ▼
app.py (Streamlit) + visualisations (Plotly)
```
| File | Role |
|:-|:-|
| `src/schemas.py` | dataclasses, constants (disclaimer, labels, weights) |
| `src/data_loader.py` | CSV reading; never raises to the UI |
| `src/validator.py` | table validation (all issues collected) and the **independent schedule validator** (C1–C8) |
| `src/planning_score.py` | experimental proxy score; honest comparison wording |
| `src/optimizer.py` | CP-SAT model, two-pass lexicographic solve, infeasibility diagnostics, counterfactuals |
| `src/baseline.py` | original-plan validity + deterministic baseline crew derivation |
| `src/explanations.py`, `src/export.py` | reasons, assumptions, missing validations, CSV/JSON |
| `src/scenarios.py` | scenario transformations (real data edits, then re-solve) |
| `src/visualisations.py` | Plotly figures |

## Technical diagrams
Slide-ready diagrams (architecture, data model, CP-SAT flow, user journey, responsible-AI safeguards, before/after schedule, workflow) are in `deliverables/diagrams/` as SVG and 3840x2160 PNG, with the editable Mermaid ER source (`03_logical_data_model.mmd`) and an editable draw.io set (`HeatWise_AI_Diagrams.drawio`). `DIAGRAM_INVENTORY.md` lists each diagram, its source, where it appears in the deck (appendix slides 12-17) and how it was verified. Regenerate with `python scripts/capture_diagram_assets.py` then `python scripts/build_diagram_images.py` (needs the dev requirements; Edge or Chrome).


## Algorithm
Decision variable `x[j,s,c]=1` if task *j* is in slot *s* with crew *c*. Hard constraints: (1) each task exactly once; (2) at most one
task per crew per slot; (3) crew available and skilled; (4) earliest/deadline window; (5) fixed tasks stay at baseline; (6) only
explicitly allowed task-slot pairs (a missing pair means *not* allowed); (7) crew `max_tasks`; (8) one-slot horizon, no phantom
allocations. Constraints are **never relaxed**.

Experimental proxy (no clinical meaning): `PrimaryCost = Σ workload_weight × relative_wbgt_tenths(slot)` with weights Light 1,
Moderate 2, Heavy 4 (team-selected, *not* official factors) and `relative_wbgt_tenths = round(10·WBGT) − min`. Displayed as
`PrimaryCost/10` "relative planning-priority units".

Lexicographic optimisation: **pass 1** minimises `PrimaryCost`; if proven OPTIMAL, **pass 2** fixes the cost at the optimum and
minimises the number of moved tasks (ties broken by fewest crew changes, encoded exactly as `(n+1)·moves + crew_changes`). If
pass 1 is only FEASIBLE at the time limit, the validated candidate is labelled *best found; optimality not proven* and pass 2 is
skipped. INFEASIBLE / MODEL_INVALID / UNKNOWN produce no schedule. Every schedule is re-checked by the pure-Python validator and its cost
recomputed independently before display; a disagreement withholds the result.

### Judge challenge and trade-off (added in the improvement pass)
- **Judge challenge:** a WBGT override is applied to the data table; a *lock* pins a task to a slot as an extra hard constraint (enforced in both CP-SAT passes and re-checked by the validator as **C9**). An impossible lock returns INFEASIBLE with the reason; if locks cause the conflict, a diagnostic says so. The result is compared with a real re-solve of the same scenario without the challenge. A WBGT change alters the inputs, so those two scores are not a before/after improvement.
- **Trade-off curve:** for k = 0, 1, 2, … a separate CP-SAT solve gives the lowest experimental score when at most k tasks may move (moves = slot changes from the submitted baseline). It explains the trade-off between the proxy score and operational disruption; **the objective is unchanged** (score first, then moves, never trading score for fewer moves). k = 0 reproduces the original plan's score when the baseline is valid.

## Data (synthetic, reproducible)
`python scripts/generate_synthetic_data.py` writes the showcase scenario to `data/` (8 hourly slots, 10 tasks incl. 2 fixed, 3
fictitious crews) and a four-slot regression fixture to `data/fixture_four_slot/` (WBGT 26, 28, 30, 27). Seed 2026 controls
±0.3 °C jitter on the hypothetical WBGT profile. Crews use fictitious IDs; there are no names or personal data. Array fields use
semicolons (`S1;S2`); commas also parse.

## Install and run (Windows, Python 3.14.3 tested)
```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m streamlit run app.py
```
macOS/Linux: `source .venv/bin/activate` then the same pip/streamlit commands. Runtime-only: `pip install -r requirements.txt`.

Tests and evaluation:
```bash
python -m pytest -q
python scripts/generate_synthetic_data.py
python scripts/run_evaluation.py             # writes deliverables/demo_results.csv, evaluation_report.md, charts
python scripts/build_presentation.py         # rebuilds deliverables/presentation.pptx from the real results
python scripts/capture_screenshots.py        # optional: real screenshots (needs Edge/Chrome + playwright)
```

## Demo offline
Everything runs locally: `streamlit run app.py` then open http://localhost:8501. Bundled CSVs are the cached *inputs*; no outputs
are cached — every press of **Generate Optimised Schedule** recomputes. See `deliverables/demo_script.md`.

## Expected UI
The main workflow is shown on the Overview page: **Enter tasks → Set crew availability → Enter WBGT → Optimise schedule → Review results**. Each step shows its real state (Done / Next / Ready / Needs attention / Waiting).
1. **Operations Overview** – scenario picker (original / midday higher WBGT / crew unavailable / infeasible demo), KPIs, the WBGT chart, data provenance, and the original plan.
2. **Task Planner** – *Step 1 · Tasks* and *Step 2 · Crews and availability*: editable tables with dropdowns, plus small **Add a task**, **Remove a task**, **Add or edit a crew** and **Remove a crew** forms under each table (skills, available slots, max tasks) with clear validation messages. *Advanced* holds the allow/deny rules, CSV upload and reset; validation details and the original-plan check are below.
3. **WBGT Input** – a clear `Time slot | WBGT (°C)` table. Values you type are labelled **user-entered** (never a verified site measurement); untouched values keep their *synthetic* origin. The user-provided or synthetic WBGT is the only input; no weather API is used.
4. **AI Scheduling Lab** – one primary button, **Generate Optimised Schedule**. The result shows the **Proposed schedule** (task, crew, time, workload, moved?, status) first, then **Schedule views** (Current / Proposed / Compare Both Gantt charts) and a secondary *experimental planning score* summary (not a verified safety improvement). *Advanced: Judge challenge and scenario testing* and *More analysis* (heat vs workload, score-vs-disruption trade-off, staffing, C1–C8 verification) are collapsed.
5. **Explainability & EHS Review** – per task: original and proposed slot and WBGT, workload, eligible crews, constraints and score contribution (all generated from the computed schedule), counterfactual alternatives, assumptions, missing validations, CSV/JSON export, *HUMAN REVIEW REQUIRED — NOT REVIEWED*.

Edits, scenario changes and solver-setting changes mark the previous result **stale** (hidden) until you press the button again.

### Optional IoT WBGT sensor (future work, not connected)
**Settings → Environmental data source** offers *Manual WBGT Input* (the default; needs no hardware) and *IoT WBGT Sensor — Not Connected*. No device support is implemented, so the panel always shows *No IoT device connected. Manual WBGT input is active.*, no device identifier, no update time, and a disabled connect button. `src/sensor_adapter.py` provides a small adapter interface and helpers that could later *propose* validated, clearly labelled device values; they never overwrite user entries silently. Nothing was tested with real hardware. See `docs/IOT_INTEGRATION.md`.

## UI and design system
`assets/heatwise.css` (design tokens, components, responsive rules), `assets/presentation.css` (optional presentation mode, toggled in the sidebar), `src/ui_components.py` (escaped HTML builders, status badges, contrast helper), `src/wbgt_input.py` (pure WBGT-table merge rules) and `.streamlit/config.toml` (theme). Theme: a quiet white look (Streamlit base theme `light`; plain `#FFFFFF` page, navy `#102A43` text, few boxes, and a settings sidebar that stays closed until you open it with the arrow at the top left) with Industrial Teal `#0E9488` and Safety Amber `#F59E32` accents; motion is limited to short transitions and disabled by `prefers-reduced-motion`. The previous dark console theme is kept in Git as tag `pre-light-industrial`. Solver statuses use distinct labels and shapes (OPTIMAL, FEASIBLE, INFEASIBLE, UNKNOWN) so colour is never the only cue. The optimiser, scoring formulas, validators and datasets are unchanged by the redesign.

Run locally (Windows, offline): `.venv\Scripts\python.exe -m streamlit run app.py`, then open http://localhost:8501. **Presentation mode** (settings sidebar, opened with the arrow at the top left) enlarges type and shows the optimisation result as a large panel at the top of the AI Scheduling Lab.

Verify the UI in a real browser (needs `playwright` and Edge/Chrome):
```bash
python scripts/verify_ui.py          # flows + viewport widths, writes deliverables/ui_verification_report.md
```
Note: `scripts/capture_screenshots.py`, `capture_deck_assets.py` and `capture_diagram_assets.py` still describe the earlier layout (their sub-tab clicks need updating); the submitted deck, summary and video show the previous dark UI.

## Final submission package
All submission documents are generated from the computed results (nothing is typed in by hand). If an input changes, regenerate in this
order and commit, then build the package from the committed state:
```bash
python scripts/run_evaluation.py                # evaluation_results.json, evaluation_report.md, demo_results.csv, charts
python scripts/verify_ui.py                     # real-browser checks -> ui_verification_report.md (needs playwright + Edge/Chrome)
python scripts/capture_deck_assets.py           # element screenshots for the deck
python scripts/build_presentation.py            # presentation.pptx (then export to presentation.pdf with PowerPoint)
python scripts/build_summary.py                 # project_summary.md + project_summary.pdf
python scripts/build_declaration.py             # declaration_form.md + declaration_form.pdf
python scripts/build_license_inventory.py       # LICENSE_NOTICES.md from installed package metadata
python scripts/build_submission_docs.py         # submission_checklist.md + backup_demo_script.md
python scripts/build_submission_package.py      # submission_package/ and the ZIP (tracked files only; secrets scan; SHA-256 manifest)
```
Team Unicorn (BCS & BDS; leader S M NADIM MAHMUD; presenter Moe Thuzar Win; submission date 29-10-2026). Signatures and some declaration details are `[FILL IN]` placeholders. The submission deadline, portal and
file formats are **not** known and must be confirmed with the organisers (see `deliverables/submission_checklist.md`).

## Limitations
- One-slot tasks only (other durations are rejected). No rest cycles, acclimatisation or cumulative exposure.
- WBGT values are hypothetical; the proxy and weights are unvalidated and have no clinical meaning; a lower score is **not** evidence of safer work.
- Showcase percentages stem from a hand-designed baseline that puts heavy tasks at midday; they are not predictions for a real site.
- Tested only on tiny instances on one machine (Windows 11, Python 3.14.3); no scalability, security or usability study; no pilot.
- DOSH / NIOSH guidance is **not** implemented; only the identity of the two documents was verified (see `deliverables/references.md`).
- All results in this project are computed on synthetic, hypothetical inputs. They are not real occupational safety or health outcomes and do not predict any.

## Troubleshooting
- *Blank page for a few seconds*: Streamlit is starting; refresh.
- *"Cannot optimise"*: fix the listed validation errors in Task Planner (nothing is auto-repaired).
- *INFEASIBLE*: read the diagnostics; restore a crew/skill/window or lift a rule yourself and re-run.
- *Sample data missing*: `python scripts/generate_synthetic_data.py`.
- *Port in use*: set `port = 8502` under `[server]` in `.streamlit/config.toml`, then start the app again.

## Authorship and acknowledgements
Team: **Team Unicorn** (leader S M NADIM MAHMUD; members Moe Thuzar Win, Hnin Shwe Yee Htun). Responsibilities as stated by the team: the leader, project concept and system build-up (directing the AI-assisted build); the 2nd member, slide idea and presenting; the 3rd member, took part in the team meetings. Developed with AI assistance: Claude Code (Claude Sonnet 5.5) created and executed the repository files; ChatGPT (OpenAI) was
used by the team for ideation, planning, technical consultation, prompt development and review, and did not create or execute
repository files; see `deliverables/declaration_form.md`. Libraries and licences: `LICENSE_NOTICES.md`. Licence for the project's own code: MIT (see `LICENSE`).

## Licence
The project's own code is released under the MIT licence (see `LICENSE`). Third-party libraries keep their own
licences, listed in `LICENSE_NOTICES.md`.
