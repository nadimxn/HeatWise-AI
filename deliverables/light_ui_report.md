# Light industrial UI redesign: change and test report

> **SYNTHETIC DATA — NOT MMC DATA.** Simulation only; site-specific WBGT measurements and qualified EHS review required before operational use.
> Branch `ui/light-industrial`, from the verified state tagged `pre-light-industrial` (dark console, main `de28ead`). Nothing here was deployed or published.

## What did NOT change (checked)
The optimiser (`src/optimizer.py`), the scoring formulas and weights (`src/planning_score.py`), the independent validator, the data schemas, the synthetic datasets, the explanation engine, exports and the existing tests were not edited. `git diff pre-light-industrial -- src/optimizer.py src/planning_score.py src/validator.py src/explanations.py src/export.py src/baseline.py src/scenarios.py src/schemas.py src/data_loader.py data/` is empty.

| Check | Result (actually executed) |
|---|---|
| All 11 evaluation scenarios recomputed with the new code (`scripts/run_evaluation.py`), compared with the committed results on 9 fields each (scores, % change, solver status, proven flags, moved tasks, variables, validator pass) | **0 differences**; trade-off curve identical |
| Showcase day through the new UI | 94.9 → 38.7 (−59.2 %), OPTIMAL, 8 of 8 moved, all hard-constraint checks PASS |
| `python -m pytest -q` | **317 passed** in 69 s (was 275 before: +14 sensor-adapter, +26 new-UI, +2 other; 10 older tests were updated, see below) |
| Real browser (Edge via Playwright, `scripts/verify_ui.py`) | **89 of 89 checks passed** (was 72): flows, the new theme, the IoT panel, a real WBGT cell edit, guided forms, schedule views, six viewport widths 390–1920 px, no console errors |

## What changed
**Look and feel.** Light industrial theme: soft-white page `#F6F8FB`, white cards, navy `#102A43` headings and sidebar, Industrial Teal `#0E9488`, amber warnings, red errors; light Plotly charts; subtle hover transitions only (disabled by `prefers-reduced-motion`). Subtitle: *Intelligent Work Scheduling for Heat-Exposed Industrial Operations*. No MMC logo; no imagery.

**Main workflow.** A strip above the tabs shows **Enter tasks → Set crew availability → Enter WBGT → Optimise schedule → Review results**, each with a real state derived from the validated inputs and the latest result (a WBGT error does not blame the task and crew steps).

**Tabs.** Operations Overview, **Task Planner**, **WBGT Input** (new), **AI Scheduling Lab**, Explainability & EHS Review.

**Task Planner.** Editable tables with dropdowns (workload, skill, earliest/deadline/original slot, movable). Guided forms: add a task, remove a task (and its rules), add / update / remove a crew with skill and slot lists and max tasks. Forms reject inconsistent input with clear messages and change nothing when rejected. Adding a task also adds visible allow-rules (missing rule = not allowed). Allow/deny rules, CSV upload and reset are under *Advanced*.

**WBGT Input.** `Time slot | Start | End | WBGT (°C)` table. Unchanged values keep their original text and `synthetic` origin; values you type or change are labelled `user-entered` and shown as *Mixed sources / User-entered WBGT; provenance not independently verified* (never "verified measurement"). Missing, non-numeric and non-finite values are rejected by the existing validator; out-of-range values raise the existing typo-guard warning. Pure merge logic: `src/wbgt_input.py`.

**Schedule.** One primary button **Generate Optimised Schedule** with a real spinner (no fake progress). The **Proposed schedule** table (task, name, assigned crew, scheduled time, workload, moved, status) is shown first; **Schedule views** (Current / Proposed / Compare Both); the experimental planning score is a secondary summary labelled *not a verified safety improvement*. Judge challenge and scenario testing are kept in an *Advanced* expander; heat-vs-workload, trade-off, staffing and the C1–C8 verification are in *More analysis*. Results stay hidden as stale after any input change.

**Optional IoT panel (Settings → Environmental data source).** Default *Manual WBGT Input*; the alternative *IoT WBGT Sensor — Not Connected* changes nothing. The panel shows selected and active source, connection status (**Not connected**), device identifier (none configured), last update (no device data received), provenance, units, instructions, the message *No IoT device connected. Manual WBGT input is active.*, and a disabled connect button. `src/sensor_adapter.py` defines the adapter interface and a `NoDeviceAdapter`, and helpers that only *propose* device values (same validator as manual data, labelled with device id and device timestamp, applied only to a copy and only when accepted). **No device support, no network or hardware code, no simulated readings.** See `docs/IOT_INTEGRATION.md`.

## Existing tests that were updated (intent kept)
`tests/test_ui_theme.py` (dark palette tokens → light palette, contrast pairs re-derived), `tests/test_polish.py` (the five-step titles), `tests/test_diagrams.py` (button label). `scripts/verify_ui.py` was updated for the new layout; its compact-header limits changed from 150/228 px to 190/270 px because of the requested subtitle (measured: 170/249 px at 1280×720).

## Changed files
`app.py`, `assets/heatwise.css`, `.streamlit/config.toml`, `src/ui_components.py`, `src/visualisations.py` (colours and one optional title argument only; no data or logic), **new** `src/sensor_adapter.py`, `src/wbgt_input.py`, `docs/IOT_INTEGRATION.md`, `tests/test_light_ui.py`, `tests/test_sensor_adapter.py`; updated `tests/test_ui_theme.py`, `tests/test_polish.py`, `tests/test_diagrams.py`, `scripts/verify_ui.py`, `scripts/capture_*.py` (button label only), `README.md`, `deliverables/ui_verification_report.md`, regenerated `screenshots/responsive/*` and `screenshots/09_presentation_mode_lab.png`.

## Start locally (Windows, offline)
```
.venv\Scripts\python.exe -m streamlit run app.py
```
Open http://localhost:8501. No internet, account or hardware is needed.

## Limits and honest notes
* **IoT:** nothing was tested with real hardware and none is claimed. Only the "not connected" state exists.
* **WBGT values** are user-entered or synthetic; the app never labels them as verified site measurements.
* The submitted documents are **not** updated: the deck, project summary, narrated video, declaration and ZIP still show the previous dark UI and the old step names and counts (275 tests, 72/72 browser checks), and `submission_readiness_report.md` refers to that state. `scripts/capture_screenshots.py`, `capture_deck_assets.py` and `capture_diagram_assets.py` only had their button label changed; their sub-tab clicks need updating before they can regenerate deck and diagram images.
* The data tables are canvas-drawn by Streamlit, so their column headers are asserted in unit tests (`tests/test_light_ui.py`), not by reading page text.
* Not merged into `main`.
