"""Capture REAL screenshots of the running app for the user-journey and before/after diagrams (dev script, optional).

    python scripts/capture_diagram_assets.py

Drives the real UI (nothing mocked) and saves PNGs to deliverables/diagrams/assets/:
  journey_1..8_*.png   16:9 viewport captures, one per step of the coordinator's journey
  ba_before.png, ba_after.png, ba_kpis.png   element captures of the original plan, optimised plan and KPI strip
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_deck_assets import UNION_JS, choose  # noqa: E402
from capture_screenshots import ROOT, URL, launch, start_app, wait_run  # noqa: E402

OUT = ROOT / "deliverables" / "diagrams" / "assets"


def main() -> None:
    from playwright.sync_api import sync_playwright

    OUT.mkdir(parents=True, exist_ok=True)
    proc = start_app()
    try:
        with sync_playwright() as p:
            browser = launch(p)
            page = browser.new_page(viewport={"width": 1440, "height": 810}, device_scale_factor=1)
            page.goto(URL)
            page.get_by_role("tab", name="Operations Overview").wait_for(timeout=30000)
            page.get_by_text("Original plan").first.wait_for(timeout=30000)
            time.sleep(3)

            def settle(sec: float = 2.0) -> None:
                page.mouse.move(2, 2)
                page.evaluate("document.activeElement && document.activeElement.blur()")
                page.evaluate("document.fonts.ready")
                time.sleep(sec)

            def scroll_top() -> None:
                page.evaluate("document.querySelector('[data-testid=\"stMain\"]').scrollTo(0, 0)")
                time.sleep(0.6)

            def view(name: str) -> None:
                settle(1.5)
                page.screenshot(path=str(OUT / name))
                print("saved", name)

            view("journey_1_open.png")
            scroll_top()
            box = page.get_by_text("Scenario picker").first.bounding_box()      # zoomed capture of the real picker
            settle(1.0)
            page.screenshot(path=str(OUT / "journey_2_scenario.png"),
                            clip={"x": 330, "y": max(0, box["y"] - 20), "width": 720, "height": 405})
            print("saved journey_2_scenario.png")
            page.get_by_role("tab", name="Task Planner").click()
            time.sleep(1.5)
            scroll_top()
            view("journey_3_review_tasks.png")
            page.get_by_role("tab", name="AI Scheduling Lab").click()
            time.sleep(1.5)
            scroll_top()
            view("journey_4_optimise.png")
            page.get_by_role("button", name="Generate Optimised Schedule").click()
            wait_run(page, 1)
            settle(2.5)

            # before/after element captures (2x density clips would need a new context; 1x keeps files small)
            charts = page.locator('[data-testid="stPlotlyChart"]:visible')
            charts.nth(0).scroll_into_view_if_needed()
            time.sleep(0.8)
            charts.nth(0).screenshot(path=str(OUT / "ba_before.png"))
            charts.nth(1).scroll_into_view_if_needed()
            time.sleep(0.8)
            charts.nth(1).screenshot(path=str(OUT / "ba_after.png"))
            clip = page.evaluate(UNION_JS, ['[data-testid="stMetric"]'])
            page.evaluate("document.querySelector('[data-testid=\"stMain\"]').scrollTo(0, 0)")
            time.sleep(0.8)
            clip = page.evaluate(UNION_JS, ['[data-testid="stMetric"]'])
            page.screenshot(path=str(OUT / "ba_kpis.png"), clip={"x": max(0, clip["x"] - 6), "y": max(0, clip["y"] - 6),
                                                                  "width": clip["width"] + 12, "height": clip["height"] + 12})
            print("saved ba_before.png ba_after.png ba_kpis.png")

            charts.nth(0).scroll_into_view_if_needed()
            time.sleep(0.5)
            page.evaluate("document.querySelector('[data-testid=\"stMain\"]').scrollBy(0, -120)")
            view("journey_5_compare.png")

            page.get_by_role("tab", name="Explainability & EHS Review").click()
            time.sleep(1.5)
            page.get_by_text("T04 ·", exact=False).first.click()
            time.sleep(1.5)
            page.get_by_text("T04 ·", exact=False).first.scroll_into_view_if_needed()
            page.evaluate("document.querySelector('[data-testid=\"stMain\"]').scrollBy(0, -120)")
            view("journey_6_explain.png")
            page.get_by_role("button", name="Schedule (CSV)").scroll_into_view_if_needed()
            time.sleep(0.5)
            page.evaluate("document.querySelector('[data-testid=\"stMain\"]').scrollBy(0, 250)")
            view("journey_8_export.png")

            page.get_by_role("tab", name="AI Scheduling Lab").click()
            time.sleep(1.5)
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
            page.locator('[data-testid="stMetric"]', has_text="Score without challenge").first.scroll_into_view_if_needed()
            page.evaluate("document.querySelector('[data-testid=\"stMain\"]').scrollBy(0, -260)")
            view("journey_7_judge.png")
            browser.close()
    finally:
        proc.terminate()


if __name__ == "__main__":
    main()
