# HeatWise AI — Project Summary

**Protect Workers. Plan Smarter. Explain Every Decision.**

**MMC Upstart 2026 Catalyst · AI with Purpose · Focus area 04: Industry 4.0 and Future of Work**

> **SYNTHETIC DATA — NOT MMC DATA.** Simulation only; site-specific WBGT measurements and qualified EHS review required before operational use. Human review is required.

Team: **Team Unicorn** (BCS & BDS) · Leader: S M NADIM MAHMUD · Members: Moe Thuzar Win, Hnin Shwe Yee Htun · Presenter: Moe Thuzar Win · Submission date: 29-10-2026

## HeatWise AI in 30 seconds

On a hot day, *when* a job is done matters. **HeatWise AI** is a working planning demonstrator: give it a day's tasks, crews and hourly heat conditions and it re-plans the work under hard rules, moving heavy jobs towards cooler hours without ever breaking a skill, availability, deadline or site restriction. It then **checks its own answer with separate code** and **explains, task by task, why each job moved**. If no valid plan exists, it says so instead of guessing. Everything here runs on synthetic data, and a qualified human reviews any plan.

## 1. The problem and the user

Picture an outdoor port-and-yard operation: ten one-hour tasks, three crews with different skills, and eight working hours. The **shift / work-planning coordinator** (our named user, at a *fictional* site: MMC-style context, not an MMC deployment) must respect crews, skills, deadlines and site rules. The heat profile of the day is a separate concern, a crew dropping out forces a manual re-juggle, and each move is hard to justify to a supervisor or an EHS reviewer. The coordinator keeps final responsibility; HeatWise supports the decision and never makes it.

## 2. Our solution: optimise, verify, explain

- **1  Optimise.** Google OR-Tools CP-SAT re-sequences the tasks under 8 hard constraints that are never relaxed. Pass 1 finds the lowest experimental planning-priority score; pass 2 keeps that score and moves as few tasks as possible.
- **2  Verify.** An independent pure-Python validator re-checks every constraint and recomputes the score. If the solver and the checker disagree, the result is withheld. Impossible inputs give an explicit INFEASIBLE with reasons, never a made-up plan.
- **3  Explain.** For every task: where it was, where it moved, why, the next-best alternatives and what each would cost. Judges can change one hypothetical WBGT value or lock a task and watch the optimiser genuinely re-solve; results export to CSV / JSON.

## 3. How it works

![HeatWise AI workflow at a glance](diagrams/HeatWise_workflow_at_a_glance.png)

**How it works, end to end.** Solid boxes are built and tested. The dashed grey box is **FUTURE WORK — not built**: today the coordinator supplies hypothetical WBGT values; real sensor data would still need calibrated instruments, EHS-defined rules and human review.

## 4. Technology

Python 3.14.3; Google OR-Tools 9.15.6755 (CP-SAT); Streamlit 1.66.1; pandas 3.1.0; Plotly. The ‘AI’ is constraint-based optimisation: it is not machine learning, not an LLM, and needs no internet or paid API. It runs offline on a laptop at RM0. Pipeline: CSV data → validation → CP-SAT → independent validator → explanations and export → Streamlit UI (Operations Overview, Task Planner, AI Scheduling Lab, Explainability & EHS Review).

## 5. Results (real runs on synthetic data)

- **94.9 → 38.7** experimental planning score on the showcase day (-59.2%); a proxy on synthetic data, not a safety result
- **8 of 8** movable tasks moved; status OPTIMAL (score and fewest moves proven) in 0.04 s
- **275 tests** and 72 of 72 real-browser checks pass; 3 impossible cases return INFEASIBLE with no schedule

| Case | Original | Optimised | Change | Status | Tasks moved |
|---|---|---|---|---|---|
| Four-slot fixture (hand-checked) | 20.0 | 10.0 | -50.0% | OPTIMAL | 3 |
| Showcase day, original conditions | 94.9 | 38.7 | -59.2% | OPTIMAL | 8 |
| Midday hypothetical WBGT +2.0 (S4, S5) | 124.9 | 42.7 | -65.8% | OPTIMAL | 8 |
| One slot (S4) +4.0 | 126.9 | 46.7 | -63.2% | OPTIMAL | 8 |
| CREW-C unavailable | invalid | 45.1 | n/a | OPTIMAL | 8 |
| CREW-B unavailable | — | n/a | n/a | INFEASIBLE | — |
| Skill ‘lifting’ removed from all crews | — | n/a | n/a | INFEASIBLE | — |
| Judge challenge: S4 set to 35.0 | 134.9 | 48.7 | -63.9% | OPTIMAL | 8 |
| Judge challenge: T04 locked at S5 | 94.9 | 51.5 | -45.7% | OPTIMAL | 7 |
| Judge challenge: T04 locked at S1 (rule-denied) | 94.9 | n/a | n/a | INFEASIBLE | — |

- The four-slot fixture (20.0 → 10.0) matches a hand calculation and an exhaustive search. Trade-off (score vs moved tasks): at most 0 moves → 94.9; at most 4 moves → 51.7; at most 8 moves → 38.7. The objective never changes: score first, then moves.
- Automated tests: `python -m pytest -q` → 275 passed in 55.59s (Windows 11, Python 3.14.3). Real-browser checks (Edge): 72 of 72 passed.
- Scores are values of an experimental planning proxy on hypothetical, synthetic inputs with a deliberately midday-heavy baseline. They are not measures of risk, illness, cost or compliance. All results in this project are computed on synthetic, hypothetical inputs. They are not real occupational safety or health outcomes and do not predict any.

## 6. Responsible AI and data

Seeded synthetic data (seed 2026) with fictitious crew IDs; no personal, biometric or medical data (PDPA 2010). The labels ‘SYNTHETIC DATA — NOT MMC DATA’ and ‘Simulation only’ appear on every page, export and slide, and every result carries ‘HUMAN REVIEW REQUIRED — NOT REVIEWED’; there is deliberately no approval control. HeatWise does not predict heat illness, check exposure limits or authorise work. AI assistance (Claude Code; ChatGPT/OpenAI), Google OR-Tools and all libraries are declared in the declaration form. The DOSH 2016 guideline and NIOSH 2016-106 criteria document were checked against the official PDFs on 2026-10-29 (identity only); nothing in them is implemented.

## 7. Limitations

- Tasks last exactly one slot; no rest cycles, acclimatisation or cumulative exposure.
- WBGT values are hypothetical; the proxy and its weights (1/2/4) are team-selected, unvalidated and have no clinical meaning; a lower score is not ‘safer’.
- The showcase percentages come from a hand-designed, deliberately midday-heavy baseline.
- Tested on small instances on one machine (Windows 11, Microsoft Edge); no scalability study; no pilot, no site WBGT data and no EHS review.

## 8. Future scope (FUTURE WORK — not built)

- Pilot with real planners on anonymised data.
- Calibrated site WBGT ingestion with EHS-defined review rules (the dashed path in the diagram).
- Multi-slot tasks and rest-cycle modelling; larger-scale performance tests.
- Expert review of the weights and constraints against official guidance.

*Generated by `scripts/build_summary.py` from `deliverables/evaluation_results.json`; no figure is typed by hand.*
