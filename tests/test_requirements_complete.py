"""Every third-party module imported by the project must be declared in requirements*.txt (caught a real omission: pypdf)."""
import ast
import re
import sys
from importlib.metadata import packages_distributions
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def declared() -> set:
    names = set()
    for f in ("requirements.txt", "requirements-dev.txt"):
        for ln in (ROOT / f).read_text(encoding="utf-8").splitlines():
            ln = ln.strip()
            if ln and not ln.startswith(("#", "-")):
                names.add(re.split(r"[=<>!~ ;\[]", ln, maxsplit=1)[0].lower().replace("_", "-"))
    return names


def local_modules() -> set:
    mods = {"src", "tests", "scripts", "app"}
    for d in ("scripts", "tests"):
        mods |= {p.stem for p in (ROOT / d).glob("*.py")}
    return mods


def imported_third_party() -> dict:
    stdlib, local, found = set(sys.stdlib_module_names), local_modules(), {}
    files = [ROOT / "app.py"] + list((ROOT / "src").glob("*.py")) + list((ROOT / "tests").glob("*.py")) + list((ROOT / "scripts").glob("*.py"))
    for p in files:
        for node in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module.split(".")[0]]
            for m in names:
                if m not in stdlib and m not in local and m != "__future__":
                    found.setdefault(m, set()).add(p.name)
    return found


def test_every_imported_third_party_module_is_declared():
    dist_map, decl, missing = packages_distributions(), declared(), []
    for mod, files in imported_third_party().items():
        dists = {d.lower().replace("_", "-") for d in dist_map.get(mod, [mod])}
        if not dists & decl:
            missing.append((mod, sorted(files)))
    assert not missing, f"imported but not declared in requirements*.txt: {missing}"


def test_all_requirements_are_exactly_pinned():
    for f in ("requirements.txt", "requirements-dev.txt"):
        for ln in (ROOT / f).read_text(encoding="utf-8").splitlines():
            ln = ln.strip()
            if ln and not ln.startswith(("#", "-")):
                assert re.match(r"^[A-Za-z0-9_.-]+==[\w.]+$", ln), (f, ln)
