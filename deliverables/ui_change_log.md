# UI change log — premium redesign + dark console theme

> **SYNTHETIC DATA — NOT MMC DATA.** Simulation only; site-specific WBGT measurements and qualified EHS review required before operational use.

Scope: presentation layer only. The optimiser, scoring formulas, constraints, validator, explanations logic and the
synthetic datasets are **unchanged** (evaluation numbers are identical before and after: see `ui_test_report.md`).

## Design system
- **Palette:** Midnight Navy `#102A43`, Industrial Teal `#0E9488`, Soft Off-White `#F4F7FB`, Safety Amber `#F59E32`, muted red `#B3372F`, accessible green `#176B3E`. Where white text sits on teal the darker `#0B7A70` is used (plain teal is only 3.7:1; the dark shade is 5.2:1). Amber is used as a fill/border; amber *text* uses `#8A4B00`.
- **Maintainable styling:** `assets/heatwise.css` (design tokens, components, responsive rules, focus/hover states) and `assets/presentation.css`; HTML builders in `src/ui_components.py` (all dynamic text HTML-escaped); Streamlit theme in `.streamlit/config.toml`.
- **Safe CSS rules (tested):** no auto-generated class names, no `font-family` overrides (this broke Streamlit's icon font in the previous version), no external fonts or requests. Typography is Streamlit's bundled sans-serif.
- Plotly charts share the palette, readable label colours per workload fill (contrast-tested) and a common config (no logo, hover-only mode bar, alt text on every chart).

## Application shell
- New header with logo mark, tagline and three persistent pills: *SYNTHETIC DATA — NOT MMC DATA*, *SIMULATION ONLY*, *HUMAN REVIEW REQUIRED*; sticky simulation-only notice.
- Sidebar reorganised: Workspace (dataset + reset), Solver settings (collapsed), Display (presentation mode), About, Responsible use. Opens collapsed on phone-width screens (it previously covered the page).
- Same four tabs and the same widget keys/labels.

## Operations Overview
Scenario picker card; contextual KPI cards (slots with time range, tasks movable/fixed, crews with capacity, original-plan VALID/INVALID with score); a clearly labelled **hypothetical WBGT** panel ("not a weather forecast and not a site measurement") with coolest/hottest/spread chips; provenance, human-review and how-to cards; original-plan Gantt.

## Task Planner
Input-status cards (valid/errors/warnings) at the top; dataset card with source, reset and upload sections; field guide for workload, skills, windows and deadlines; editable tables with friendly column labels and per-column help; validation list; explicit "add allow-rows" helper (never automatic). User data is never altered silently (tested).

## AI Scheduling Lab
Run panel with primary action; solver-status badge **and** native alert per status (OPTIMAL green, FEASIBLE amber, INFEASIBLE red, UNKNOWN grey/info; each with a different label and shape, so colour is never the only cue); two rows of KPI metrics (key comparison first); judge-challenge impact; **task-movement chips** (colour = change in that task's proxy contribution only); results split into sub-tabs: *Before / after schedule* (original slot shown as a dotted outline in the AFTER chart), *Heat vs workload*, *Score & trade-off*, *Staffing & verification*.

## Explainability & EHS Review
Review banner, status, move/keep/fixed chips, contribution chart, a task filter, and redesigned expandable cards: original vs proposed assignment with hypothetical WBGT, workload category and priority, eligible crews, constraint chips, calculated proxy-contribution change, counterfactual alternatives, and a per-task "requires EHS review; not an approval for work" notice.

## Interaction polish
Hover/focus states (3 px focus ring), tooltips on controls, empty states, spinner while the real solver runs (no fake progress), stale-result detection and session state preserved, reduced-motion support, responsive rules at 900 px and 560 px.

## Presentation mode (optional toggle)
Larger KPI and chart typography, reduced sidebar, solver-details hidden, persistent SIMULATION ONLY chip. Numbers are identical (tested).

## Bugs found and fixed during the redesign verification
Sidebar overlay covering the page on phones; KPI truncation at tablet width (metrics now 2 rows of 3); heat-vs-workload legend overlapping tick labels; tooltip captured in screenshots; muddy olive WBGT gradient (now single-hue amber); status text colour contrast (green darkened from 4.43:1 to 5.8:1).

## Dark console theme (branch `ui/dark-console`)
Restyled to a dark industrial-console look inspired by a reference dashboard supplied by the team. Only the **visual language** was adopted: dark navy surface, brand block and status footer in the sidebar, KPI cards with icon tiles, uppercase panel titles, bordered panels, teal/amber accents.

Deliberately **not** copied from the reference (they would be fake in this project): live telemetry, alert feeds, "autonomous actions", user profile/notifications, asset-health imagery and predictive-maintenance figures. HeatWise remains a simulation on synthetic data.

- Streamlit base theme set to `dark` in `.streamlit/config.toml`, so native widgets, tables and the data editor match the page.
- New tokens in `assets/heatwise.css`; every chart (`src/visualisations.py`) uses the same surface/grid/ink colours, bright fills with dark ink labels.
- Contrast re-verified for all dark text/background pairs (lowest ratio 5.5:1) in `tests/test_ui_theme.py`; a new test ties the Streamlit theme, CSS tokens and chart colours to one palette.
- Small-screen fix: extra top padding so Streamlit's toolbar no longer overlaps the page title at 390 px.
- Functional behaviour and all numbers are unchanged (see `ui_test_report.md`).

## Final polish (branch `ui/final-polish`) — projector readability and journey
Measured in a real browser (Edge) at 1280x720; "before" values were measured on the previous commit.

- **Projector readability:** secondary text enlarged (captions 14 → 16 px, KPI notes 13.4 → 15.4 px, sidebar labels 11.5 → 13.4 px, chips 13.1 → 14.7 px, footer 13.1 → 14.4 px, section titles 12.5 → 14.1 px, card text 14.9 → 16.3 px). Enforced by a CSS test and a browser check.
- **Compact header:** title, the three safety labels (SYNTHETIC DATA — NOT MMC DATA, SIMULATION ONLY, HUMAN REVIEW REQUIRED) and the disclaimer now end at 112 px (before: 214 px). The tagline moved into the sidebar brand block, side padding was trimmed, and Streamlit's "Deploy" button is hidden (`toolbarMode = "minimal"`) because it covered the third safety label.
- **Main journey strip:** Choose scenario → Review tasks → Optimise → Compare → Explain, with the state spelled out in text (Done / Next / Ready / Needs attention / Waiting), derived only from real app state (inputs valid? fresh result? INFEASIBLE shows "Needs attention", never "Done"). Despite the extra strip, the tabs start higher than before (172 px vs 228 px).
- **Overview entry point:** a "Next" card above the KPI cards with **Review tasks** and **Open AI Scheduling Lab** buttons. Streamlit supports this natively: the main tabs have a `key` and `on_change="rerun"`, and the button callback only sets that one session-state key (tested). Results, scenario, edits and challenge settings are preserved across navigation (browser-verified).
- **Presentation mode:** the optimisation result is now a large hero panel directly under the page title (optimised score at 86 px, original score, change, tasks moved, status badge, proxy caveat). It is visible inside the first 1280x720 screen (y 320–632). Numbers are the same values as the metrics (tested); the page subtitle is hidden in this mode.
- **Unchanged:** calculations, datasets, constraints, solver output, explanations, safety text and all evaluation numbers.

Verification: `python -m pytest -q` → `242 passed in 38.24s`; real-browser checks 72 of 72 passed (desktop, 1920x1080, 1280x720 and 1024x576 projector sizes, tablet, phone).
