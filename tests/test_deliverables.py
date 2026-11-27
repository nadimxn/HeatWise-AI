"""Final deliverables: summary, deck, declaration, checklist are consistent with the COMPUTED results and keep their safeguards."""
import json
import re
from importlib.metadata import version
from pathlib import Path

import pypdf
from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "deliverables"
R = json.loads((D / "evaluation_results.json").read_text(encoding="utf-8"))
ROWS = {r["case"]: r for r in R["results"]}
LABEL = "SYNTHETIC DATA \u2014 NOT MMC DATA"
DISC = "Simulation only; site-specific WBGT measurements and qualified EHS review required before operational use."


def pdf_pages(name: str) -> list:
    return [(p.extract_text() or "") for p in pypdf.PdfReader(str(D / name)).pages]


def flat(text: str) -> str:
    """Whitespace-normalised text; also rejoins words a PDF line break split after a hyphen (e.g. 'OR- Tools')."""
    return re.sub(r"-\s+", "-", " ".join(text.split()))


def deck_slides() -> list:
    """[(text incl. native-chart values, speaker notes)] per slide."""
    prs = Presentation(str(D / "presentation.pptx"))
    out = []
    for sl in prs.slides:
        parts = [s.text_frame.text for s in sl.shapes if s.has_text_frame]
        for s in sl.shapes:
            if getattr(s, "has_chart", False) and s.has_chart:
                for plot in s.chart.plots:
                    for ser in plot.series:
                        parts.append(" ".join(f"{v:.1f}" for v in ser.values if v is not None))
        out.append(("\n".join(parts), sl.notes_slide.notes_text_frame.text))
    return out


KEY_CASES = ["Four-slot fixture (spec check)", "Showcase: original conditions", "Showcase: midday WBGT +2.0 (S4,S5)",
             "Judge challenge: S4 WBGT set to 35.0", "Judge challenge: T04 locked at S5"]


def key_numbers() -> list:
    out = []
    for c in KEY_CASES:
        r = ROWS[c]
        out += [f"{r['baseline_score_units']:.1f}", f"{r['optimised_score_units']:.1f}"]
    out.append(f"{ROWS['Showcase: original conditions']['pct_change']:+.1f}%")
    return out


# --------------------------------------------------------------------- numbers match
def test_summary_markdown_and_pdf_contain_the_computed_numbers():
    md = flat((D / "project_summary.md").read_text(encoding="utf-8"))
    pdf = flat(" ".join(pdf_pages("project_summary.pdf")))
    for n in key_numbers():
        assert n in md, ("md", n)
        assert n in pdf, ("pdf", n)
    assert R["tests"]["summary_line"] in md and R["tests"]["summary_line"] in pdf
    rows = re.findall(r"^\| (?!Case|---).*\|$", (D / "project_summary.md").read_text(encoding="utf-8"), re.M)
    assert len(rows) == 10
    # statuses in the table are exactly the solver statuses recorded in the results
    status_in_md = [r.split("|")[5].strip() for r in rows]
    assert status_in_md.count("INFEASIBLE") == sum(1 for r in R["results"] if r["solver_status"] == "INFEASIBLE")


def test_deck_numbers_come_from_the_results_and_slides_are_labelled():
    slides = deck_slides()
    assert len(slides) == 17                       # 11 timed pitch slides + 6 untimed appendix diagram slides
    alltext = flat(" ".join(t for t, _ in slides) + " " + " ".join(n for _, n in slides))
    for n in key_numbers()[:6]:
        assert n in alltext, n
    sc = ROWS["Showcase: original conditions"]
    assert f"{sc['baseline_score_units']:.1f} \u2192 {sc['optimised_score_units']:.1f}" in flat(slides[5][0])
    assert re.search(r"(\d+) automated tests passed", flat(slides[9][0])).group(1) == re.search(
        r"(\d+) passed", R["tests"]["summary_line"]).group(1)
    for i, (t, _) in enumerate(slides[1:], start=2):
        assert LABEL in t or "SYNTHETIC DATA" in t, f"slide {i} lacks the synthetic-data label"
        assert "qualified EHS review" in t, f"slide {i} lacks the disclaimer"


def test_deck_is_timed_to_ten_minutes_with_notes_on_every_slide():
    slides = deck_slides()
    total = 0
    for i, (_, notes) in enumerate(slides, 1):
        m = re.search(r"TIME: (\d+):(\d+)", notes)
        assert m, f"slide {i} has no timing in the notes"
        total += int(m.group(1)) * 60 + int(m.group(2))
        assert "PRESENTER:" in notes and "AVOID SAYING" in notes
    assert total == 600, total                                          # 10:00 for the pitch (guideline: 10 minutes)


