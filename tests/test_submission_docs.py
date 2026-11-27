"""Submission-readiness documents: accuracy of the AI declaration, Git status, reference verification record,
placeholders, and the distinction between synthetic optimisation results and real occupational outcomes."""
import re
from pathlib import Path

from pptx import Presentation

from src.explanations import FORBIDDEN_CLAIMS

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "deliverables"
SYN_REAL = ("All results in this project are computed on synthetic, hypothetical inputs. They are not real occupational "
            "safety or health outcomes and do not predict any.")


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def deck_text() -> list:
    prs = Presentation(str(D / "presentation.pptx"))
    out = []
    for slide in prs.slides:
        parts = []
        for sh in slide.shapes:
            if sh.has_text_frame:
                parts.append(sh.text_frame.text)
        out.append("\n".join(parts))
    return out


# ------------------------------------------------------------------ AI declaration
def test_declaration_lists_claude_code_and_chatgpt_with_accurate_scope():
    d = text(D / "declaration_form.md")
    assert "Claude Code (Anthropic)" in d and "ChatGPT (OpenAI)" in d
    for use in ("ideation", "planning", "technical consultation", "prompt development", "review assistance"):
        assert use in d, use
    # ChatGPT must not be credited with creating or executing files; Claude Code must be.
    assert re.search(r"ChatGPT\*\* was used for .*It did \*\*not\*\*\s+execute code, run tests, operate on this workspace or create "
                     r"the files in this repository", d, re.S)
    assert re.search(r"Claude Code\*\* created, edited and executed the files in this repository", d)
    assert "TEAM TO CONFIRM" in d                                   # the team must confirm any copied ChatGPT text
    assert "exact model / plan used" in d                           # model/version left for the team


def test_readme_authorship_matches_declaration():
    r = text(ROOT / "README.md")
    assert "ChatGPT (OpenAI)" in r and "did not create or execute" in r and "Claude Code (Claude Sonnet 5.5) created and executed" in r


# ----------------------------------------------------------------------- Git status
def test_checklist_reports_existing_git_repository_and_does_not_ask_for_git_init():
    c = text(D / "submission_checklist.md")
    assert "Git repository already exists" in c and "Do not run `git init` again" in c
    assert "not yet a git repo" not in c and not re.search(r"\[ \] Create a git repository", c)
    assert "shared remote" in c and "no remote is configured" in c        # honest remaining requirement
    # A packaged copy intentionally has no .git (Git internals are excluded); only check the repository when it is one.
    if (ROOT / ".git").exists():
        assert (ROOT / ".git").is_dir()


# ------------------------------------------------------------ reference verification
def test_references_record_what_was_and_was_not_verified():
    r = text(D / "references.md")
    assert r.count("UNVERIFIED — CHECK BEFORE SUBMISSION") >= 4        # preserved wherever confirmation stops
    for fact in ("52 pages", "11,586,774 bytes", "Department of Occupational Safety and Health", "Ministry of Human Resources",
                 "Guidelines on Heat Stress Management at Workplace 2016", "Guidelines for Managing Heat Stress in the Workplace 2016",
                 "192 pages", "DHHS (NIOSH) Publication No. 2016-106, February 2016", "Jacklitsch", "public domain",
                 "2026-10-28"):
        assert fact in r, fact
    assert "NOT verified" in r and "legal or advisory status" in r and "Identity verified" in r
    assert "Downloaded once into a scratch folder outside the project" in " ".join(r.split())


# ----------------------------------------------------------------- placeholders kept
def test_team_details_are_filled_in_and_signatures_and_team_only_facts_stay_placeholders():
    team = ("Team Unicorn", "S M NADIM MAHMUD", "Moe Thuzar Win", "Hnin Shwe Yee Htun", "29-10-2026")
    for path in (ROOT / "README.md", D / "declaration_form.md", D / "project_summary.md"):
        for needle in team[:1] + ("29-10-2026",) if path.name == "README.md" else team:
            assert needle in text(path), (path.name, needle)
    d = text(D / "declaration_form.md")
    assert "BCS & BDS" in d
    # not invented: signatures, the signing date, who reviewed, ChatGPT model/plan stay blank for the team
    assert re.search(r"Signed: \*\*\[FILL IN\]\*\*", d) and "Date: **[FILL IN]**" in d
    assert "[FILL IN: team member who reviewed]" in d and "[FILL IN: exact model / plan used]" in d
    expected_min = {ROOT / "README.md": 1, D / "declaration_form.md": 5}
    for path, n in expected_min.items():
        assert text(path).count("FILL IN") >= n, path.name
    slide1 = deck_text()[0]
    assert "Team Unicorn" in slide1 and "Moe Thuzar Win" in slide1 and "29-10-2026" in slide1


# ------------------------------------- synthetic results vs real occupational outcomes
def test_every_results_document_separates_synthetic_results_from_real_outcomes():
    docs = {"README": text(ROOT / "README.md"), "project_summary": text(D / "project_summary.md"),
            "declaration": text(D / "declaration_form.md"), "demo_script": text(D / "demo_script.md"),
            "evaluation_report": text(D / "evaluation_report.md")}
    for name, t in docs.items():
        flat = " ".join(t.split())
        needle = SYN_REAL.replace("in this project", "in this report") if name == "evaluation_report" else SYN_REAL
        assert needle in flat, name
    deck = deck_text()
    results_slide = next(s for s in deck if "Results on synthetic data" in s)
    flat_slide = " ".join(results_slide.split())
    assert "Synthetic results only" in flat_slide and "not real occupational safety or health outcomes" in flat_slide
    for s in deck:
        assert "SYNTHETIC DATA" in s or "Synthetic" in s or "synthetic" in s or s == deck[0]


NEGATION = re.compile(r"\b(not|no|never|nor|cannot|can't|neither|without|nothing|isn't|aren't|doesn't|don't)\b|n't|\bnot\b",
                      re.IGNORECASE)
QUESTION = re.compile(r"^\s*-?\s*\*?Is it safe", re.IGNORECASE)               # a judge question in the demo script


def unqualified_claim_sentences(body: str) -> list:
    bad = []
    for sent in re.split(r"(?<=[.!?])\s+|\n", body):
        if QUESTION.match(sent) or not FORBIDDEN_CLAIMS.search(sent):
            continue
        if not NEGATION.search(sent):
            bad.append(sent.strip()[:160])
    return bad


def test_no_unqualified_safety_or_compliance_claims_in_documents_and_deck():
    sources = {p.name: text(p) for p in [ROOT / "README.md", D / "project_summary.md", D / "declaration_form.md",
                                         D / "demo_script.md", D / "evaluation_report.md", D / "references.md",
                                         D / "submission_checklist.md", D / "submission_readiness_report.md"]}
    for i, t in enumerate(deck_text(), 1):
        sources[f"deck slide {i}"] = t
    problems = {k: v for k, v in ((k, unqualified_claim_sentences(t)) for k, t in sources.items()) if v}
    assert not problems, problems


def test_claim_detector_flags_real_overclaims_and_passes_negations():
    assert unqualified_claim_sentences("The optimised plan is safe and compliant.")
    assert unqualified_claim_sentences("This reduces risk for workers.")
    assert not unqualified_claim_sentences("A lower value is not evidence of safer work.")
    assert not unqualified_claim_sentences("It is not a heat-illness predictor.")
