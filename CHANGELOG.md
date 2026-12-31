# Changelog

All notable changes to this project are listed here.

## 1.2.0 (2026-12-31)

### Changed
- Much simpler interface: one white page, one accent colour and far fewer boxes, captions and repeated messages.
- The settings sidebar starts closed; dataset reset, data source, solver settings and presentation mode are inside it.
- Overview: two clear buttons, the five steps, four figures, the scenario choice and one chart. The original plan and
  the data source details open on request.
- Task Planner: the tables come first, with small forms for adding and removing tasks and crews.
- WBGT Input: the table and its chart sit side by side.
- AI Scheduling Lab: one button, one status line, then the proposed schedule. What-if tools and solver detail stay
  closed until needed.
- Browser verification runs its independent parts at the same time and waits for the page instead of fixed pauses.

The optimiser, scoring, validation rules, data and safety notices are unchanged.

## 1.1.0 (2026-12-31)

### Changed
- Cleaner, calmer dashboard styling: softer borders and shadows, one consistent corner radius, more breathing room
  between sections and a quieter header.
- Smoother interface: short ease-out transitions on buttons, cards and tabs, a sliding tab underline and a gentle
  fade when a page opens. All motion is switched off for visitors who ask for reduced motion.
- KPI cards in a row now share the same height.
- Decorative runs of hyphens removed from code comments.

### Added
- MIT licence, contributing guide, changelog, issue and pull request templates.
- Screenshots of the current interface in the README.

## 1.0.0

First public release: the CP-SAT scheduling model with its independent validator, the explanation engine with
counterfactual re-solves, the Streamlit interface (overview, task planner, WBGT input, scheduling lab, explainability
review), an optional and disconnected environmental data source panel, technical diagrams, tests and the pitch deck.
