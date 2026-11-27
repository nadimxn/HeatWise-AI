"""Write deliverables/submission_readiness_report.md for the FINAL package from real run logs.

    python scripts/build_readiness_report.py --pytest-log pytest_final.txt --verify-log verify_ui_final.txt

The logs are the captured output of `python -m pytest -q` and `python scripts/verify_ui.py` on the final state. Everything else is read
from the repository (git, evaluation_results.json). The result of installing the packaged ZIP into a fresh virtual environment is recorded
in submission_package/PACKAGE_VERIFICATION.md, which is generated outside the ZIP because it can only exist after the ZIP is built.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "deliverables"
LABEL = "SYNTHETIC DATA — NOT MMC DATA"
DISC = "Simulation only; site-specific WBGT measurements and qualified EHS review required before operational use."
SYN_REAL = ("All results in this project are computed on synthetic, hypothetical inputs. They are not real occupational safety "
            "or health outcomes and do not predict any.")


def git(*a) -> str:
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def tail(path: str, n: int) -> str:
    return "\n".join(Path(path).read_text(encoding="utf-8", errors="replace").strip().splitlines()[-n:])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pytest-log", required=True)
    ap.add_argument("--verify-log", required=True)
    a = ap.parse_args()
    ev = json.loads((OUT / "evaluation_results.json").read_text(encoding="utf-8"))
    rows = {r["case"]: r for r in ev["results"]}
    sc = rows["Showcase: original conditions"]
    verify_lines = Path(a.verify_log).read_text(encoding="utf-8", errors="replace").splitlines()
    summary = next(ln for ln in verify_lines if "checks passed" in ln)
    n_pass = sum(ln.startswith("PASS") for ln in verify_lines)
    n_fail = sum(ln.startswith("FAIL") for ln in verify_lines)
    branch, head = git("branch", "--show-current"), git("rev-parse", "--short", "HEAD")
    n_commits = git("rev-list", "--count", "HEAD")
    remote = git("remote", "-v") or "(none configured)"
    tags = git("tag", "-l").replace("\n", ", ")
    log = git("log", "--oneline", "--decorate", "-8")

    text = f"""# Submission-readiness report (final package)

> **{LABEL}.** {DISC}
> {SYN_REAL}

Checks run on 2026-10-29 against the committed `{branch}` branch. This report was generated when HEAD was `{head}` ({n_commits} commits);
later commits only add this report and packaging fixes, and the package is built from the final commit (recorded in `README_FIRST.md`). Team name, members, presenter and the submission date (29-10-2026) were supplied by the team and are filled in; signatures, the ChatGPT details and the code licence remain `[FILL IN]`; none were
invented. The submission deadline, portal and file formats are **not** known and must be confirmed with the organisers.

## 1. What the final package contains
| Deliverable | File(s) |
|---|---|
| Final presentation, 11 pitch slides timed to 10:00 + 6 appendix diagram slides, speaker notes | `deliverables/presentation.pptx`, `deliverables/presentation.pdf` |
| Project summary (2 pages) | `deliverables/project_summary.pdf`, `.md` |
| AI and Data Declaration Form (1 page): Claude Code, ChatGPT/OpenAI, Google OR-Tools, all libraries, data sources | `deliverables/declaration_form.pdf`, `.md` |
| Submission checklist and short backup demo script | `deliverables/submission_checklist.md`, `deliverables/backup_demo_script.md` |
| Source, tests, synthetic data, evidence, licence inventory | `app.py`, `src/`, `tests/`, `data/`, `deliverables/`, `screenshots/`, `LICENSE_NOTICES.md` |
| Clean submission directory + ZIP (tracked files only; secrets scan; SHA-256 manifest) | `submission_package/` (git-ignored build output) |

All figures in the deck, summary and checklist are read from `deliverables/evaluation_results.json` (computed by the optimiser) and
checked by `tests/test_deliverables.py`.

## 1b. Technical diagrams (inventory)
Full inventory with sources, slide numbers and verification status: `deliverables/diagrams/DIAGRAM_INVENTORY.md`. Slide-ready diagrams are SVG + 3840x2160 PNG
(`deliverables/diagrams/`; also `06_Diagrams/` in the package) and the six appendix slides 12-17 of the deck.
| Diagram | Status | Location |
|---|---|---|
| End-to-end workflow (input, validation, AI optimisation, independent verification, results) | **already existed** (native, slide 4); labels **updated**; standalone image **new** | slide 4, `01_end_to_end_workflow.*` |
| System architecture | **new** | `02_system_architecture.*`, slide 12 |
| Logical data model (CSV files, not a database) | **new** (+ editable Mermaid source, render-checked) | `03_logical_data_model.*`, `.mmd`, slide 17 |
| CP-SAT optimisation flow | **new** | `04_cpsat_optimisation_flow.*`, slide 13 |
| User journey (8 steps, real screenshots) | **new** | `05_user_journey.*`, slide 16 |
| Responsible AI safeguards | **new** | `06_responsible_ai_safeguards.*`, slide 14 |
| Before / after schedule (real captures, 94.9 to 38.7, proxy only) | **new** composite of real captures | `07_before_after_schedule.*`, slide 15 |
| Editable draw.io set (7 pages; page 7 is a dashed FUTURE WORK concept, not built) | existed (kept, not on slides) | `HeatWise_AI_Diagrams.drawio` |

