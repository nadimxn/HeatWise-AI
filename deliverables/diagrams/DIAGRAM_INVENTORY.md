# Diagram inventory — HeatWise AI

> SYNTHETIC DATA — NOT MMC DATA. Simulation only; site-specific WBGT measurements and qualified EHS review required before operational use.

All diagrams describe the **implemented** prototype: local CSV files, Python modules in `src/`, Google OR-Tools CP-SAT, a Streamlit dashboard.
There is no database, API server, cloud service, IoT device or machine-learning model, and none is drawn as working functionality.

Every PNG is 3840×2160 (rendered from the SVG with Microsoft Edge); SVGs are self-contained 1920×1080 vector files.
Regenerate with `python scripts/capture_diagram_assets.py` (real screenshots of the running app) and `python scripts/build_diagram_images.py`.
The generator measures every text with the Segoe UI font and stops on any overflow, overlap or title/label collision; `tests/test_diagrams.py` checks
field names, module names, solver statuses and numbers against the code and `evaluation_results.json`.

## A. New slide-ready diagrams (this folder)

| # | Diagram | Purpose | Editable source | Exported images | Deck slide | Verification |
|---|---|---|---|---|---|---|
| 01 | End-to-end workflow | 20-second view for non-technical judges: input → validation → AI optimisation → independent verification → results & explainability | `scripts/build_diagram_images.py` (`d_workflow`) → `01_end_to_end_workflow.svg` | `01_end_to_end_workflow.svg`, `01_end_to_end_workflow.png` | none: same five stages are the native diagram on **slide 4** (labels aligned, no duplicate) | rendered and inspected; stage names match slide 4 and `src/` |
| 02 | System architecture | UI tabs, input files, processing modules, outputs and data flow | `…` (`d_architecture`) → `02_system_architecture.svg` | `02_system_architecture.svg`, `02_system_architecture.png` | **12** (Appendix A1) | module names checked against `src/` by test; states that no database, API or cloud exists |
| 03 | Logical data model (ER) | Fields and logical references of the four CSV files, plus the schedule rows the optimiser produces | `03_logical_data_model.mmd` (Mermaid ER) and `…` (`d_data_model`) | `03_logical_data_model.svg`, `03_logical_data_model.png` | **17** (Appendix A6) | field names read from `src/schemas.py`; each reference checked against `validator.validate_tables`; labelled "not a database" |
| 04 | CP-SAT optimisation flow | Variables, constraints, objective, pass 1, status branches, pass 2, independent check | `…` (`d_cpsat`) → `04_cpsat_optimisation_flow.svg` | `04_cpsat_optimisation_flow.svg`, `04_cpsat_optimisation_flow.png` | **13** (Appendix A2) | statuses and the `(n+1)·moves + crew_changes` tie-break read from `src/optimizer.py`; FEASIBLE is never shown as OPTIMAL |
| 05 | User journey | Eight steps a planning coordinator takes, each with a real screenshot | `…` (`d_journey`) + `assets/journey_*.png` | `05_user_journey.svg`, `05_user_journey.png` | **16** (Appendix A5) | every step exists in `app.py`; screenshots captured from the running app by `scripts/capture_diagram_assets.py` |
| 06 | Responsible AI safeguards | Seven implemented safeguards and what the tool does not do | `…` (`d_responsible`) → `06_responsible_ai_safeguards.svg` | `06_responsible_ai_safeguards.svg`, `06_responsible_ai_safeguards.png` | **14** (Appendix A3) | claims traced to `validator.py`, `optimizer.py`, `export.py`, `app.py` and the tests; no approve button exists |
| 07 | Before / after schedule | Original vs optimised Gantt charts, KPI strip, status, data origin | `…` (`d_before_after`) + `assets/ba_*.png` | `07_before_after_schedule.svg`, `07_before_after_schedule.png` | **15** (Appendix A4); the same result is on slides 3 and 6 | charts are unmodified captures from the running app; numbers (94.9 → 38.7, −59.2 %, OPTIMAL) equal `evaluation_results.json`; labelled a proxy change, not a safety result |

