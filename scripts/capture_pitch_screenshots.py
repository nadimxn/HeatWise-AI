"""Capture REAL screenshots of the final Light Industrial UI for the 10-slide pitch (dev script, optional).

    python scripts/capture_pitch_screenshots.py

Starts the app on port 8599 (not 8501, so a running instance is left alone), drives the real UI at 2x density and saves PNGs into
deliverables/pitch_assets/shots/. Nothing is mocked: the schedule views are the app computing its own result on the bundled
synthetic data.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_screenshots import ROOT, URL, launch, start_app, wait_run  # noqa: E402

OUT = ROOT / "deliverables" / "pitch_assets" / "shots"


def main() -> None:
    from playwright.sync_api import sync_playwright

    OUT.mkdir(parents=True, exist_ok=True)
    proc = start_app()
    try:
        with sync_playwright() as p:
            browser = launch(p)
            page = browser.new_page(viewport={"width": 1600, "height": 1000}, device_scale_factor=2)
            page.goto(URL)
            page.get_by_role("tab", name="Operations Overview").wait_for(timeout=30000)
            page.get_by_text("Original plan").first.wait_for(timeout=30000)
            time.sleep(3)

            def settle(sec: float = 2.0) -> None:
                page.mouse.move(2, 2)
                page.evaluate("document.activeElement && document.activeElement.blur()")
                page.evaluate("document.fonts.ready")
                time.sleep(sec)

            def scroll_to(y: int) -> None:
                page.evaluate(f"document.querySelector('[data-testid=\"stMain\"]').scrollTo(0, {y})")
                time.sleep(0.8)

            def shot(name: str) -> None:
                settle(1.5)
                page.screenshot(path=str(OUT / name))
                print("saved", name)

            shot("dashboard.png")                                          # Operations Overview: workflow strip, scenario, KPIs
            page.get_by_role("tab", name="Task Planner").click()
            time.sleep(2)
            scroll_to(0)
            shot("planner_tasks.png")
            page.get_by_text("Step 2", exact=False).first.scroll_into_view_if_needed()
            page.evaluate("document.querySelector('[data-testid=\"stMain\"]').scrollBy(0, -80)")
            shot("planner_crews.png")
            page.get_by_role("tab", name="WBGT Input").click()
            time.sleep(2)
            scroll_to(0)
            shot("wbgt_input.png")
            page.get_by_role("tab", name="AI Scheduling Lab").click()
            time.sleep(2)
            scroll_to(0)
            shot("lab_ready.png")                                          # the Generate Optimised Schedule button
            page.get_by_role("button", name="Generate Optimised Schedule").click()
            wait_run(page, 1)
            settle(2.5)
            scroll_to(0)
            shot("lab_result_top.png")
            page.get_by_text("Proposed schedule", exact=False).first.scroll_into_view_if_needed()
            page.evaluate("document.querySelector('[data-testid=\"stMain\"]').scrollBy(0, -60)")
            shot("proposed_schedule.png")
            page.get_by_text("Compare Both", exact=True).click()
            time.sleep(3)
            charts = page.locator('[data-testid="stPlotlyChart"]:visible')
            charts.nth(0).scroll_into_view_if_needed()
            time.sleep(0.8)
            charts.nth(0).screenshot(path=str(OUT / "gantt_current.png"))
            print("saved gantt_current.png")
            charts.nth(1).scroll_into_view_if_needed()
            time.sleep(0.8)
            charts.nth(1).screenshot(path=str(OUT / "gantt_proposed.png"))
            print("saved gantt_proposed.png")
            browser.close()
    finally:
        proc.terminate()


if __name__ == "__main__":
    main()
