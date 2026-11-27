"""Build the clean FINAL SUBMISSION directory and ZIP from the committed (tracked) files of the current branch.

    python scripts/build_submission_package.py [--allow-dirty]

Output (git-ignored): submission_package/HeatWise_Submission/  and  submission_package/HeatWise_AI_MMC_Upstart_2026_Submission.zip
  README_FIRST.md, MANIFEST.sha256.txt
  01_Presentation/  02_Project_Summary/  03_Declaration/  04_Checklist_and_Demo/  (convenience copies)
  05_Source_Code/   the project tree: source, data, tests, scripts, assets, deliverables, screenshots, requirements

Policy: only files tracked by Git are packaged (so no virtual environment, caches, .claude, logs or stray files can leak in); the
organisers' own PDFs and the internal build prompt are left out; every text file is scanned for secrets and the build fails on a hit.
"""
from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "submission_package"
NAME = "HeatWise_AI_MMC_Upstart_2026_Submission"      # ZIP file name
INNER = "HeatWise_Submission"                          # short top-level folder inside the ZIP (Windows 260-char path limit)
MAX_REL_PATH = 110                                     # longest allowed path inside the ZIP, including INNER
LABEL = "SYNTHETIC DATA — NOT MMC DATA"
DISC = "Simulation only; site-specific WBGT measurements and qualified EHS review required before operational use."

EXCLUDE_NAMES = {"MMC Upstart 2026 Catalyst_Igniting Future Innovation.pdf", "MMC_Upstart_2026_Itinerary.pdf",
                 "HeatWise_AI_Claude_Master_Prompt.md"}
EXCLUDE_PREFIXES = (".venv/", ".git/", ".claude/", ".vscode/", ".idea/", "screenshots/responsive/", "submission_package/", "deliverables/video/",
                    "__pycache__/", ".pytest_cache/", "node_modules/")
