# 10-minute pitch and demo script

> **SYNTHETIC DATA — NOT MMC DATA.** Simulation only; site-specific WBGT measurements and qualified EHS review required before operational use.

Timing per the organiser guidelines: **10-minute presentation** (the itinerary allots 20 minutes per group including judges' Q&A; organiser to confirm). Event: 5 Nov 2026, Convocation Hall, AIU. Every member should be ready to present.
Speakers (rename/merge to your team of 3–5): **A** Lead · **B** Product · **C** Demo driver · **D** Algorithm · **E** Ethics/results. With 3 people, A=A+E, B=B+D, C=C.

Numbers below were produced by `scripts/run_evaluation.py` on this build. **Re-run the app before presenting and say what the screen shows**; if a number differs, trust the screen.

| Time | Who | Slide / screen | Say |
|---|---|---|---|
| 0:00–1:00 | A | Slides 1–3 | Hook: "Outdoor crews are sequenced by availability; the heat of the day is rarely in the plan." Named user: the shift planner at a fictional port yard (not an MMC deployment). Problem: manual re-planning, hard-to-explain moves. State at once: simulation only, synthetic data. |
| 1:00–2:00 | B | Slides 4–5 | Gap and solution: one planner combining hard constraints, a *hypothetical* WBGT profile, independent verification and explanations. "The AI is constraint-based optimisation (OR-Tools CP-SAT) — not ML, not an LLM, no internet." |
| 2:00–5:30 | C (+B narrating) | **Live app** | See demo steps below (3.5 min). |
| 5:30–7:00 | D | Slide 6 + whiteboard | Model: x[j,s,c]; 8 hard constraints; proxy = weight(1/2/4) × relative hypothetical WBGT; **two-pass lexicographic**: pass 1 min score, pass 2 min moves at that score; independent validator recomputes everything; unproven → "best found". Why not a weighted sum: it cannot guarantee lexicographic priority. |
| 7:00–8:30 | E | Slide 9 | Ethics: synthetic data, no personal data (PDPA 2010), human review banner, no approve button, weights unvalidated, no hidden relaxation, declared AI use, 242 tests. Say what is *not* validated. |
| 8:30–10:00 | A + E | Slides 8, 10, 11 | Results from the evaluation (below) with qualifiers; FUTURE WORK clearly labelled; close: "Change an input, press a button, get a recomputed plan — or an honest explanation why none exists." |

## Live demo steps (3.5 min)
1. **Operations Overview** (0:20): point at the journey strip (Choose scenario → Review tasks → Optimise → Compare → Explain) and press **Open AI Scheduling Lab** when ready; with **Presentation mode** on, the result appears as a large panel under the Lab title. point at the label, banner, "hypothetical WBGT", provenance. Scenario = *Original conditions*.
2. **AI Scheduling Lab** (use the sub-tabs *Before / after schedule*, *Heat vs workload*, *Score & trade-off*, *Staffing & verification*; optional **Presentation mode** toggle in the sidebar for a projector) → **Optimise Schedule** (0:50): on the build machine: score 94.9 → 38.7 (−59.2%), 8 of 8 movable tasks moved, OPTIMAL, ≈0.02 s. Show BEFORE/AFTER Gantt, move list, C1–C8 all PASS, "Solver details".
3. **Surprise input change** (0:50): ask a judge for a value. In *Operations Overview* choose **Midday higher WBGT**, set slot(s) and amount (e.g. S4 only, +4.0 °C). Note the old result is hidden as **stale**; press **Optimise Schedule** again → recomputed (on the build machine 126.9 → 46.7, −63.2%). Alternatively choose **Crew unavailable** (CREW-C): "baseline invalid" is flagged, so *no* % improvement is claimed; re-plan scores 45.1.
3b. **Judge challenge** (0:40, optional): in *AI Scheduling Lab* open **Judge challenge**; set S4 to 35.0 °C and press *Apply WBGT change & re-run optimiser*, or lock T04 into S5. Read the *Judge-challenge impact* panel (re-solve without the challenge) and the *trade-off* curve: "HeatWise minimises the score first and disruption second; the curve shows what fewer moves would cost in proxy units." Lock T04 into S1 to show an impossible lock: INFEASIBLE with the rule that blocks it.
4. **Explainability & EHS Review** (0:50): open a moved task (e.g. T04): reason, restrictions applied (loading gate rule), alternative slots with the *counterfactual* total score. Point at *HUMAN REVIEW REQUIRED — NOT REVIEWED*; download the JSON.
5. **Infeasible scenario** (0:30): choose **Infeasible demo: required skill missing** (skill *lifting*) → press Optimise → INFEASIBLE, tasks T01 and T07 named, **no schedule, nothing relaxed**.

## Results to quote (qualified)
Fixture 20.0 → 10.0 (matches hand calculation and brute force). Showcase 94.9 → 38.7. These are proxy values on hypothetical synthetic data with a deliberately midday-heavy baseline — **not** risk, injury, cost or compliance. All results in this project are computed on synthetic, hypothetical inputs. They are not real occupational safety or health outcomes and do not predict any.

## Likely judge questions
- *Is it safe/compliant?* No claim. Simulation only; EHS review and site measurements required; DOSH/NIOSH not implemented.
- *Why these weights?* Team-selected, unvalidated; centring only removes a constant; clearly declared.
- *Real data?* None; synthetic seed 2026. FUTURE WORK: calibrated measurements and a pilot.
- *Is it really optimising?* Open the code/tests: brute-force comparison on random instances; recompute in the validator; change data and it re-solves.
- *Scalability?* Untested beyond tiny instances; time limit bounds the UI.

## Fallback
Backup: record a ~2-minute screen capture of steps 2–5 **after** the final build works (not yet recorded — **[TO DO]**). If the app fails: `python -m pytest -q`, `scripts/run_evaluation.py` output, and `screenshots/` (real captures) show the same journey. Do not present cached numbers as live output.