Checks: `tests/test_diagrams.py` (field names, module names, solver statuses and numbers against the code and results); every PNG and appendix slide inspected visually.
Not done: no review of the diagrams by the team or an external expert; no IoT or sensor diagram is in the slide-ready set because no such device exists.

## 2. Official references (DOSH 2016, NIOSH 2016-106)
Re-checked on 2026-10-29: both official PDFs are byte-identical to the copies read on 2026-10-28 (SHA-256 in `references.md`).
- **Verified from the PDFs:** titles, issuers, year/date, the NIOSH publication number and authors, public-domain statement, WBGT mentions
  (DOSH preface; NIOSH table of contents).
- **UNVERIFIED — CHECK BEFORE SUBMISSION:** the bodies and recommendations of both documents (not read, not used, not implemented); the
  legal/advisory status of the DOSH guideline; whether newer editions exist. HeatWise makes no DOSH/NIOSH compliance claim.

## 3. AI use and data (declaration)
Claude Code (Claude Sonnet 5.5) created and executed the repository files; ChatGPT/OpenAI was used by team members for ideation, planning,
technical consultation, prompt development and review assistance and did not create or execute repository files. The ChatGPT model/plan,
who used it, whether any ChatGPT-suggested text was copied into a file, and the location of the conversation records are `[FILL IN]` /
`[TEAM TO CONFIRM]`. Data: synthetic only (seed 2026); no personal data.

## 4. Git state (do not re-initialise)
```
branch: {branch}   remote: {remote}
tags: {tags}
{log}
```

## 5. Verification output (real runs on the final state)
**Full automated suite** — `python -m pytest -q`
```
{tail(a.pytest_log, 4)}
```
**Real-browser verification** — `python scripts/verify_ui.py` (Playwright + Microsoft Edge, Windows 11; desktop, 1920x1080, 1280x720, 1024x576, tablet, phone)
```
{summary}
PASS lines: {n_pass}   FAIL lines: {n_fail}
```
**Evaluation** — showcase {sc['baseline_score_units']:.1f} → {sc['optimised_score_units']:.1f} ({sc['pct_change']:+.1f}%), status {sc['solver_status']};
all earlier baseline cases identical (see `ui_test_report.md`). `deliverables/evaluation_report.md` lists every case.

**Packaged ZIP:** installed into a fresh virtual environment from `requirements*.txt` and tested after extraction; the result is recorded in
`submission_package/PACKAGE_VERIFICATION.md` (outside the ZIP).

## 6. Unresolved submission requirements (honest list)
1. **Organiser confirmations:** submission deadline, submission portal/email, accepted file formats and size limits, whether the declaration
   must use an organiser template, and pitch length (10 minutes per the guidelines; 20 minutes per group including Q&A on the itinerary).
   The 5 Nov 2026 event date is not treated as the deadline.
2. **Team details:** team name, members, roles, presenters, dates and signatures are placeholders in the declaration, summary, deck and README.
3. **ChatGPT details:** exact model/plan, users, any text copied into repository files, conversation-record location; confirm no other AI tool.
4. **Official documents:** the bodies of the DOSH and NIOSH documents must be read by the team before citing or relying on them.
5. **Shared repository:** rule 07 asks for a shared repository with commit history; none is configured (no remote) and all commits are by one author.
6. **Licence** for the team's own code is not chosen; re-check library licences before redistribution.
7. **Backup recording** (~2 minutes) not made; rehearsal with every member presenting not evidenced.
8. **Environment coverage:** tests and browser checks ran on one Windows 11 laptop (Edge); the deck was exported to PDF with local PowerPoint and
   uses Calibri (PowerPoint substitutes fonts on machines without it); nothing was tested on the presentation machine.
9. **No real-world validation:** no pilot, no site WBGT data, no EHS review. Results are synthetic by design and must be presented that way.
"""
    (OUT / "submission_readiness_report.md").write_text(text, encoding="utf-8")
    print("wrote deliverables/submission_readiness_report.md |", summary)


if __name__ == "__main__":
    main()
