"""The technical diagrams describe the REAL project: field names, modules, statuses and numbers are checked against the code and results."""
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image
from pptx import Presentation

from src.schemas import TABLE_COLUMNS

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "deliverables" / "diagrams"
NAMES = ["01_end_to_end_workflow", "02_system_architecture", "03_logical_data_model", "04_cpsat_optimisation_flow",
         "05_user_journey", "06_responsible_ai_safeguards", "07_before_after_schedule"]
LABEL = "SYNTHETIC DATA — NOT MMC DATA"


def svg_text(name: str) -> str:
    root = ET.parse(D / f"{name}.svg").getroot()
    return " ".join("".join(el.itertext()) for el in root.iter() if el.tag.endswith("text"))


def test_every_diagram_has_valid_svg_png_and_the_standing_labels():
    for n in NAMES:
        ET.parse(D / f"{n}.svg")                                   # well-formed XML
        assert Image.open(D / f"{n}.png").size == (3840, 2160), n
        t = svg_text(n)
        assert LABEL in t and "Qualified human (EHS) review required" in t, n
        assert "HUMAN REVIEW" in t and "SIMULATION ONLY" in t, n


def test_data_model_uses_the_real_schema_fields_and_is_honest_about_not_being_a_database():
    t = svg_text("03_logical_data_model")
    mmd = (D / "03_logical_data_model.mmd").read_text(encoding="utf-8")
    for table, cols in TABLE_COLUMNS.items():
        assert f"{table}.csv" in t or table == "assignment_rules" and "assignment_rules.csv" in t
        for c in cols:
            assert c in t, (table, c)
            assert re.search(rf"\b{c}\b", mmd), (table, c)
    assert "not a database" in t and "no SQL foreign keys" in t and "FK* = logical reference" in t
    assert mmd.count("erDiagram") == 1


def test_architecture_names_only_modules_that_exist_and_invents_no_infrastructure():
    t = svg_text("02_system_architecture")
    for mod in set(re.findall(r"\b([a-z_]+)\.py\b", t)):
        assert (ROOT / "src" / f"{mod}.py").exists() or (ROOT / f"{mod}.py").exists(), mod
    for word in ("PostgreSQL", "MySQL", "MongoDB", "Kubernetes", "AWS", "Azure", "FastAPI", "Flask", "TensorFlow", "PyTorch", "Docker", "IoT"):
        assert word not in t, word
    assert "no database" in t.lower() or "No database" in t


def test_solver_statuses_in_the_cpsat_diagram_are_the_real_ones():
    t = svg_text("04_cpsat_optimisation_flow")
    src = (ROOT / "src" / "optimizer.py").read_text(encoding="utf-8")
    for status in ("OPTIMAL", "FEASIBLE", "INFEASIBLE", "UNKNOWN", "MODEL_INVALID", "SOLUTION_REJECTED"):
        assert status in src and status in t, status
    assert "not a proof of infeasibility" in t and "optimality NOT proven" in t
    assert "(n+1)" in t and "experimental planning proxy" in t.lower()


def test_before_after_numbers_come_from_the_computed_results():
    r = next(x for x in json.loads((ROOT / "deliverables" / "evaluation_results.json").read_text(encoding="utf-8"))["results"]
             if x["case"] == "Showcase: original conditions")
    t = svg_text("07_before_after_schedule")
    assert f"{r['baseline_score_units']:.1f} → {r['optimised_score_units']:.1f}" in t
    assert f"({r['pct_change']:.1f}%)" in t and r["solver_status"] in t
    assert "Not evidence of better worker health or industrial safety" in t


def test_responsible_ai_diagram_makes_no_certification_or_prediction_claims():
    t = svg_text("06_responsible_ai_safeguards")
    for needle in ("does not predict heat illness", "does not authorise work", "No approve button", "HUMAN REVIEW REQUIRED"):
        assert needle in t, needle
    assert not re.search(r"\b(certified safe|guarantees? worker safety|reduces risk)\b", t, re.I)
    app = (ROOT / "app.py").read_text(encoding="utf-8")
    assert "st.button(\"Approve" not in app and "Approve schedule" not in app


def test_user_journey_screenshots_are_real_captures_and_every_step_exists_in_the_app():
    app = (ROOT / "app.py").read_text(encoding="utf-8")
    for needle in ("Generate Optimised Schedule", "Judge challenge", "Schedule (CSV)", "Operations Overview", "Task Planner", "Explainability & EHS Review"):
        assert needle in app, needle
    for i in range(1, 9):
        assert list((D / "assets").glob(f"journey_{i}_*.png")), i


def test_diagrams_are_in_the_deck_as_untimed_appendix_slides():
    prs = Presentation(str(ROOT / "deliverables" / "presentation.pptx"))
    slides = list(prs.slides)
    assert len(slides) == 17
    for i, s in enumerate(slides[11:], start=12):
        assert sum(1 for sh in s.shapes if sh.shape_type == 13) == 1, i                    # exactly one diagram picture
        assert "TIME: 0:00" in s.notes_slide.notes_text_frame.text, i                      # appendix: outside the 10-minute pitch
        assert "Appendix" in s.shapes[1].text_frame.text or "Appendix" in " ".join(
            sh.text_frame.text for sh in s.shapes if sh.has_text_frame), i


def test_inventory_lists_every_exported_file():
    inv = (D / "DIAGRAM_INVENTORY.md").read_text(encoding="utf-8")
    for n in NAMES:
        assert f"{n}.svg" in inv and f"{n}.png" in inv, n
    assert "03_logical_data_model.mmd" in inv and "HeatWise_AI_Diagrams.drawio" in inv