EXCLUDE_PARTS = ("__pycache__", ".pytest_cache", ".ipynb_checkpoints")
EXCLUDE_SUFFIXES = (".pyc", ".pyo", ".zip", ".log", ".tmp", ".swp", ".bak")
SECRET_FILENAMES = re.compile(r"(^|/)(\.env(\..*)?|id_rsa(\.pub)?|.*\.pem|.*\.key|.*\.p12|secrets?(\..*)?|credentials(\..*)?)$", re.I)
SECRET_PATTERNS = [
    ("private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("AWS access key id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("OpenAI/Anthropic-style key", re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_-]{20,}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("assigned secret", re.compile(r"(?i)\b(api[_-]?key|secret|passwd|password|access[_-]?token|auth[_-]?token)\b\s*[:=]\s*['\"][^'\"\s]{8,}['\"]")),
]
TEXT_SUFFIXES = {".py", ".md", ".txt", ".toml", ".ini", ".json", ".csv", ".css", ".yml", ".yaml", ".cfg", ".html", ".gitignore"}


def is_excluded(rel: str) -> bool:
    rel = rel.replace("\\", "/")
    name = rel.rsplit("/", 1)[-1]
    if name in EXCLUDE_NAMES or rel.startswith(EXCLUDE_PREFIXES) or name.endswith(EXCLUDE_SUFFIXES):
        return True
    if any(part in EXCLUDE_PARTS for part in rel.split("/")):
        return True
    return name.startswith("_") and rel.startswith("deliverables/charts/")      # temporary review images


def scan_text_for_secrets(text: str) -> list:
    return [label for label, pat in SECRET_PATTERNS if pat.search(text)]


def scan_filename(rel: str) -> bool:
    return bool(SECRET_FILENAMES.search(rel.replace("\\", "/")))


def git(*args) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def tracked_files() -> list:
    return [p for p in git("ls-files", "-z").split("\0") if p]


def readme_first(head: str, n_files: int) -> str:
    return f"""# HeatWise AI — final submission package

> **{LABEL}.** {DISC} Human review is required.

MMC Upstart 2026 Catalyst: Igniting Future Innovation · Project: HeatWise AI · Team: **Team Unicorn** (BCS & BDS) · Submission date: **29-10-2026**

Built from Git commit `{head}` (branch `main`); {n_files} files. Team details are filled in; signatures, the ChatGPT details and the code licence are
placeholders (`[FILL IN]`) until the team supplies them.

## What is where
| Folder | Contents |
|---|---|
| `01_Presentation/` | `presentation.pptx` and `presentation.pdf` (11 timed pitch slides + 6 appendix diagram slides; speaker notes in the PPTX) |
| `02_Project_Summary/` | `project_summary.pdf` (2 pages) and `.md` |
| `03_Declaration/` | `declaration_form.pdf` (1 page) and `.md` — lists Claude Code, ChatGPT/OpenAI, Google OR-Tools, all libraries and data sources |
| `04_Checklist_and_Demo/` | submission checklist, short backup demo script, full demo script, references (DOSH/NIOSH verification record), readiness report |
| `06_Diagrams/` | 7 technical diagrams (SVG + 3840x2160 PNG), the editable Mermaid ER source, the editable draw.io set and `DIAGRAM_INVENTORY.md` |
| `05_Source_Code/` | the working prototype: `app.py`, `src/`, `data/` (synthetic), `assets/`, `tests/`, `scripts/`, `deliverables/`, `screenshots/`, `requirements*.txt`, `README.md`, `LICENSE_NOTICES.md` |

Folders 01–04 and 06 are convenience copies of files that also live in `05_Source_Code/deliverables/`.

## Run it (Windows; Python 3.14.3 was used and tested)
```
cd 05_Source_Code
python -m venv .venv
.venv\\Scripts\\python.exe -m pip install -r requirements-dev.txt
.venv\\Scripts\\python.exe -m streamlit run app.py
.venv\\Scripts\\python.exe -m pytest -q
```
The application runs fully offline on the bundled synthetic data. See `05_Source_Code/README.md` for details and troubleshooting.

## Must be confirmed or completed by the team (see `04_Checklist_and_Demo/submission_checklist.md`)
- **Submission deadline, portal and required file formats are NOT known** — confirm with the organisers. The 5 Nov 2026 event date is not assumed to be the deadline.
- Team name, members, roles, presenters, dates and signatures; the ChatGPT model/plan and usage details in the declaration.
- Read the bodies of the DOSH 2016 and NIOSH 2016-106 documents (only their identity and front matter were verified).
- Shared Git remote (none configured), licence for the team's own code, backup screen recording, rehearsal.

## Safeguards
{LABEL}. {DISC} Results are computed on synthetic, hypothetical inputs; they are not real occupational safety or health outcomes.

## Left out on purpose
The organisers' own PDFs, the internal build prompt, virtual environments, Git internals, caches and temporary files.
Integrity: `MANIFEST.sha256.txt` lists the SHA-256 of every file in this package.
"""


def build(allow_dirty: bool = False) -> dict:
    if git("status", "--porcelain").strip() and not allow_dirty:
        raise SystemExit("Working tree is not clean: commit first so the package is built from the committed, verified state.")
    head = git("rev-parse", "--short", "HEAD").strip()
    branch = git("branch", "--show-current").strip()
    files = [f for f in tracked_files() if not is_excluded(f)]
    skipped = sorted(set(tracked_files()) - set(files))
    secret_hits = []
    for f in files:
        if scan_filename(f):
            secret_hits.append((f, "secret-like filename"))
            continue
        p = ROOT / f
        if p.suffix.lower() in TEXT_SUFFIXES or p.name in {".gitignore"}:
            for label in scan_text_for_secrets(p.read_text(encoding="utf-8", errors="replace")):
                secret_hits.append((f, label))
    if secret_hits:
        raise SystemExit(f"Secret scan FAILED: {secret_hits}")

    if PKG.exists():
        shutil.rmtree(PKG)
    base = PKG / INNER
    src = base / "05_Source_Code"
    for f in files:
        dst = src / f
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / f, dst)
    d = ROOT / "deliverables"
    copies = {"01_Presentation": ["presentation.pptx", "presentation.pdf"],
              "02_Project_Summary": ["project_summary.pdf", "project_summary.md"],
              "03_Declaration": ["declaration_form.pdf", "declaration_form.md"],
              "04_Checklist_and_Demo": ["submission_checklist.md", "backup_demo_script.md", "demo_script.md",
                                                "references.md", "submission_readiness_report.md"]}
    dd = ROOT / "deliverables" / "diagrams"
    diagram_files = sorted(p.name for p in dd.iterdir() if p.is_file())
    copies["06_Diagrams"] = [f"diagrams/{n}" for n in diagram_files]
    for folder, names in copies.items():
        (base / folder).mkdir(parents=True, exist_ok=True)
        for n in names:
            shutil.copy2(d / n, base / folder / Path(n).name)
    (base / "README_FIRST.md").write_text(readme_first(head, len(files)), encoding="utf-8")

    all_files = sorted(p for p in base.rglob("*") if p.is_file())
    manifest = "\n".join(f"{sha256(p)}  {p.relative_to(base).as_posix()}" for p in all_files if p.name != "MANIFEST.sha256.txt")
    (base / "MANIFEST.sha256.txt").write_text(manifest + "\n", encoding="utf-8")

    longest = max((f"{INNER}/{p.relative_to(base).as_posix()}" for p in base.rglob("*") if p.is_file()), key=len)
    if len(longest) > MAX_REL_PATH:
        raise SystemExit(f"Path too long for safe extraction on Windows ({len(longest)} > {MAX_REL_PATH}): {longest}")
    zip_path = PKG / f"{NAME}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(p for p in base.rglob("*") if p.is_file()):
            z.write(p, Path(INNER) / p.relative_to(base))
    return {"head": head, "branch": branch, "longest_path": len(longest), "n_source": len(files), "n_total": len(all_files) + 1, "skipped": skipped,
            "zip": zip_path, "zip_bytes": zip_path.stat().st_size, "dir": base}


