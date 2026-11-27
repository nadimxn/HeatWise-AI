"""Shared helpers for the generated submission documents (summary, declaration, licence inventory).

* ``inline``           - tiny markdown-inline -> HTML (**bold**, `code`) with escaping
* ``render_pdf``       - HTML -> A4 PDF using the installed Edge/Chrome through Playwright (a dev dependency already used
                         for screenshots; no extra libraries)
* ``dependency_table`` - runtime / dev dependency closure with versions and licences read from INSTALLED package metadata
                         (never typed in; "not stated in package metadata" when a package declares nothing)
"""
from __future__ import annotations

import html
import re
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABEL = "SYNTHETIC DATA — NOT MMC DATA"
DISC = "Simulation only; site-specific WBGT measurements and qualified EHS review required before operational use."
# Team details supplied by the team (not invented). Signatures, the ChatGPT model/plan and similar team-only facts stay [FILL IN].
TEAM_NAME = "Team Unicorn"
PROGRAMME = "BCS & BDS"
LEADER = "S M NADIM MAHMUD"
MEMBERS = "Moe Thuzar Win, Hnin Shwe Yee Htun"
PRESENTER_NAME = "Moe Thuzar Win"
SUBMISSION_DATE = "29-10-2026"
TEAM_LINE = (f"Team: **{TEAM_NAME}** ({PROGRAMME}) · Leader: {LEADER} · Members: {MEMBERS} · Presenter: {PRESENTER_NAME} · "
             f"Submission date: {SUBMISSION_DATE}")


def inline(text: str) -> str:
    out = html.escape(text, quote=False)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", out)
    return re.sub(r"`(.+?)`", r"<code>\1</code>", out)


def render_pdf(html_doc: str, out_path: Path, footer: str = f"{LABEL}  ·  {DISC}") -> int:
    """Render HTML to an A4 PDF; returns the page count."""
    import pypdf
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = None
        for channel in ("msedge", "chrome"):
            try:
                browser = p.chromium.launch(channel=channel)
                break
            except Exception:  # noqa: BLE001
                continue
        if browser is None:
            raise SystemExit("No Edge/Chrome found for Playwright.")
        page = browser.new_page()
        page.set_content(html_doc, wait_until="load")
        footer_tpl = ("<div style=\"width:100%;font-size:7.5px;color:#4A5E73;padding:0 14mm;font-family:Segoe UI,Arial,sans-serif;"
                      "display:flex;justify-content:space-between\"><span>" + html.escape(footer) +
                      "</span><span>Page <span class='pageNumber'></span> of <span class='totalPages'></span></span></div>")
        page.pdf(path=str(out_path), format="A4", print_background=True, display_header_footer=True,
                 header_template="<div></div>", footer_template=footer_tpl,
                 margin={"top": "12mm", "bottom": "14mm", "left": "14mm", "right": "14mm"})
        browser.close()
    return len(pypdf.PdfReader(str(out_path)).pages)


# ----------------------------------------------------------------- dependency inventory
def _names_from(req_file: Path) -> list:
    names = []
    for ln in req_file.read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if not ln or ln.startswith(("#", "-r", "-")):
            continue
        names.append(re.split(r"[=<>!~ ;\[]", ln, maxsplit=1)[0])
    return names


def _licence(dist) -> str:
    md = dist.metadata
    expr = (md.get("License-Expression") or "").strip()
    if expr:
        return expr
    lic = (md.get("License") or "").strip()
    if lic and "\n" not in lic and len(lic) <= 60:
        return lic
    cls = [c.split("::")[-1].strip() for c in (md.get_all("Classifier") or []) if c.startswith("License ::")]
    if cls:
        return "; ".join(cls[:2])
    return "not stated in package metadata (check upstream)"


def closure(roots: list) -> dict:
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name

    seen: dict = {}
    stack = list(roots)
    while stack:
        name = stack.pop()
        key = canonicalize_name(name)
        if key in seen:
            continue
        try:
            dist = distribution(name)
        except PackageNotFoundError:
            seen[key] = None
            continue
        seen[key] = dist
        for req in dist.requires or []:
            r = Requirement(req)
            if r.marker is not None and not r.marker.evaluate({"extra": ""}):
                continue
            stack.append(r.name)
    return seen


def dependency_table(kind: str) -> list:
    """kind: 'runtime' (requirements.txt) or 'dev' (requirements-dev.txt minus runtime).
    Returns [(name, version, licence, is_direct)] sorted by name."""
    runtime_roots = _names_from(ROOT / "requirements.txt")
    dev_roots = _names_from(ROOT / "requirements-dev.txt")
    run_all = closure(runtime_roots)
    if kind == "runtime":
        roots, packages = runtime_roots, run_all
    else:
        full = closure(runtime_roots + dev_roots)
        roots, packages = dev_roots, {k: v for k, v in full.items() if k not in run_all}
    from packaging.utils import canonicalize_name
    # "direct" = named in EITHER requirements file (e.g. Pillow is a runtime transitive dependency AND a direct dev requirement)
    direct = {canonicalize_name(n) for n in runtime_roots + dev_roots}
    rows = []
    for key, dist in packages.items():
        if dist is None:
            rows.append((key, "not installed", "n/a", key in direct))
        else:
            rows.append((dist.metadata["Name"], dist.version, _licence(dist), key in direct))
    return sorted(rows, key=lambda r: r[0].lower())
