"""Packaging policy: what is excluded, and the secrets scanner (tested on synthetic strings only)."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_submission_package", ROOT / "scripts" / "build_submission_package.py")
pkg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pkg)


def test_excluded_paths():
    for rel in (".venv/Lib/site-packages/x.py", ".git/config", ".claude/settings.json", "src/__pycache__/a.pyc", "a/b/__pycache__/c.py",
                ".pytest_cache/README.md", "x.pyc", "HeatWise_AI_MMC_Upstart_2026.zip", "run.log",
                "MMC_Upstart_2026_Itinerary.pdf", "MMC Upstart 2026 Catalyst_Igniting Future Innovation.pdf",
                "HeatWise_AI_Claude_Master_Prompt.md", "screenshots/responsive/390_lab.png", "submission_package/x.md",
                "deliverables/charts/_tmp_review.png", "deliverables/video/HeatWise_AI_Walkthrough.mp4"):
        assert pkg.is_excluded(rel), rel


def test_included_paths():
    for rel in ("app.py", "src/optimizer.py", "data/tasks.csv", "tests/test_optimizer.py", "deliverables/presentation.pptx",
                "deliverables/declaration_form.pdf", "screenshots/03_scheduling_lab_before_after.png", "requirements.txt",
                ".streamlit/config.toml", "assets/heatwise.css", "deliverables/charts/score_by_scenario.png",
                "deliverables/deck_assets/deck_gantt_after.png"):
        assert not pkg.is_excluded(rel), rel


def test_secret_scanner_flags_synthetic_secrets_and_ignores_normal_prose():
    fake_key = "sk-" + "A1b2C3d4E5f6G7h8I9j0K1l2"          # built from pieces so no real-looking key is stored in the repo
    assert pkg.scan_text_for_secrets(f"OPENAI={fake_key}")
    assert pkg.scan_text_for_secrets("-----BEGIN " + "RSA PRIVATE KEY-----\nabc")
    assert pkg.scan_text_for_secrets("pass" + 'word = "' + "correct-horse-" + 'battery"')     # built from pieces: no literal secret stored
    assert pkg.scan_text_for_secrets("token ghp_" + "a" * 36)
    assert not pkg.scan_text_for_secrets("No API keys, secrets or paid services are used; the password field is not stored.")
    assert not pkg.scan_text_for_secrets("api_key handling is out of scope")


def test_secret_like_filenames():
    for rel in (".env", "config/.env.local", "keys/server.pem", "id_rsa", "secrets.json", "credentials.yml"):
        assert pkg.scan_filename(rel), rel
    for rel in ("src/optimizer.py", "README.md", "data/crews.csv", "tests/test_data_validation.py"):
        assert not pkg.scan_filename(rel), rel


def test_whole_tracked_tree_passes_the_secret_scan():
    """The files that would be packaged contain no secrets (same policy as the builder)."""
    hits = []
    if (ROOT / ".git").exists():
        candidates = pkg.tracked_files()
    else:                                    # a packaged copy has no Git internals: walk the tree under the same exclusion policy
        candidates = [p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_file()]
    for f in candidates:
        if pkg.is_excluded(f):
            continue
        if pkg.scan_filename(f):
            hits.append((f, "filename"))
        p = ROOT / f
        if p.suffix.lower() in pkg.TEXT_SUFFIXES:
            hits += [(f, h) for h in pkg.scan_text_for_secrets(p.read_text(encoding="utf-8", errors="replace"))]
    assert not hits, hits
