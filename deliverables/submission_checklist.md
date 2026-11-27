# Submission checklist

> **SYNTHETIC DATA — NOT MMC DATA.** Simulation only; site-specific WBGT measurements and qualified EHS review required before operational use.
> All results in this project are computed on synthetic, hypothetical inputs. They are not real occupational safety or health outcomes and do not predict any.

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
- [x] Automated tests: `python -m pytest -q` → `275 passed in 55.59s` (Windows-11-10.0.22621-SP0, Python 3.14.3).
- [x] Real-browser checks (Edge, 6 viewport sizes incl. projector sizes): 72 of 72 passed.
- [x] Evaluation: showcase 94.9 → 38.7 (-59.2%, OPTIMAL); fixture 20.0 → 10.0 (hand calculation + exhaustive search); infeasible cases return no schedule.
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
- [x] "SYNTHETIC DATA — NOT MMC DATA" label and the notice "Simulation only; site-specific WBGT measurements and qualified EHS review required before operational use."
- [x] "HUMAN REVIEW REQUIRED — NOT REVIEWED"; there is deliberately no approval control.
- [x] "All results in this project are computed on synthetic, hypothetical inputs. They are not real occupational safety or health outcomes and do not predict any."
- [x] A lower score is a lower value of an experimental proxy, not ‘safer’; the tool is not a heat-illness predictor, work-authorisation tool or exposure-limit checker.
