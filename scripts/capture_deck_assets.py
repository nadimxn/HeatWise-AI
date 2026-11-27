"""Capture crisp element-level screenshots of the RUNNING app for the final deck (optional dev script).

    python scripts/capture_deck_assets.py

Drives the real UI at 2x pixel density and saves PNGs to deliverables/deck_assets/. Nothing is mocked: every image is a
capture of the app computing its own result.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_screenshots import ROOT, URL, launch, start_app, wait_run  # noqa: E402


def choose(page, label: str, option: str) -> None:
    """Select a dropdown option; scroll the control into view first (the page may be scrolled)."""
    box = page.get_by_role("combobox", name=label, exact=True)
    box.scroll_into_view_if_needed()
    time.sleep(0.6)
    box.click()
    page.get_by_role("option", name=option, exact=True).wait_for(timeout=15000)
    page.get_by_role("option", name=option, exact=True).click()
    time.sleep(1)

OUT = ROOT / "deliverables" / "deck_assets"

UNION_JS = """(sels) => {
  const els = sels.flatMap(s => [...document.querySelectorAll(s)]).filter(e => e.getBoundingClientRect().width > 0);
  if (!els.length) return null;
  const r = els.map(e => e.getBoundingClientRect());
  const x0 = Math.min(...r.map(a => a.left)), y0 = Math.min(...r.map(a => a.top));
  const x1 = Math.max(...r.map(a => a.right)), y1 = Math.max(...r.map(a => a.bottom));
  return {x: x0, y: y0, width: x1 - x0, height: y1 - y0};      // viewport coordinates
}"""


def main() -> None:
    from playwright.sync_api import sync_playwright

    OUT.mkdir(parents=True, exist_ok=True)
    proc = start_app()
    try:
        with sync_playwright() as p:
            browser = launch(p)
            page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=2)
            page.goto(URL)
            page.get_by_role("tab", name="Operations Overview").wait_for(timeout=30000)
            page.get_by_text("Original plan").first.wait_for(timeout=30000)
            time.sleep(3)

            def settle(sec: float = 2.0) -> None:
                page.mouse.move(2, 2)
                page.evaluate("document.activeElement && document.activeElement.blur()")
                page.evaluate("document.fonts.ready")
                time.sleep(sec)

            def save_clip(name: str, clip: dict, pad: int = 6) -> None:
                clip = {"x": max(0, clip["x"] - pad), "y": max(0, clip["y"] - pad),
                        "width": clip["width"] + 2 * pad, "height": clip["height"] + 2 * pad}
                page.screenshot(path=str(OUT / name), clip=clip)
                print("saved", name)

            # 1. Overview: header + journey + scenario + next-step + KPI cards
            settle()
            clip = page.evaluate(UNION_JS, [".hw-topbar", ".hw-journey", ".hw-kpi"])
            save_clip("deck_overview_journey.png", clip)

            # 2. Optimise, then the Lab views
            page.get_by_role("tab", name="AI Scheduling Lab").click()
            page.get_by_role("button", name="Generate Optimised Schedule").click()
            wait_run(page, 1)
            settle(2.5)
            charts = page.locator('[data-testid="stPlotlyChart"]:visible')
            charts.nth(1).screenshot(path=str(OUT / "deck_gantt_after.png"))
            print("saved deck_gantt_after.png")
            clip = page.evaluate(UNION_JS, ['[data-testid="stMetric"]'])
            save_clip("deck_lab_kpis.png", clip)
            page.get_by_role("tab", name="Heat vs workload", exact=True).click()
            settle(2.0)
            page.locator('[data-testid="stPlotlyChart"]:visible').nth(0).screenshot(path=str(OUT / "deck_heat_vs_workload.png"))
            print("saved deck_heat_vs_workload.png")
            page.get_by_role("tab", name="Score & trade-off", exact=True).click()
            settle(2.0)
            page.locator('[data-testid="stPlotlyChart"]:visible').nth(1).screenshot(path=str(OUT / "deck_tradeoff.png"))
            print("saved deck_tradeoff.png")

            # 3. Explanation card
            page.get_by_role("tab", name="Explainability & EHS Review").click()
            page.get_by_text("T04 ·", exact=False).first.click()
            settle(2.0)
            page.locator('[data-testid="stExpander"]', has_text="T04").first.screenshot(path=str(OUT / "deck_explanation_T04.png"))
            print("saved deck_explanation_T04.png")

            # 4. Judge challenge: WBGT change, then an impossible lock
            page.get_by_role("tab", name="AI Scheduling Lab").click()
            settle(1.5)
            page.get_by_text("Judge challenge", exact=False).first.click()
            page.get_by_role("combobox", name="Slot", exact=True).wait_for(timeout=15000)
            time.sleep(1.5)
            choose(page, "Slot", "S4")
            box = page.get_by_label("New hypothetical WBGT (°C)")
            box.fill("35.0")
            box.press("Enter")
            time.sleep(1)
            page.get_by_role("button", name="Apply WBGT change & re-run optimiser").click()
            wait_run(page, 2)
            settle(2.5)
            first = page.locator('[data-testid="stMetric"]', has_text="Score without challenge").first
            first.wait_for(timeout=20000)
            first.scroll_into_view_if_needed()
            time.sleep(0.8)
            # the four impact metrics are the last four metrics on the page
            boxes = page.evaluate("""() => [...document.querySelectorAll('[data-testid="stMetric"]')]
                .filter(e => /Score without|Score with|Moves without|placed differently/.test(e.innerText))
                .map(e => { const r = e.getBoundingClientRect(); return {x: r.left, y: r.top, w: r.width, h: r.height}; })""")
            x0 = min(b["x"] for b in boxes); y0 = min(b["y"] for b in boxes)
            x1 = max(b["x"] + b["w"] for b in boxes); y1 = max(b["y"] + b["h"] for b in boxes)
            save_clip("deck_judge_impact.png", {"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0})
            page.get_by_role("combobox", name="Task", exact=True).scroll_into_view_if_needed()
            time.sleep(0.8)
            choose(page, "Task", "T04")
            choose(page, "Lock to slot", "S1")
            page.get_by_role("button", name="Lock task & re-run optimiser").click()
            page.get_by_text("Judge-challenge lock T04", exact=False).first.wait_for(timeout=60000)
            settle(2.0)
            alert = page.locator('[data-testid="stAlert"]', has_text="INFEASIBLE").first
            alert.scroll_into_view_if_needed()
            time.sleep(0.8)
            clip = page.evaluate("""() => {
              const al = [...document.querySelectorAll('[data-testid="stAlert"]')].find(e => /INFEASIBLE/.test(e.innerText) && e.getBoundingClientRect().width > 0 && /What to try/.test(e.closest('[data-testid="stVerticalBlock"]').innerText));
              if (!al) return null;
              const first = al.closest('[data-testid="stElementContainer"]') || al;
              const rects = [first.getBoundingClientRect()];
              let n = first.nextElementSibling;
              for (let i = 0; i < 10 && n; i++) {            // the explanation blocks that follow the alert
                rects.push(n.getBoundingClientRect());
                if (/What to try/.test(n.innerText)) break;
                n = n.nextElementSibling;
              }
              const x0 = Math.min(...rects.map(r => r.left)), y0 = Math.min(...rects.map(r => r.top));
              const x1 = Math.max(...rects.map(r => r.right)), y1 = Math.max(...rects.map(r => r.bottom));
              return {x: x0, y: y0, width: x1 - x0, height: y1 - y0};
            }""")
            save_clip("deck_infeasible_lock.png", clip)
            page.get_by_role("button", name="Clear challenge & re-run").click()
            wait_run(page, 4)

            # 5. Presentation-mode hero on a projector-sized viewport
            page.set_viewport_size({"width": 1280, "height": 720})
            page.get_by_text("Presentation mode").click()
            page.wait_for_selector(".hw-hero", timeout=20000)
            settle(2.0)
            page.locator(".hw-hero").first.screenshot(path=str(OUT / "deck_presentation_hero.png"))
            print("saved deck_presentation_hero.png")
            browser.close()
    finally:
        proc.terminate()


if __name__ == "__main__":
    main()
