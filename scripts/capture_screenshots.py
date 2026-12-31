"""Capture REAL screenshots of the running app (optional; not needed to run HeatWise).

    pip install playwright          # uses your installed Edge or Chrome, no browser download
    python scripts/capture_screenshots.py

Starts the Streamlit app on port 8599, drives the real UI (tab clicks, scenario radio, the Optimise
button, the judge-challenge controls, presentation mode) and saves PNGs into screenshots/.
Nothing is mocked.
"""
from __future__ import annotations

import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "screenshots"
PORT = 8599
URL = f"http://localhost:{PORT}"


def wait_up(timeout: float = 60) -> None:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            urllib.request.urlopen(URL + "/_stcore/health", timeout=2)
            return
        except Exception:  # noqa: BLE001
            time.sleep(1)
    raise SystemExit("Streamlit did not start in time")


def start_app() -> subprocess.Popen:
    proc = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app.py", "--server.port", str(PORT),
                             "--server.headless", "true", "--browser.gatherUsageStats", "false"],
                            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    wait_up()
    return proc


def launch(p):
    for channel in ("msedge", "chrome"):
        try:
            return p.chromium.launch(channel=channel)
        except Exception:  # noqa: BLE001
            continue
    raise SystemExit("No Edge/Chrome found for Playwright.")


def choose(page, label: str, option: str) -> None:
    box = page.get_by_role("combobox", name=label, exact=True)
    box.scroll_into_view_if_needed()              # the page may be scrolled after earlier steps
    time.sleep(0.6)
    box.click()
    page.get_by_role("option", name=option, exact=True).wait_for(timeout=15000)
    page.get_by_role("option", name=option, exact=True).click()
    time.sleep(1)


def wait_run(page, n: int) -> None:
    """Wait until the Lab caption for run #n is on screen (the caption is the paragraph form)."""
    page.locator("p", has_text=f"Run #{n} at").first.wait_for(timeout=60000)


def main() -> None:
    from playwright.sync_api import sync_playwright

    OUT.mkdir(exist_ok=True)
    proc = start_app()
    try:
        with sync_playwright() as p:
            browser = launch(p)
            page = browser.new_page(viewport={"width": 1600, "height": 2300})
            page.goto(URL)
            page.get_by_role("tab", name="Operations Overview").wait_for(timeout=30000)
            time.sleep(2)

            def shot(name: str) -> None:
                page.mouse.move(2, 2)
                page.evaluate("document.activeElement && document.activeElement.blur()")
                page.evaluate("document.fonts.ready")
                time.sleep(2.5)
                page.screenshot(path=str(OUT / name))
                print("saved", name)

            def lab_view(name: str) -> None:
                page.get_by_role("tab", name=name, exact=True).click()
                time.sleep(1)

            shot("01_operations_overview.png")
            page.get_by_role("tab", name="Task Planner").click()
            shot("02_task_planner.png")
            page.get_by_role("tab", name="AI Scheduling Lab").click()
            page.get_by_role("button", name="Generate Optimised Schedule").click()
            wait_run(page, 1)
            shot("03_scheduling_lab_before_after.png")
            page.get_by_text("solver details, trade-off analysis and graphs", exact=False).first.click()
            time.sleep(1)
            lab_view("Heat vs workload")
            shot("03b_heat_vs_workload.png")
            lab_view("Score & trade-off")
            shot("03c_score_and_tradeoff.png")
            lab_view("Staffing & verification")
            shot("03d_staffing_and_verification.png")
            page.get_by_role("tab", name="Explainability & EHS Review").click()
            page.get_by_text("T04 ·", exact=False).first.click()
            shot("04_explainability.png")

            page.get_by_role("tab", name="Operations Overview").click()
            page.get_by_text("Midday higher WBGT").click()
            time.sleep(1.5)
            page.get_by_role("tab", name="AI Scheduling Lab").click()
            page.get_by_role("button", name="Generate Optimised Schedule").click()
            wait_run(page, 2)
            shot("05_midday_higher_wbgt.png")

            page.get_by_role("tab", name="Operations Overview").click()
            page.get_by_text("Infeasible demo: required skill missing").click()
            time.sleep(1.5)
            page.get_by_role("tab", name="AI Scheduling Lab").click()
            page.get_by_role("button", name="Generate Optimised Schedule").click()
            wait_run(page, 3)
            shot("06_infeasible_demo.png")

            page.get_by_role("tab", name="Operations Overview").click()
            page.get_by_text("Original conditions", exact=True).click()
            time.sleep(1.5)
            page.get_by_role("tab", name="AI Scheduling Lab").click()
            page.get_by_role("button", name="Generate Optimised Schedule").click()
            wait_run(page, 4)
            page.get_by_text("Judge challenge", exact=False).first.click()
            page.get_by_role("combobox", name="Slot", exact=True).wait_for(timeout=15000)
            time.sleep(2)
            choose(page, "Slot", "S4")
            box = page.get_by_label("New hypothetical WBGT (°C)")
            box.fill("35.0")
            box.press("Enter")
            time.sleep(1)
            page.get_by_role("button", name="Apply WBGT change & re-run optimiser").click()
            wait_run(page, 5)
            shot("07_judge_challenge_wbgt.png")
            choose(page, "Task", "T04")
            choose(page, "Lock to slot", "S1")
            page.get_by_role("button", name="Lock task & re-run optimiser").click()
            page.get_by_text("Judge-challenge lock T04", exact=False).first.wait_for(timeout=60000)
            shot("08_judge_challenge_impossible_lock.png")

            page.get_by_role("button", name="Clear challenge & re-run").click()
            wait_run(page, 7)
            page.set_viewport_size({"width": 1280, "height": 720})     # typical projector
            page.locator('[data-testid="stExpandSidebarButton"]').click()      # settings start closed
            page.get_by_text("Presentation mode").click()
            page.wait_for_selector(".hw-hero", timeout=20000)
            shot("09_presentation_mode_lab.png")
            browser.close()
    finally:
        proc.terminate()


if __name__ == "__main__":
    main()