`…` = `scripts/build_diagram_images.py`.

## B. Diagrams and visuals that already existed (audit)

| Visual | Path | Technically correct | Matches latest code | Projector-readable | Decision | Where in the submission |
|---|---|---|---|---|---|---|
| Native workflow diagram (5 boxes + objective + 8 constraints) | `deliverables/presentation.pptx`, slide 4 | yes | yes | yes (large type) | **Reused; updated** — stage labels aligned to the standard five names so there is a single workflow diagram | slide 4 (pitch) |
| Gantt, "after" chart | `deliverables/deck_assets/deck_gantt_after.png` | yes (real capture) | yes | yes | reused | slide 3 |
| Overview + journey strip capture | `deliverables/deck_assets/deck_overview_journey.png` | yes | yes | yes | reused | slide 5 |
| Heat vs workload, trade-off, KPI, explanation T04, judge impact, infeasible lock, presentation hero captures | `deliverables/deck_assets/*.png` | yes (real captures) | yes | yes | reused | slides 3–8 (as placed by `scripts/build_presentation.py`) |
| Score by scenario bar chart | `deliverables/charts/score_by_scenario.png` | yes | yes | n/a (report figure) | reused | `evaluation_report.md` |
| `slide_lab_crop.png` | `deliverables/charts/` | — | — | — | not referenced anywhere (superseded by `deck_assets/`); left in place | none |
| Full-page screenshots of the app | `screenshots/*.png` | yes | yes | n/a | reused | source package, README |
| Workflow at a glance (draw.io page 1, exported image supplied by the team) | `deliverables/diagrams/HeatWise_workflow_at_a_glance.png` | yes; stage names match slide 4 and the code | yes | medium (small type; meant for print) | **Used in the Project Summary** (page 1). Its dashed grey IoT/gateway box is labelled FUTURE WORK, not built, with the caption saying so | `project_summary.pdf` / `.md` |
| Detailed editable diagram set, 7 pages (workflow, architecture, optimiser flowchart, activity swimlanes, judge-challenge sequence, data model, **future-work IoT**) | `deliverables/diagrams/HeatWise_AI_Diagrams.drawio` | yes, except that its page 7 is a clearly dashed FUTURE WORK concept | yes | medium (light theme, dense) | **kept as the editable draw.io set**; not used on slides. Page 7 is future work only and is **not** part of the slide-ready set | documentation / appendix source |
| Narrated walkthrough video (not a diagram) | `deliverables/video/HeatWise_AI_Walkthrough.mp4` (not committed) | n/a | yes | yes | separate deliverable | outside the package |

The README's ASCII architecture sketch was already accurate; it now points to these diagrams.

## C. Summary

* **Already existed and reused:** native workflow (slide 4), all app screenshots and captures, evaluation chart, draw.io set.
* **Updated:** slide 4 labels; the deck (now 17 slides = 11 timed pitch slides + 6 untimed appendix diagram slides); README; checklist and readiness report wording.
* **Newly created:** diagrams 01–07 (SVG + PNG), the Mermaid ER source, `scripts/build_diagram_images.py`, `scripts/capture_diagram_assets.py`, `tests/test_diagrams.py`, the journey and before/after screenshot set in `assets/`.
* **Deliberately not created:** an IoT or sensor diagram in the slide-ready set (no such device exists); a database schema (none exists).

## D. Limits of this verification

* Diagram content was checked against the source code and results by automated tests and by visual inspection of every rendered PNG and of the appendix slides in PowerPoint. It was not reviewed by the team or an external expert.
* `03_logical_data_model.mmd` is the editable source of the same model. Its syntax was checked by rendering it with Mermaid 10.9.1 in a browser (it rendered without errors); the SVG/PNG in this folder are generated by `build_diagram_images.py`, not by Mermaid, so their layout differs.
* User-journey screenshots are small by design; their text is not meant to be read on a projector.