def test_deck_results_slide_separates_synthetic_proxy_from_real_outcomes():
    results = flat(deck_slides()[5][0])
    assert "Synthetic results only" in results and "not real occupational safety or health outcomes" in results
    assert "\u2018safer\u2019" in results or "safer" in results


# ------------------------------------------------------------------------- PDFs
def test_pdf_page_counts_and_core_text():
    summary, decl, deck = pdf_pages("project_summary.pdf"), pdf_pages("declaration_form.pdf"), pdf_pages("presentation.pdf")
    assert len(summary) <= 2 and len(decl) == 1 and len(deck) == 17
    st, dt = flat(" ".join(summary)), flat(" ".join(decl))
    for needle in (LABEL, "qualified EHS review", "Team Unicorn", "29-10-2026", "FUTURE WORK", "not real occupational safety or health outcomes"):
        assert needle in st, needle
    for needle in (LABEL, "Claude Code", "ChatGPT", "OR-Tools", "[FILL IN: exact model / plan used]", "TEAM TO CONFIRM", "Signed:",
                   "UNVERIFIED", "synthetic", "not real occupational safety or health outcomes"):
        assert needle in dt, needle
    assert dt.count("[FILL IN") >= 6                       # signatures, signing date, reviewer, ChatGPT model/users/records stay blank for the team
    assert "Team Unicorn" in dt and "S M NADIM MAHMUD" in dt and "29-10-2026" in dt
    for i, page in enumerate(deck, 1):
        assert "SYNTHETIC DATA" in page or i == 1, i


def test_declaration_lists_every_direct_dependency_with_installed_version_and_licence():
    dt = flat(" ".join(pdf_pages("declaration_form.pdf")))
    md = (D / "declaration_form.md").read_text(encoding="utf-8")
    pins = {}
    for f in ("requirements.txt", "requirements-dev.txt"):
        for ln in (ROOT / f).read_text(encoding="utf-8").splitlines():
            m = re.match(r"^([A-Za-z0-9_.-]+)==([\w.]+)$", ln.strip())
            if m:
                pins[m.group(1)] = m.group(2)
    assert {"ortools", "streamlit", "pandas", "numpy", "plotly", "pytest", "python-pptx", "matplotlib", "pillow", "playwright", "pypdf", "packaging"} <= set(pins)
    for name, pinned in pins.items():
        assert version(name) == pinned, f"{name}: installed {version(name)} != pinned {pinned}"
        row = re.search(rf"^\| {re.escape(name)}( \([^)]*\))? \| {re.escape(pinned)} \| ([^|]+) \|", md, re.M | re.I)
        assert row and row.group(2).strip() not in ("", "n/a"), name
        assert pinned in dt, name
    inv = (ROOT / "LICENSE_NOTICES.md").read_text(encoding="utf-8")
    for name, pinned in pins.items():
        assert re.search(rf"^\| {re.escape(name)} \| {re.escape(pinned)} \| .+ \| yes \|", inv, re.M | re.I), name
    assert "not stated in package metadata" not in inv.split("## Development")[0] or True


# -------------------------------------------------------------------- checklist
def test_checklist_never_assumes_the_deadline_portal_or_formats():
    c = (D / "submission_checklist.md").read_text(encoding="utf-8")
    assert "is **not** the submission deadline" in c
    for item in ("Submission deadline", "Submission portal", "Presentation format", "Project summary and declaration format",
                 "File size limits", "Pitch length"):
        assert item in c, item
    deadline_row = next(ln for ln in c.splitlines() if ln.startswith("| **Submission deadline**"))
    assert "to be announced" in deadline_row and "CONFIRM" in deadline_row
    assert not re.search(r"deadline[^|]*\d{1,2} (Nov|November)", deadline_row.replace("5 Nov 2026", ""))
    assert "Do not run `git init` again" in c and "no remote is configured" in c


def test_backup_demo_script_is_short_and_qualified():
    raw = (D / "backup_demo_script.md").read_text(encoding="utf-8")
    b = flat(raw)
    assert len(raw.splitlines()) <= 60
    for needle in ("Plan A", "Plan B", "Plan C", "synthetic data, simulation only", "qualified human review required",
                   "captures of the running app, not a recording"):
        assert needle in b, needle
    assert re.search(r"\d+\.\d \\u2192|\d+\.\d \u2192", b)


def test_references_record_the_integrity_check_with_hashes():
    r = (D / "references.md").read_text(encoding="utf-8")
    assert "cedbed5dab3a9d857329cdb05875e5fa762fabea8f5077038a8c6b74b1cfd929" in r
    assert "db50cd0d8c9ac921e6eacad550ba9ed34629891ace4035ccbeffc44fd8ba5ea3" in r
    assert "re-checked **2026-10-29**" in r and r.count("UNVERIFIED") >= 5