def verify_zip(info: dict) -> dict:
    """Re-open the ZIP: forbidden entries, manifest hashes, secrets."""
    zip_path = info["zip"]
    bad, secrets = [], []
    with zipfile.ZipFile(zip_path) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        for n in names:
            rel = n.split("/", 1)[1] if "/" in n else n
            parts = rel.split("/")
            if (any(p in EXCLUDE_PARTS or p in (".git", ".venv", ".claude") for p in parts) or rel.endswith(EXCLUDE_SUFFIXES)
                    or parts[-1] in EXCLUDE_NAMES or scan_filename(rel)):
                bad.append(n)
            if Path(rel).suffix.lower() in TEXT_SUFFIXES:
                for label in scan_text_for_secrets(z.read(n).decode("utf-8", errors="replace")):
                    secrets.append((n, label))
        manifest = z.read(f"{INNER}/MANIFEST.sha256.txt").decode().strip().splitlines()
        mismatches = []
        for line in manifest:
            digest, rel = line.split("  ", 1)
            if hashlib.sha256(z.read(f"{INNER}/{rel}")).hexdigest() != digest:
                mismatches.append(rel)
        test = z.testzip()
    return {"entries": len(names), "forbidden": bad, "secrets": secrets, "manifest_lines": len(manifest),
            "manifest_mismatches": mismatches, "testzip": test}


def main() -> None:
    info = build(allow_dirty="--allow-dirty" in sys.argv)
    chk = verify_zip(info)
    print(f"package: {info['dir']}")
    print(f"zip: {info['zip']} ({info['zip_bytes'] / 1e6:.2f} MB, {chk['entries']} entries) from {info['branch']}@{info['head']}")
    print(f"longest path inside the ZIP: {info['longest_path']} characters (limit {MAX_REL_PATH})")
    print(f"left out (tracked but excluded): {info['skipped']}")
    print(f"forbidden entries: {chk['forbidden']} | secret hits: {chk['secrets']} | manifest {chk['manifest_lines']} lines, "
          f"mismatches {chk['manifest_mismatches']} | testzip: {chk['testzip']}")
    if chk["forbidden"] or chk["secrets"] or chk["manifest_mismatches"] or chk["testzip"]:
        raise SystemExit("PACKAGE VERIFICATION FAILED")


if __name__ == "__main__":
    main()
