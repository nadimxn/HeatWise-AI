"""Real-browser UI verification (Edge/Chrome via Playwright). Writes deliverables/ui_verification_report.md.

    python scripts/verify_ui.py

Starts the app on port 8599 and checks, in a REAL browser: the normal, infeasible, judge-challenge,
trade-off, stale-result and presentation-mode flows; layout at five viewport widths (horizontal overflow,
broken icon-font text, console errors); keyboard focus ring; and compares the numbers the UI shows with the
pre-redesign baseline (deliverables/pre_redesign_baseline.json). Nothing is mocked; every line of the
report is a measured result of this run.
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_screenshots import ROOT, URL, choose, launch, start_app, wait_run  # noqa: E402

OUT = ROOT / "screenshots" / "responsive"
REPORT = ROOT / "deliverables" / "ui_verification_report.md"
BASELINE = ROOT / "deliverables" / "pre_redesign_baseline.json"
# desktop, common projector sizes (1920x1080, 1280x720, and 125% browser zoom on a 1280x720 projector = 1024x576),
# tablet and phone
WIDTHS = [(1920, 1080), (1600, 1000), (1280, 720), (1024, 576), (768, 1024), (390, 844)]

# Icons are font ligatures: their NAME is always in the DOM, so a text search proves nothing. When the icon
# font is missing the name renders as visible text, i.e. a wide element. Measure rendered width instead.
ICON_JS = """() => {
  const re = /(arrow_right|arrow_drop|keyboard_arrow|keyboard_double|expand_more|expand_less|_arrow_)/;
  const bad = [];
  document.querySelectorAll('span, i, button, summary, div').forEach(el => {
    if (el.children.length === 0 && re.test(el.textContent || '')) {
      const r = el.getBoundingClientRect();
      if (r.width > 40) bad.push(el.textContent.trim() + ':' + Math.round(r.width));
    }
  });
  return bad;
}"""

OVERFLOW_JS = """() => {
  const vw = window.innerWidth;
  const main = document.querySelector('[data-testid="stMain"]') || document.body;
  const over = [];
  main.querySelectorAll('*').forEach(el => {
    const r = el.getBoundingClientRect();
    if (r.width > 0 && r.right > vw + 2 && getComputedStyle(el).position !== 'fixed')
      over.push(el.tagName + ':' + Math.round(r.right));
  });
  return {vw, docW: document.documentElement.scrollWidth, mainSW: main.scrollWidth, mainCW: main.clientWidth,
          over: over.length, sample: over.slice(0, 4)};
}"""

results: list = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append({"check": name, "passed": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (f": {detail}" if detail else ""))


def idle(page, sec: float = 0.5) -> None:
    """Pause, then wait until Streamlit has finished rerunning (twice in a row), however busy the computer is."""
    time.sleep(sec)
    for _ in range(2):
        page.wait_for_function("""() => {
          const a = document.querySelector('[data-testid="stApp"]');
          return a && a.getAttribute('data-test-script-state') === 'notRunning' && !document.querySelector('[data-stale="true"]');
        }""", timeout=60000)
        time.sleep(0.4)


def shows(page, *texts, timeout: float = 20, scope: str = "body") -> bool:
    """True once every text is on the page; gives a busy computer time to draw it, False if it never appears."""
    end = time.time() + timeout
    while time.time() < end:
        body = page.inner_text(scope)          # scope "main" leaves the sidebar out
        if all(t in body for t in texts):
            return True
        time.sleep(0.5)
    return False


def plots(page, n: int, timeout: float = 20) -> bool:
    """True once exactly n charts are on the page."""
    end = time.time() + timeout
    while time.time() < end:
        if page.locator(".js-plotly-plot").count() == n:
            return True
        time.sleep(0.5)
    return False


def settle(page, sec: float = 2.0) -> None:
    page.mouse.move(2, 2)
    page.evaluate("document.activeElement && document.activeElement.blur()")
    page.evaluate("document.fonts.ready")
    idle(page, sec)


def open_more(page) -> None:
    """Expand 'Advanced settings: solver details, trade-off analysis and graphs' in the AI Scheduling Lab."""
    page.get_by_text("solver details, trade-off analysis and graphs", exact=False).first.click()
    time.sleep(1)


def edit_wbgt(page, row: int, value: str) -> None:
    """Edit one cell of the canvas-based WBGT table the way a user does: select, Enter, type, Enter."""
    grid = page.locator("[data-testid=stDataFrame]:visible").first
    grid.wait_for(timeout=20000)
    idle(page, 1.5)
    bb = grid.bounding_box()
    for _ in range(2):          # after a rerun the first click only focuses the canvas; the second selects the cell
        page.mouse.click(bb["x"] + bb["width"] - 70, bb["y"] + 36 + 35 * row + 17)
        idle(page, 0.8)
    page.keyboard.press("Enter")
    time.sleep(0.6)
    page.keyboard.press("Control+a")
    time.sleep(0.2)
    page.keyboard.type(value, delay=80)
    time.sleep(0.4)
    page.keyboard.press("Enter")
    idle(page, 2)


def font_px(page, testid: str) -> float:
    return page.evaluate("(t) => parseFloat(getComputedStyle(document.querySelector(`[data-testid=\"${t}\"]`)).fontSize)",
                         testid)


def open_settings(page) -> None:
    """The settings sidebar is closed by default; open it with its arrow."""
    if page.locator('[data-testid="stSidebar"]').get_attribute("data-collapsed") != "false":
        page.locator('[data-testid="stExpandSidebarButton"]').click()
        page.locator('[data-testid="stSidebar"][data-collapsed="false"]').wait_for(timeout=10000)
        time.sleep(0.8)


def check_flows(page) -> None:
    # 1. four pages render with their key content
    page.get_by_text("Time slots").first.wait_for(timeout=30000)        # wait for the KPI cards to render
    page.get_by_text("Original plan").first.wait_for(timeout=30000)
    body = page.inner_text("body")
    check("Overview renders KPI cards + hypothetical-WBGT notice",
          all(s.lower() in body.lower() for s in ("Time slots", "Original plan", "VALID", "Hypothetical WBGT")), "")
    page.set_viewport_size({"width": 1280, "height": 720})       # typical projector
    settle(page, 1.5)
    body = page.inner_text("body")
    check("Workflow strip shows the five steps (tasks, crews, WBGT, optimise, review) with spelled-out state",
          all(t in body for t in ("Enter tasks", "Set crew availability", "Enter WBGT", "Optimise schedule", "Review results"))
          and "Next" in body and "Waiting" in body)
    hdr = page.evaluate("""() => {
      const n = document.querySelector('.hw-notice').getBoundingClientRect();
      const t = document.querySelector('[data-testid="stTab"]').getBoundingClientRect();
      return {noticeBottom: Math.round(n.bottom), tabsTop: Math.round(t.top)};
    }""")
    check("Header compact: title + subtitle + labels + disclaimer end above 160 px and the tabs "
          "start by 190 px",
          hdr["noticeBottom"] <= 160 and hdr["tabsTop"] <= 190,
          f"notice bottom {hdr['noticeBottom']} px, tabs top {hdr['tabsTop']} px")
    geo = page.evaluate("""() => {
      const rect = e => { const r = e.getBoundingClientRect(); return {l: r.left, r: r.right, t: r.top, b: r.bottom}; };
      const pills = [...document.querySelectorAll('.hw-pill')].map(rect);
              const title = [...document.querySelectorAll('.hw-id')].map(rect);
      const tools = [...document.querySelectorAll('[data-testid="stToolbar"] button, [data-testid="stAppDeployButton"]')]
          .filter(e => e.getBoundingClientRect().width > 0).map(rect);
      const hit = pills.concat(title).filter(p => tools.some(t => p.l < t.r && p.r > t.l && p.t < t.b && p.b > t.t)).length;
      const btn = [...document.querySelectorAll('button')].find(b => b.innerText.includes('Open AI Scheduling Lab'));
      const br = btn ? btn.getBoundingClientRect() : null;
      return {pills: pills.length, overlapping: hit, deployButtons: document.querySelectorAll('[data-testid="stAppDeployButton"]').length,
              btnFound: !!btn, btnBottom: br ? Math.round(br.bottom) : null,
              btnClipped: btn ? [...btn.querySelectorAll('p, span, div')].some(e => e.scrollWidth > e.clientWidth + 1) : null,
              vh: window.innerHeight};
    }""")
    check("Streamlit toolbar buttons do not overlap the title or the three safety labels", geo["pills"] == 3 and geo["overlapping"] == 0,
          f"{geo['pills']} labels, {geo['overlapping']} overlapped, deploy buttons {geo['deployButtons']}")
    check("Overview entry button is visible inside the first 1280x720 screen and not clipped",
          geo["btnFound"] and geo["btnBottom"] <= geo["vh"] and not geo["btnClipped"],
          f"bottom {geo['btnBottom']} of {geo['vh']} px, clipped={geo['btnClipped']}")
    three = all(t in body for t in ("SYNTHETIC DATA", "SIMULATION ONLY", "HUMAN REVIEW REQUIRED"))
    check("All three safety labels still visible in the header", three)
    page.get_by_text("Original plan and data source").click()     # text cards live inside this section
    page.locator(".hw-card p").first.wait_for(timeout=10000)
    open_settings(page)
    check("Settings sidebar opens and offers the dataset reset",
          "Reset to sample dataset" in page.inner_text('[data-testid="stSidebar"]'))
    sizes = page.evaluate("""() => {
      const fs = s => { const e = document.querySelector(s); return e ? parseFloat(getComputedStyle(e).fontSize) : 0; };
      return {caption: fs('[data-testid="stMain"] [data-testid="stCaptionContainer"]'), kpiNote: fs('.hw-kpi .n'),
              sidebarLabel: fs('.hw-side-h'), foot: fs('.hw-foot'),
              cardText: fs('.hw-card p'), section: fs('.hw-section')};
    }""")
    floors = {"caption": 16, "kpiNote": 15, "sidebarLabel": 13, "foot": 14, "cardText": 16,
              "section": 13.5}
    low = {k: v for k, v in sizes.items() if v < floors[k]}
    check("Secondary text meets projector readability floors (px)", not low,
          ", ".join(f"{k} {v:.1f}" for k, v in sizes.items()))
    check("Persistent simulation-only notice + synthetic label visible",
          "Simulation only; site-specific WBGT measurements" in body and "SYNTHETIC DATA" in body)
    page.get_by_role("tab", name="Task Planner").click()
    settle(page, 1.5)
    body = page.inner_text("body")
    check("Task Planner shows validation status + dataset controls",
          "INPUT STATUS" in body.upper() and "STEP 1" in body.upper()
          and "Add a task" in body and "Advanced settings: allow / deny rules, CSV upload and reset" in body)

    # 2. Overview entry point + normal optimisation scenario
    page.get_by_role("tab", name="Operations Overview").click()
    settle(page, 1.5)
    page.get_by_role("button", name="Open AI Scheduling Lab").click()
    page.get_by_role("button", name="Generate Optimised Schedule").wait_for(timeout=15000)
    check("Overview button opens the AI Scheduling Lab tab",
          page.get_by_role("tab", name="AI Scheduling Lab").get_attribute("aria-selected") == "true")
    page.get_by_role("button", name="Generate Optimised Schedule").click()
    wait_run(page, 1)
    settle(page)
    body = page.inner_text("body")
    check("Normal scenario: OPTIMAL badge + 94.9 -> 38.7 (-59.2%), 8 of 8 moved",
          all(s in body for s in ("OPTIMAL", "94.9", "38.7", "59.2%", "8 of 8")))
    check("Proxy-not-risk wording present", "not a measure of risk" in body and "not 'safer'" in body)
    check("Technical solver facts and mathematical graphs are hidden until Advanced settings is opened",
          all(x not in body for x in ("Model size", "Solve time", "Heat vs workload", "Score & trade-off", "Staffing & verification")))
    page.get_by_role("tab", name="Operations Overview").click()
    settle(page, 1.5)
    body = page.inner_text("body")
    check("Workflow strip updates after the run (Optimise done, Review results ready)",
          "Done \u00b7 OPTIMAL" in body and "Ready" in body)
    page.get_by_role("button", name="Open AI Scheduling Lab").click()
    settle(page, 2)
    body = page.inner_text("body")
    check("State preserved across Overview -> Lab navigation (result still shown)",
          "38.7" in body and "94.9" in body and "hidden as stale" not in body)

    # 3. trade-off curve
    open_more(page)
    page.get_by_role("tab", name="Score & trade-off", exact=True).click()
    settle(page, 1.5)
    body = page.inner_text("body")
    check("Trade-off curve + explanation visible",
          "what the curve shows" in body.lower() and "never accepts a higher score" in body
          and page.locator(".js-plotly-plot").count() >= 2)

    # 4. explainability
    page.get_by_role("tab", name="Explainability & EHS Review").click()
    page.get_by_text("T04 ·", exact=False).first.click()
    settle(page, 1.5)
    body = page.inner_text("body")
    check("Explanation card: original/proposed slot + WBGT + workload + contribution + review notice",
          all(s.lower() in body.lower() for s in ("Original assignment", "Proposed assignment", "30.4", "27.2", "Heavy",
                                  "18.4", "5.6", "-12.8", "qualified EHS professional"))
          and "HUMAN REVIEW REQUIRED" in body)
    check("No approve/certify control anywhere", not re.search(r"approve safety|certify|mark as safe", body, re.I))

    # 5. stale-result detection
    page.get_by_role("tab", name="Operations Overview").click()
    page.get_by_text("Midday higher WBGT").click()
    idle(page, 2)
    page.get_by_role("tab", name="AI Scheduling Lab").click()
    settle(page, 1.5)
    body = page.inner_text("body")
    check("Stale detection: old result hidden, warning shown",
          "hidden as stale" in body and "Optimised score" not in body)
    page.get_by_role("button", name="Generate Optimised Schedule").click()
    wait_run(page, 2)
    settle(page)
    check("Recompute after change: midday +2.0 gives 124.9 -> 42.7",
          all(s in page.inner_text("body") for s in ("124.9", "42.7")))

    # 6. infeasible scenario
    page.get_by_role("tab", name="Operations Overview").click()
    page.get_by_text("Infeasible demo: required skill missing").click()
    idle(page, 2)
    page.get_by_role("tab", name="AI Scheduling Lab").click()
    page.get_by_role("button", name="Generate Optimised Schedule").click()
    wait_run(page, 3)
    settle(page)
    body = page.inner_text("body")
    check("Infeasible: INFEASIBLE badge, reasons, no schedule, no UNKNOWN",
          "INFEASIBLE" in body and "no crew has the required skill 'lifting'" in body
          and "Optimised score" not in body and "UNKNOWN" not in body)

    # 7. judge challenge
    page.get_by_role("tab", name="Operations Overview").click()
    page.get_by_text("Original conditions", exact=True).click()
    idle(page, 2)
    page.get_by_role("tab", name="AI Scheduling Lab").click()
    page.get_by_role("button", name="Generate Optimised Schedule").click()
    wait_run(page, 4)
    page.get_by_text("Judge challenge", exact=False).first.click()
    page.get_by_role("combobox", name="Slot", exact=True).wait_for(timeout=15000)
    idle(page, 2)
    choose(page, "Slot", "S4")
    box = page.get_by_label("New hypothetical WBGT (°C)")
    box.fill("35.0")
    box.press("Enter")
    idle(page, 1)
    page.get_by_role("button", name="Apply WBGT change & re-run optimiser").click()
    wait_run(page, 5)
    settle(page)
    body = page.inner_text("body")
    check("Judge WBGT challenge recomputes: 134.9 -> 48.7, impact vs 38.7",
          all(s in body for s in ("134.9", "48.7", "Score without challenge", "38.7", "+10.0")))
    choose(page, "Task", "T04")
    choose(page, "Lock to slot", "S5")
    page.get_by_role("button", name="Lock task & re-run optimiser").click()
    wait_run(page, 6)
    settle(page)
    check("Judge lock T04@S5 recomputes (51.5 scale incl. S4 change = 61.5)", "61.5" in page.inner_text("body"))
    choose(page, "Lock to slot", "S1")
    page.get_by_role("button", name="Lock task & re-run optimiser").click()
    page.get_by_text("Judge-challenge lock T04", exact=False).first.wait_for(timeout=60000)
    settle(page, 1.5)
    body = page.inner_text("body")
    check("Impossible lock: INFEASIBLE with rule reason, no schedule",
          "INFEASIBLE" in body and "loading gate not yet open" in body and "Optimised score" not in body)
    page.get_by_role("button", name="Clear challenge & re-run").click()
    wait_run(page, 8)
    settle(page)
    check("Clear challenge restores 38.7", "38.7" in page.inner_text("body"))

    # 8. presentation mode (hero highlight on a 1280x720 projector) + focus ring
    page.set_viewport_size({"width": 1280, "height": 720})
    page.get_by_role("tab", name="AI Scheduling Lab").click()
    settle(page, 1.5)
    open_settings(page)
    before = font_px(page, "stMetricValue")
    page.get_by_text("Presentation mode").click()
    settle(page, 2.5)
    page.wait_for_selector(".hw-hero", timeout=20000)             # wait for the rerun to finish
    settle(page, 1.0)
    after = font_px(page, "stMetricValue")
    check("Presentation mode enlarges KPI typography, numbers unchanged",
          after > before * 1.4 and "38.7" in page.inner_text("body"), f"{before:.0f}px -> {after:.0f}px")
    hero = page.evaluate("""() => {
      const h = document.querySelector('.hw-hero'); if (!h) return null;
      const r = h.getBoundingClientRect();
      const v = h.querySelector('.stat.main .v');
      return {top: Math.round(r.top), bottom: Math.round(r.bottom), vh: window.innerHeight,
              mainPx: parseFloat(getComputedStyle(v).fontSize), text: h.innerText.replace(/\\s+/g, ' ')};
    }""")
    check("Presentation hero is the central highlight: visible within the first 1280x720 screen",
          hero is not None and hero["bottom"] <= hero["vh"] + 40 and hero["mainPx"] >= 70,
          f"top {hero and hero['top']} bottom {hero and hero['bottom']} of {hero and hero['vh']} px; "
          f"main number {(hero or {}).get('mainPx', 0):.0f}px")
    check("Hero shows the computed numbers + proxy caveat",
          hero is not None and all(t in hero["text"] for t in ("38.7", "94.9", "-59.2%", "8 of 8", "OPTIMAL",
                                                              "proxy", "Not a validated heat-risk assessment")),
          hero["text"][:120] if hero else "")
    page.screenshot(path=str(ROOT / "screenshots" / "09_presentation_mode_lab.png"))
    page.get_by_text("Presentation mode").click()
    settle(page, 1.5)
    page.keyboard.press("Tab")
    btn = page.get_by_role("button", name="Generate Optimised Schedule")
    btn.focus()
    ring = page.evaluate("(el) => getComputedStyle(el).outlineWidth + ' ' + getComputedStyle(el).outlineStyle",
                         btn.element_handle())
    check("Keyboard focus ring visible on primary button", ring.startswith("3px") and "none" not in ring, ring)


def check_redesign(page) -> None:
    # 8b. light industrial redesign: theme, optional IoT panel, WBGT table, guided forms, schedule views
    page.set_viewport_size({"width": 1440, "height": 1000})
    page.goto(URL)
    page.get_by_role("tab", name="WBGT Input").wait_for(timeout=30000)
    page.get_by_text("Original plan").first.wait_for(timeout=30000)
    settle(page, 2.5)
    theme = page.evaluate("""() => ({
      app: getComputedStyle(document.querySelector('.stApp')).backgroundColor,
      side: getComputedStyle(document.querySelector('[data-testid="stSidebar"]')).backgroundColor,
      title: getComputedStyle(document.querySelector('.hw-title')).color,
      primary: getComputedStyle(document.querySelector('[data-testid="stBaseButton-primary"]')).backgroundColor})""")
    check("Light industrial theme: white content, quiet sidebar, navy headings, teal primary button",
          theme["app"] == "rgb(255, 255, 255)" and theme["side"] == "rgb(247, 249, 251)"
          and theme["title"] == "rgb(16, 42, 67)" and theme["primary"] == "rgb(11, 122, 112)", str(theme))
    check("Subtitle shown and no MMC logo or branding implied",
          "Intelligent Work Scheduling for Heat-Exposed Industrial Operations" in page.inner_text("body")
          and page.locator("img").count() == 0)

    # optional IoT panel: default manual, honest 'not connected', nothing fabricated
    open_settings(page)
    page.get_by_text("Environmental data source").click()
    idle(page, 1)
    side = page.inner_text('[data-testid="stSidebar"]')
    check("Settings > Environmental data source: Manual WBGT Input is the default",
          "Manual WBGT Input" in side and "ACTIVE DATA SOURCE" in side.upper(), "")
    check("IoT panel shows the real status: not connected, no device id, no update time, exact no-device message",
          all(t in side for t in ("Not connected", "(none configured)", "(no device data received)",
                                  "No IoT device connected. Manual WBGT input is active.", "Wet Bulb Globe Temperature",
                                  "FUTURE WORK"))
          and not re.search(r"(^|\n)Connected(\n|$)", side))
    page.get_by_text("IoT WBGT Sensor", exact=False).first.click()
    idle(page, 2)
    side = page.inner_text('[data-testid="stSidebar"]')
    check("Selecting the IoT option still reports Not connected with Manual WBGT Input active",
          "SELECTED DATA SOURCE" in side.upper() and "IoT WBGT Sensor" in side and "Manual WBGT Input" in side
          and "Not connected" in side)
    check("Connect button is disabled (no device support)",
          page.get_by_role("button", name="Connect device (not available)").is_disabled())
    page.get_by_role("tab", name="WBGT Input").click()
    settle(page, 2)
    check("WBGT Input tab repeats the no-device message when the IoT option is selected",
          shows(page, "No IoT device connected. Manual WBGT input is active.", "The chart follows as you type.", scope="main"))
    page.get_by_text("Manual WBGT Input", exact=True).first.click()
    idle(page, 2)

    # manual WBGT table: edit one value like a user, label provenance, recompute
    # the table is canvas-drawn (its column names are asserted in tests/test_light_ui.py); here: present, with its source line
    check("WBGT table is shown with the source label 'Synthetic Demonstration'",
          shows(page, "Source: Synthetic Demonstration", "no slots changed by you")
          and page.locator("[data-testid=stDataFrame]:visible").count() == 1)
    edit_wbgt(page, 3, "35.0")                                   # S4: 30.0 -> 35.0
    check("Edited WBGT is labelled user-entered, never a verified measurement",
          shows(page, "Mixed sources: synthetic, user-entered", "1 of 8 slots changed by you", "Changed by you: S4",
                "not verified site measurements"))
    page.get_by_role("tab", name="AI Scheduling Lab").click()
    page.get_by_role("button", name="Generate Optimised Schedule").click()
    wait_run(page, 1)
    settle(page)
    body = page.inner_text("body")
    check("The edited WBGT reaches the optimiser: S4 = 35.0 gives 134.9 -> 48.7 (same as the judge challenge)",
          all(s in body for s in ("134.9", "48.7", "OPTIMAL")))
    # the table itself is canvas-drawn (its column names are asserted in tests/test_light_ui.py); here: it is present and first
    check("Proposed schedule table is shown first, before the secondary experimental-score summary",
          "PROPOSED SCHEDULE" in body.upper() and body.upper().index("PROPOSED SCHEDULE") < body.upper().index("EXPERIMENTAL PLANNING SCORE")
          and page.locator("[data-testid=stDataFrame]:visible").count() >= 1)
    check("Score labelled experimental, not a verified safety improvement",
          "not a verified safety improvement" in body)
    n_plots = page.locator(".js-plotly-plot").count()
    page.get_by_text("Compare Both", exact=True).click()
    idle(page, 2.5)
    check("Schedule views: Compare Both shows current and proposed Gantt charts",
          plots(page, n_plots + 1)
          and all(t in page.inner_text("body") for t in ("CURRENT", "PROPOSED")))
    page.get_by_text("Current Schedule", exact=True).click()
    idle(page, 2)
    check("Schedule views: Current Schedule shows only the original plan",
          plots(page, n_plots) and "CURRENT" in page.inner_text("body"))

    # guided task / crew forms in the real browser
    page.get_by_role("tab", name="Task Planner").click()
    settle(page, 1.5)
    page.get_by_role("button", name="Add a task").click()
    idle(page, 1)
    page.get_by_label("Task name").fill("Crane cable check")
    page.get_by_label("Task name").press("Tab")
    time.sleep(0.5)
    choose(page, "Required skill", "inspection")
    page.get_by_role("button", name="Add task").click()
    page.get_by_text("Added task T11", exact=False).first.wait_for(timeout=20000)
    check("Guided form adds task T11 with visible allow-rules and a success message",
          "Added task T11 (Crane cable check)" in page.inner_text("body"))
    page.keyboard.press("Escape")
    idle(page, 1)
    page.get_by_role("button", name="Add or edit a crew").click()
    idle(page, 1)
    check("Crew guided form offers skills, availability slots and max tasks",
          all(t in page.inner_text("body") for t in ("Skills", "Available time slots", "Max tasks per day")))
    page.get_by_role("tab", name="AI Scheduling Lab").click()
    settle(page, 1.5)
    check("Editing tasks marks the earlier result stale (no stale numbers shown)",
          "hidden as stale" in page.inner_text("body"))


def check_widths(page, widths) -> None:
    # 9. responsive layout at five widths
    for w, h in widths:
        page.set_viewport_size({"width": w, "height": h})
        page.reload()
        page.get_by_role("tab", name="Operations Overview").wait_for(timeout=30000)
        settle(page, 2.5)
        tabs = {"overview": "Operations Overview", "planner": "Task Planner",
                "explain": "Explainability & EHS Review", "lab": "AI Scheduling Lab"}
        for key in ("overview", "planner"):
            page.get_by_role("tab", name=tabs[key]).click()
            settle(page, 1.5)
            page.screenshot(path=str(OUT / f"{w}_{key}.png"))
            m = page.evaluate(OVERFLOW_JS)
            check(f"{w}px {key}: no horizontal page overflow",
                  m["docW"] <= m["vw"] + 2 and m["mainSW"] <= m["mainCW"] + 2,
                  f"doc {m['docW']}/{m['vw']}, main {m['mainSW']}/{m['mainCW']}, wide elements {m['over']}")
            bad = page.evaluate(ICON_JS)
            check(f"{w}px {key}: icons render as icons (no raw icon-name text)", not bad, str(bad[:3]))
        page.get_by_role("tab", name=tabs["lab"]).click()
        page.get_by_role("button", name="Generate Optimised Schedule").click()
        wait_run(page, 1)                                  # a reload starts a fresh session
        settle(page, 2)
        page.screenshot(path=str(OUT / f"{w}_lab.png"))
        m = page.evaluate(OVERFLOW_JS)
        check(f"{w}px lab with results: no horizontal page overflow",
              m["docW"] <= m["vw"] + 2 and m["mainSW"] <= m["mainCW"] + 2,
              f"doc {m['docW']}/{m['vw']}, main {m['mainSW']}/{m['mainCW']}, wide elements {m['over']}")
        check(f"{w}px lab: Optimise button + status visible",
              page.get_by_role("button", name="Generate Optimised Schedule").is_visible()
              and "OPTIMAL" in page.inner_text("body"))
        page.get_by_role("tab", name=tabs["explain"]).click()
        settle(page, 1.5)
        page.screenshot(path=str(OUT / f"{w}_explain.png"))
        bad = page.evaluate(ICON_JS)
        check(f"{w}px explain: icons render as icons (no raw icon-name text)", not bad, str(bad[:3]))


PARTS = {"flows": (check_flows, ()), "redesign": (check_redesign, ()),
         "widths-a": (check_widths, (WIDTHS[:2],)), "widths-b": (check_widths, (WIDTHS[2:4],)),
         "widths-c": (check_widths, (WIDTHS[4:],))}


def run_part(name: str) -> tuple:
    """Run one independent part in its own browser. Returns (results, console errors)."""
    from playwright.sync_api import sync_playwright

    fn, args = PARTS[name]
    errors: list = []
    results.clear()
    with sync_playwright() as p:
        browser = launch(p)
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        try:
            page.goto(URL)
            page.get_by_role("tab", name="Operations Overview").wait_for(timeout=30000)
            settle(page)
            fn(page, *args)
        except Exception as e:  # noqa: BLE001  a crash is a failed check, never a silent gap
            check(f"Part '{name}' ran to the end", False, " ".join(str(e).split())[:300])
        browser.close()
    return list(results), errors


def main() -> None:
    from concurrent.futures import ProcessPoolExecutor

    OUT.mkdir(parents=True, exist_ok=True)
    console_errors: list = []
    proc = start_app()
    try:
        with ProcessPoolExecutor(len(PARTS)) as pool:
            for part_results, errors in pool.map(run_part, PARTS):
                results.extend(part_results)
                console_errors.extend(errors)
    finally:
        proc.terminate()

    benign = [e for e in console_errors if "favicon" in e.lower() or "manifest" in e.lower()]
    real = [e for e in console_errors if e not in benign]
    check("No JavaScript console errors during the whole session", not real, "; ".join(real[:3]))

    # numbers vs pre-redesign baseline (evaluation recomputed by the current code)
    ev = json.loads((ROOT / "deliverables" / "evaluation_results.json").read_text(encoding="utf-8"))
    base = json.loads(BASELINE.read_text(encoding="utf-8"))
    keys = ("baseline_score_units", "optimised_score_units", "pct_change", "solver_status", "tasks_moved")
    bmap = {r["case"]: r for r in base["results"]}
    diffs = []
    for r in ev["results"]:
        b = bmap.get(r["case"])
        if b is None:
            continue                                   # new cases added after the baseline
        for k in keys:
            if b.get(k) != r.get(k):
                diffs.append(f"{r['case']}: {k} {b.get(k)} -> {r.get(k)}")
    check(f"Evaluation numbers identical to pre-redesign baseline ({len(bmap)} cases x {len(keys)} fields)",
          not diffs, "; ".join(diffs[:3]))

    passed = sum(r["passed"] for r in results)
    lines = ["# UI verification report (real browser)", "",
             "> **SYNTHETIC DATA — NOT MMC DATA.** Simulation only; site-specific WBGT measurements and qualified "
             "EHS review required before operational use.", "",
             "Generated by `scripts/verify_ui.py` (Playwright driving the installed Edge/Chrome against a live "
             "Streamlit server). Every line is a measured result of this run.", "",
             f"**{passed} of {len(results)} checks passed.**", "",
             "| # | Check | Result | Detail |", "|---|---|---|---|"]
    for i, r in enumerate(results, 1):
        lines.append(f"| {i} | {r['check']} | {'PASS' if r['passed'] else '**FAIL**'} | {r['detail']} |")
    lines += ["", f"Viewport widths tested: {', '.join(str(w) for w, _ in WIDTHS)} px. Screenshots: "
              "`screenshots/responsive/`.", ""]
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n{passed}/{len(results)} checks passed -> {REPORT.relative_to(ROOT)}")
    if passed != len(results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
