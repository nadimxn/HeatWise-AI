"""Build deliverables/HeatWise_AI_Final_10_Slide_Pitch.pptx (exactly 10 slides, editable, with native transitions and animations).

    python scripts/capture_pitch_screenshots.py     # real screenshots of the Light Industrial UI (once)
    python scripts/build_final_pitch.py             # then export the PDF with PowerPoint (see scripts/export_pitch_pdf.ps1)

Inputs: real screenshots (deliverables/pitch_assets/shots), stock photos (deliverables/pitch_assets/photos, credits in
PHOTO_CREDITS.md) and the verified synthetic results (deliverables/evaluation_results.json). Nothing about the application is changed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docgen_common import SUBMISSION_DATE, TEAM_NAME  # noqa: E402
from pitch_kit import (BODY_FONT, CHARCOAL, CYAN, HEAD_FONT, MUTED, OFFWHITE, ORANGE, STEEL, WHITE, YELLOW,  # noqa: E402
                       add_animations, add_transition, crop_image, grad_rect, group, line, notes, pic, rect, set_background, txt)

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "deliverables" / "pitch_assets"
SHOTS, PHOTOS, ICONS = ASSETS / "shots", ASSETS / "photos", ASSETS / "icons"
OUT = ROOT / "deliverables" / "HeatWise_AI_Final_10_Slide_Pitch.pptx"
W, H = 13.333, 7.5

# ---------------------------------------------------------------------------- verified facts (read, never typed)
R = json.loads((ROOT / "deliverables" / "evaluation_results.json").read_text(encoding="utf-8"))
SC = next(r for r in R["results"] if r["case"] == "Showcase: original conditions")
ORIG, OPT, PCT = SC["baseline_score_units"], SC["optimised_score_units"], abs(SC["pct_change"])
assert (ORIG, OPT, round(PCT, 1)) == (94.9, 38.7, 59.2) and SC["solver_status"] == "OPTIMAL", "showcase result changed"
MEMBERS = "S M NADIM MAHMUD (Leader)  ·  Moe Thuzar Win  ·  Hnin Shwe Yee Htun"

# ------------------------------------------------------------------------------------------------- icons
ICON_SVG = {
    "thermometer": '<path d="M14 14.76V3.5a2.5 2.5 0 0 0-5 0v11.26a4.5 4.5 0 1 0 5 0z"/>',
    "clipboard": '<path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><rect x="8" y="2" width="8" height="4" rx="1"/><path d="M9 12h6M9 16h4"/>',
    "users": '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "calendar": '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    "zap": '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
    "download": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><path d="M12 15V3"/>',
    "activity": '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>',
    "repeat": '<polyline points="17 1 21 5 17 9"/><path d="M3 11V9a4 4 0 0 1 4-4h14"/><polyline points="7 23 3 19 7 15"/><path d="M21 13v2a4 4 0 0 1-4 4H3"/>',
    "eye": '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>',
    "message": '<path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/>',
    "sun": '<circle cx="12" cy="12" r="5"/><path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="M9 12l2 2 4-4"/>',
    "cpu": '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/>',
    "layers": '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
    "check": '<polyline points="20 6 9 17 4 12"/>',
}


def build_icons() -> None:
    """Render the vector icons to transparent PNGs (white and charcoal strokes) with the installed Edge/Chrome via Playwright."""
    todo = [(n, c) for n in ICON_SVG for c in ("white", "charcoal") if not (ICONS / f"{n}_{c}.png").exists()]
    if not todo:
        return
    from playwright.sync_api import sync_playwright
    from capture_screenshots import launch
    ICONS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = launch(p)
        page = browser.new_page(viewport={"width": 512, "height": 512})
        for n, c in todo:
            stroke = "#FFFFFF" if c == "white" else "#171D24"
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 24 24" fill="none" stroke="{stroke}" '
                   f'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">{ICON_SVG[n]}</svg>')
            page.set_content(f"<html><body style='margin:0;background:transparent'>{svg}</body></html>")
            page.screenshot(path=str(ICONS / f"{n}_{c}.png"), omit_background=True)
        browser.close()


def icon(slide, name, color, cx, cy, d):
    return slide.shapes.add_picture(str(ICONS / f"{name}_{color}.png"), Inches(cx - d / 2), Inches(cy - d / 2), Inches(d), Inches(d))


# ----------------------------------------------------------------------------------------------- shared parts
def new_slide(prs, bg):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(s, bg)
    return s


def kicker(s, text, x=0.7, y=0.5, color=ORANGE, text_color=CHARCOAL):
    w = 0.42 + len(text) * 0.118
    chip = rect(s, x, y, w, 0.36, fill=color, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.18)
    t = txt(s, x, y + 0.04, w, 0.3, text, size=12, bold=True, color=text_color, align=PP_ALIGN.CENTER, spc=200)
    return group(s, [chip, t], name="Kicker")


def headline(s, text, y=0.98, size=38, color=CHARCOAL, w=12.0, h=1.3, x=0.7):
    return txt(s, x, y, w, h, text, size=size, bold=True, color=color, font=HEAD_FONT, name="Headline")


def footer(s, n, dark=False):
    c = "A9B2BB" if dark else MUTED
    txt(s, 0.7, 7.08, 8, 0.28, f"HeatWise AI  ·  MMC Upstart 2026 Catalyst  ·  {TEAM_NAME}", size=11, color=c, name="Footer")
    txt(s, 11.7, 7.08, 0.95, 0.28, f"{n} / 10", size=11, color=c, align=PP_ALIGN.RIGHT, name="Page")


def finish(s, steps=None, transition="fade"):
    add_transition(s, transition)
    if steps:
        add_animations(s, steps)


def A(shape, effect="fade", dur=600, delay=0):
    return dict(shape=shape, effect=effect, dur=dur, delay=delay)


# ---------------------------------------------------------------------------- speaker notes (~150 words per minute, about 10 minutes)
NOTES = {
    1: "[TIME 0:40]\n"
       "Good morning, honourable judges, and thank you for having us.\n"
       "We are Team Unicorn from Albukhary International University. Our team leader is S M Nadim Mahmud, and our members are Moe Thuzar Win and Hnin Shwe Yee Htun.\n"
       "Our project is called HeatWise AI. In one sentence: it helps industrial planners organise outdoor work when the heat changes, and it explains every decision it makes.\n"
       "Our theme is AI with Purpose. In the next ten minutes, we will show you the real problem, our solution, and a working prototype that we have already built. Let us begin.",
    2: "[TIME 1:00]\n"
       "Let us start with the real problem. Many industrial jobs happen outdoors, for example at ports, logistics yards and construction sites. Workers there face changing heat during the day. Some hours are cooler, and some hours are much hotter.\n"
       "The work itself is also different. Moving heavy cargo needs much more physical effort than a light inspection.\n"
       "And the manager has more things to think about. There are deadlines. There are crews with different skills, and not every crew is available all day. There are also operating rules about what can be done, and when.\n"
       "So we see three challenges: changing heat conditions, different workloads, and complex work scheduling.\n"
       "The key message is simple: industrial work planning must consider the heat and the operation together, not one without the other.",
    3: "[TIME 1:00]\n"
       "Why do companies need a better solution? Let us look at a very simple example.\n"
       "Imagine a heavy cargo loading task is planned in the hottest period of the day. A planner may think: easy, let us move it earlier.\n"
       "But before moving it, the planner must ask four questions. Number one: is the crew available at that time? Number two: can the deadline still be met? Number three: is the new time allowed by the rules? Number four: will another task be affected?\n"
       "On the right you can see why this is hard. In this example, the earlier time is already busy for the crew. Another time is not allowed. And a different task has a deadline coming soon.\n"
       "So moving just one task can change the whole schedule. A better work plan must consider the whole operation. This picture is only a simple example; it is not project data.",
    4: "[TIME 1:00]\n"
       "This is our solution: HeatWise AI. We designed it to make industrial work planning simpler. It has three parts.\n"
       "First, Plan. The user enters the tasks, the crews, the heat values called WBGT, and the scheduling rules. WBGT stands for Wet Bulb Globe Temperature, a common way to describe heat at work.\n"
       "Second, Optimise. With one click, the system uses AI-based optimisation to create an alternative work schedule that follows the rules.\n"
       "Third, Explain. The user can compare the original assignments with the proposed ones, and understand why each change was made. We believe this is very important, because a plan that nobody can understand is a plan that nobody will trust.\n"
       "So it is one system, with clear scheduling decisions.",
    5: "[TIME 1:00]\n"
       "Where could HeatWise AI be useful? The same planning challenge exists in many industries.\n"
       "First, ports and container terminals, for cargo handling, yard operations and outdoor maintenance. Second, logistics and storage yards, for loading, unloading and moving materials. Third, construction and infrastructure, where outdoor work can sometimes be rescheduled.\n"
       "We also see potential in manufacturing facilities, and in semiconductor and high-tech facilities, for heat-exposed utility, facility-maintenance and support tasks.\n"
       "Please note two things. These are potential applications only. We do not have customers, and we have not deployed this anywhere. And HeatWise AI is useful only where the work can really be rescheduled within its rules. Not every activity in a factory or a high-tech facility can be moved. The photos on this slide are illustrative stock photos.",
    6: "[TIME 1:00]\n"
       "Now, how does it work? We designed it to be simple, in five steps.\n"
       "Step one: enter tasks. The user adds the work activities, how heavy each task is, and the time restrictions.\n"
       "Step two: update crews. The user enters which teams are available, what skills they have, and their scheduling limits.\n"
       "Step three: enter WBGT. The user provides the heat value for each time slot.\n"
       "Step four: generate the schedule. With one click, the system calculates a proposed work plan.\n"
       "Step five: review and export. The user can see the task assignments, read the explanations, and export the results.\n"
       "One important point. In our prototype, the user provides the WBGT values. We do not use live weather data, and we do not claim to have working sensors. Those are ideas for the future.",
    7: "[TIME 1:30]\n"
       "This is the most important slide for us. HeatWise AI is not only an idea. We have built a working application, and all the pictures here are real screenshots of it.\n"
       "The large picture on the left is the operations dashboard. At the top, you can see the five-step workflow. Below it you can see the number of time slots, tasks and crews, and whether the original plan is valid. This is our professional planning view.\n"
       "On the right, the first picture shows the task and crew planner. The user can edit tasks and crews in simple tables, and add or remove them with guided forms. This is easy data entry.\n"
       "The second picture shows manual WBGT input. The user simply types the heat value for each hour, and the system shows where the values came from.\n"
       "The third picture shows the main button: Generate Optimised Schedule. With one click, the system creates a proposed plan. That is one-click scheduling.\n"
       "All of this data is synthetic demonstration data. It is not real company data. The point is that the system really works, from data entry to a proposed schedule.",
    8: "[TIME 1:30]\n"
       "Now let us look at real output from our system. On the left is the current schedule, the original plan. On the right is the proposed schedule created by HeatWise AI.\n"
       "In the current plan, many tasks sit together in the same middle part of the day. In the proposed plan, the tasks are placed differently, and the new schedule still follows the rules: the right crew, the right skills, the time windows, and the restrictions.\n"
       "We also calculate an experimental planning score, which combines each task's effort level with the heat of its time slot. In our synthetic demonstration, the original plan scores 94.9. The proposed plan scores 38.7. That is a 59.2 percent relative reduction of this score.\n"
       "Please be careful how we describe this. It is a demonstration with synthetic data. It is a change in an experimental planning score. It is not a measured improvement in worker safety.\n"
       "The key message is this: HeatWise AI generates and explains alternative schedules while following defined rules.",
    9: "[TIME 1:10]\n"
       "Why could industrial companies benefit? We see four values.\n"
       "First, easier replanning. When conditions change, planners can explore alternative schedules quickly. Second, better planning visibility. Planners can see tasks, crews and assignments clearly in one place.\n"
       "Third, explainable decisions. They can understand why a task was moved, so they can discuss it with supervisors and safety reviewers. Fourth, heat-aware planning. The system considers WBGT conditions together with the operating rules.\n"
       "At the bottom, you can see what is working today and what is future work. Today, we have a working prototype that plans with user-entered or synthetic WBGT values. In the future, we would like to use real site-specific WBGT measurements, add optional IoT sensor integration, run an industrial pilot test, and model longer tasks and work-rest cycles. These are future ideas. They are not built yet.\n"
       "And we do not claim any cost savings, injury reduction or productivity gains. We present a practical decision-support tool with development potential.",
    10: "[TIME 0:30]\n"
        "To conclude: HeatWise AI helps industrial planners explore alternative work schedules, understand the changes, and make better-informed planning decisions.\n"
        "Plan smarter. Adapt faster. Explain every decision.\n"
        "One last important point: a qualified human safety review is essential before any real-world use. HeatWise AI supports planners; it does not replace safety professionals.\n"
        "Thank you very much for your time. We are happy to answer your questions.",
}


# ------------------------------------------------------------------------------------------------------ slides
def slide1(prs):
    s = new_slide(prs, CHARCOAL)
    photo = pic(s, PHOTOS / "pexels-3057960.jpg", 0, 0, W, H, focus=(0.5, 0.42), name="Hero photo")
    grad_rect(s, 0, 0, W, H, [(0, CHARCOAL, 90), (42, CHARCOAL, 58), (78, CHARCOAL, 18), (100, CHARCOAL, 0)], angle=0, name="Hero overlay")
    grad_rect(s, 0, 5.2, W, 2.3, [(0, CHARCOAL, 0), (100, CHARCOAL, 80)], angle=90, name="Footer overlay")
    bar = rect(s, 0.45, 1.75, 0.08, 3.95, fill=ORANGE, name="Accent bar")
    kick = txt(s, 0.8, 0.7, 10, 0.35, "MMC UPSTART 2026 CATALYST  ·  AI WITH PURPOSE", size=14, bold=True, color=YELLOW, spc=300, name="Kicker")
    title = txt(s, 0.8, 1.55, 10.5, 1.75, [[("HeatWise", {"color": WHITE}), (" AI", {"color": ORANGE})]], size=100, bold=True,
                font=HEAD_FONT, name="Title")
    cyan = rect(s, 0.8, 3.5, 1.6, 0.09, fill=CYAN, name="Cyan line")
    sub = txt(s, 0.8, 3.78, 8.6, 1.05, "Smarter Work Planning for Heat-Exposed Industries", size=30, bold=True, color=WHITE, name="Subtitle")
    pill = rect(s, 0.8, 5.0, 9.4, 0.72, fill=ORANGE, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.36, name="Tagline pill")
    tag = txt(s, 0.8, 5.0, 9.4, 0.72, "Protect Workers. Plan Smarter. Explain Every Decision.", size=20, bold=True, color=CHARCOAL,
              align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, name="Tagline")
    tagline = group(s, [pill, tag], name="Tagline")
    f1 = txt(s, 0.8, 6.45, 9, 0.4, "MMC Upstart 2026 Catalyst  |  Team Unicorn", size=18, bold=True, color=WHITE, name="Footer line 1")
    f2 = txt(s, 0.8, 6.9, 12, 0.3, f"Albukhary International University  ·  {MEMBERS}", size=12, color="D5DBE0", name="Footer line 2")
    notes(s, NOTES[1])
    finish(s, [[A(photo, "fade", 1400)], [A(bar, "fade", 400), A(kick, "fade", 600)], [A(title, "wipe_left", 900)],
               [A(cyan, "wipe_left", 400), A(sub, "fade", 700)], [A(tagline, "wipe_left", 700)], [A(f1, "fade", 600), A(f2, "fade", 600)]])


def slide2(prs):
    s = new_slide(prs, OFFWHITE)
    kicker(s, "THE REAL PROBLEM")
    hd = headline(s, "When Heat Rises, Work Planning Gets Harder")
    body = txt(s, 0.7, 2.45, 6.2, 1.5, "Outdoor industrial teams work under changing heat. Some tasks need more physical effort than others, "
               "and managers must still respect deadlines, crew availability and operating rules.", size=19, color=STEEL, name="Body", line_spacing=1.05)
    bar = rect(s, 0.7, 4.12, 0.08, 0.62, fill=ORANGE)
    msg = txt(s, 0.95, 4.1, 5.9, 0.7, "Industrial work planning must consider both environmental heat and operational needs.", size=17, bold=True,
              color=CHARCOAL, name="Main message")
    mg = group(s, [bar, msg], name="Main message")
    back = rect(s, 7.75, 2.65, 5.0, 2.25, fill=ORANGE, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.15, name="Photo accent")
    photo = pic(s, PHOTOS / "pexels-8961030.jpg", 7.45, 2.4, 5.0, 2.3, rounded=True, focus=(0.5, 0.5), name="Photo: engineers on an outdoor site")
    cards = []
    spec = [("Changing Heat Conditions", "Hot and cooler periods change during the day.", ORANGE, "thermometer"),
            ("Different Workloads", "A heavy lift is not the same as a light inspection.", YELLOW, "activity"),
            ("Complex Work Scheduling", "Deadlines, crews and rules must all fit together.", CYAN, "calendar")]
    for i, (t, d, col, ic) in enumerate(spec):
        x = 0.7 + i * 4.07
        bg = rect(s, x, 5.05, 3.8, 1.85, fill=col, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.18, shadow=True)
        ring = rect(s, x + 0.28, 5.33, 0.8, 0.8, fill=CHARCOAL, kind=MSO_SHAPE.OVAL)
        ico = icon(s, ic, "white", x + 0.68, 5.73, 0.46)
        tt = txt(s, x + 1.3, 5.3, 2.35, 0.85, t, size=20, bold=True, color=CHARCOAL, font=HEAD_FONT, anchor=MSO_ANCHOR.MIDDLE)
        dd = txt(s, x + 0.3, 6.28, 3.3, 0.55, d, size=14, color=CHARCOAL)
        cards.append(group(s, [bg, ring, ico, tt, dd], name=f"Challenge card {i + 1}"))
    footer(s, 2)
    notes(s, NOTES[2])
    finish(s, [[A(hd, "fade", 700)], [A(body, "fade", 700)], [A(photo, "wipe_left", 900), A(back, "fade", 900)], [A(mg, "fade", 600)],
               [A(cards[0], "fade", 600)], [A(cards[1], "fade", 600)], [A(cards[2], "fade", 600)]])


def slide3(prs):
    s = new_slide(prs, WHITE)
    kicker(s, "WHY A BETTER SOLUTION")
    hd = headline(s, "Moving One Task Can Affect the Entire Schedule", size=36)
    body = txt(s, 0.7, 2.4, 4.9, 1.65, "Imagine heavy cargo loading is planned in the hottest period. Moving it earlier sounds easy. "
               "But the planner must check the whole operation first.", size=18, color=STEEL, line_spacing=1.05, name="Body")
    checks = []
    for i, (q, col) in enumerate([("Is the crew available?", ORANGE), ("Can the deadline be met?", CYAN),
                                  ("Is the new time allowed?", YELLOW), ("Will another task be affected?", ORANGE)]):
        y = 3.95 + i * 0.55
        c = rect(s, 0.7, y, 0.44, 0.44, fill=col, kind=MSO_SHAPE.OVAL)
        n = txt(s, 0.7, y, 0.44, 0.44, str(i + 1), size=15, bold=True, color=CHARCOAL, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, font=HEAD_FONT)
        t = txt(s, 1.3, y, 4.2, 0.44, q, size=17, bold=True, color=CHARCOAL, anchor=MSO_ANCHOR.MIDDLE)
        checks.append(group(s, [c, n, t], name=f"Check {i + 1}"))
    # --- illustrative schedule (shapes only; an example, not project data)
    panel = rect(s, 5.95, 2.3, 6.75, 3.85, fill=OFFWHITE, line="DDE2E6", kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.16, name="Example panel")
    tag = rect(s, 6.15, 2.45, 2.2, 0.32, fill=CHARCOAL, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.16)
    tagt = txt(s, 6.15, 2.49, 2.2, 0.26, "SIMPLE EXAMPLE", size=11, bold=True, color=WHITE, align=PP_ALIGN.CENTER, spc=150)
    gx, gy, cw = 7.55, 3.0, 0.6
    hours = [txt(s, gx + i * cw, gy, cw, 0.28, f"{9 + i}:00", size=10, color=MUTED, align=PP_ALIGN.CENTER) for i in range(8)]
    lanes = []
    for i, name in enumerate(["Crew A", "Crew B", "Crew C"]):
        y = gy + 0.4 + i * 0.85
        band = rect(s, 6.15, y, 6.35, 0.72, fill=WHITE if i % 2 == 0 else "ECEFF1", kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08)
        lab = txt(s, 6.3, y + 0.2, 1.1, 0.3, name, size=13, bold=True, color=STEEL)
        lanes.append(group(s, [band, lab], name=f"Lane {name}"))

    def bar(slot, span, lane, label, fill, dash=False, tcol=CHARCOAL, dy=0.0, alpha=None, left=False):
        x, y = gx + slot * cw + 0.03, gy + 0.4 + lane * 0.85 + 0.1 + dy
        b = rect(s, x, y, span * cw - 0.06, 0.52, fill=None if dash else fill, line=fill if dash else None, lw=2, dash=dash,
                 kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08, shadow=not dash)
        t = txt(s, x + (0.1 if left else 0), y, span * cw - 0.06 - (0.1 if left else 0), 0.52, label, size=11, bold=True, color=tcol,
                align=PP_ALIGN.LEFT if left else PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, check=False)
        return group(s, [b, t], name=f"Bar {label}")

    insp = bar(0, 3, 0, "Inspection", CYAN, left=True)
    maint = bar(2, 2, 1, "Maintenance", YELLOW)
    block = bar(0, 2, 1, "Not allowed", "9AA5AE", tcol=WHITE)
    pallet = bar(4, 2, 2, "Pallet loading", CYAN)
    ghost = bar(4, 1, 0, "Heavy", ORANGE, dash=True, tcol=ORANGE)
    moved = bar(2, 1, 0, "Heavy", ORANGE, tcol=CHARCOAL)
    arrow = line(s, gx + 4 * cw + 0.03, gy + 0.4 + 0.36, gx + 3 * cw + 0.04, gy + 0.4 + 0.36, color=ORANGE, lw=2.5, arrow=True, name="Move arrow")
    badge1 = rect(s, gx + 2 * cw + 0.15, gy + 0.4 - 0.12, 0.3, 0.3, fill=YELLOW, kind=MSO_SHAPE.OVAL)
    badge1t = txt(s, gx + 2 * cw + 0.15, gy + 0.4 - 0.12, 0.3, 0.3, "!", size=13, bold=True, color=CHARCOAL, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    call1 = txt(s, gx + 5 * cw + 0.12, gy + 0.4 + 0.12, 1.8, 0.5, "Crew already busy", size=12, bold=True, color=ORANGE, anchor=MSO_ANCHOR.MIDDLE)
    call2 = txt(s, gx + 4 * cw + 0.1, gy + 0.4 + 0.85 + 0.12, 2.2, 0.5, "Time not allowed", size=12, bold=True, color=MUTED, anchor=MSO_ANCHOR.MIDDLE)
    flag = line(s, gx + 6 * cw, gy + 0.4 + 1.7 + 0.05, gx + 6 * cw, gy + 0.4 + 1.7 + 0.67, color=ORANGE, lw=2.5, dash=True, name="Deadline")
    call3 = txt(s, gx + 6 * cw + 0.08, gy + 0.4 + 1.7 + 0.14, 1.2, 0.5, "Deadline", size=12, bold=True, color=ORANGE, anchor=MSO_ANCHOR.MIDDLE)
    legend = txt(s, 6.15, 5.84, 6.3, 0.26, "A simple example, not project data. Orange: heavy task.", size=11, color=MUTED)
    bottom = rect(s, 0.7, 6.38, 11.93, 0.58, fill=YELLOW, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.29, name="Main message bar")
    bt = txt(s, 0.7, 6.38, 11.93, 0.58, "A better work plan must consider the whole operation.", size=21, bold=True, color=CHARCOAL, align=PP_ALIGN.CENTER,
             anchor=MSO_ANCHOR.MIDDLE, font=HEAD_FONT)
    msg = group(s, [bottom, bt], name="Main message")
    footer(s, 3)
    notes(s, NOTES[3])
    steps = [[A(hd, "fade", 700)], [A(body, "fade", 700)]] + [[A(c, "fade", 400)] for c in checks]
    steps += [[A(panel, "fade", 500), A(tag, "fade", 500), A(tagt, "fade", 500)] + [A(h, "fade", 500) for h in hours] + [A(l, "fade", 500) for l in lanes]]
    steps += [[A(insp, "wipe_left", 500), A(maint, "wipe_left", 500), A(pallet, "wipe_left", 500), A(block, "fade", 500)],
              [A(ghost, "fade", 500)], [A(arrow, "wipe_left", 600), A(moved, "wipe_left", 600)],
              [A(badge1, "fade", 400), A(badge1t, "fade", 400), A(call1, "fade", 400), A(call2, "fade", 400), A(flag, "fade", 400), A(call3, "fade", 400), A(legend, "fade", 400)],
              [A(msg, "fade", 700)]]
    finish(s, steps)


def slide4(prs):
    s = new_slide(prs, CHARCOAL)
    rect(s, 10.3, -0.9, 4.5, 4.5, fill=ORANGE, kind=MSO_SHAPE.OVAL, alpha=14, name="Decor 1")
    rect(s, -1.2, 5.6, 3.6, 3.6, fill=CYAN, kind=MSO_SHAPE.OVAL, alpha=14, name="Decor 2")
    kicker(s, "OUR SOLUTION", color=YELLOW)
    hd = txt(s, 0.7, 0.98, 11.5, 0.95, "Meet HeatWise AI", size=54, bold=True, color=WHITE, font=HEAD_FONT, name="Headline")
    sub = txt(s, 0.7, 1.95, 11.5, 0.5, "Industrial Work Planning Made Simpler", size=24, bold=True, color=YELLOW, name="Subtitle")
    cards, arrows = [], []
    spec = [("PLAN", "Enter tasks, crews, WBGT values, and scheduling rules.", ORANGE, "clipboard"),
            ("OPTIMISE", "Generate an alternative work schedule using AI-based optimisation.", CYAN, "zap"),
            ("EXPLAIN", "Compare task assignments and understand why changes were made.", YELLOW, "message")]
    for i, (t, d, col, ic) in enumerate(spec):
        x = 0.7 + i * 4.23
        bg = rect(s, x, 2.85, 3.65, 3.1, fill=col, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.2, shadow=True)
        ring = rect(s, x + 0.35, 3.15, 1.05, 1.05, fill=CHARCOAL, kind=MSO_SHAPE.OVAL)
        ico = icon(s, ic, "white", x + 0.875, 3.675, 0.6)
        tt = txt(s, x + 0.35, 4.4, 3.0, 0.6, t, size=32, bold=True, color=CHARCOAL, font=HEAD_FONT)
        dd = txt(s, x + 0.35, 5.0, 3.0, 0.9, d, size=16, color=CHARCOAL)
        cards.append(group(s, [bg, ring, ico, tt, dd], name=f"Solution card {t}"))
        if i < 2:
            arrows.append(rect(s, x + 3.7, 4.2, 0.45, 0.5, fill=WHITE, kind=MSO_SHAPE.CHEVRON, name="Arrow"))
    msg_bar = rect(s, 0.7, 6.3, 0.09, 0.6, fill=ORANGE)
    msg = txt(s, 0.95, 6.28, 11, 0.65, "One System. Clear Scheduling Decisions.", size=30, bold=True, color=WHITE, font=HEAD_FONT, anchor=MSO_ANCHOR.MIDDLE)
    mg = group(s, [msg_bar, msg], name="Main message")
    footer(s, 4, dark=True)
    notes(s, NOTES[4])
    finish(s, [[A(hd, "fade", 700), A(sub, "fade", 700, 200)], [A(cards[0], "fade", 600)], [A(arrows[0], "wipe_left", 400)], [A(cards[1], "fade", 600)],
               [A(arrows[1], "wipe_left", 400)], [A(cards[2], "fade", 600)], [A(mg, "fade", 700)]])


def slide5(prs):
    s = new_slide(prs, OFFWHITE)
    kicker(s, "WHERE IT FITS")
    hd = headline(s, "One Planning Challenge. Many Industrial Applications.", size=34, h=1.2)
    spec = [("Ports & Container Terminals", "Cargo handling, yard operations, and outdoor maintenance.", "pexels-37914074.jpg", ORANGE, (0.5, 0.5)),
            ("Logistics & Storage Yards", "Outdoor loading, unloading, and material movement.", "pexels-27099094.jpg", CYAN, (0.5, 0.5)),
            ("Construction & Infrastructure", "Reschedulable outdoor construction and maintenance.", "pexels-28196526.jpg", YELLOW, (0.5, 0.35)),
            ("Manufacturing Facilities", "Suitable heat-exposed outdoor and facility-support operations.", "pexels-11765539.jpg", ORANGE, (0.5, 0.5)),
            ("Semiconductor & High-Tech Facilities", "Suitable heat-exposed utility, facility-maintenance, and support tasks.", "pexels-5118462.jpg", CYAN, (0.5, 0.5))]
    cards = []
    cw, gap, x0, y0 = 2.34, 0.16, 0.5, 2.2
    for i, (t, d, f, col, foc) in enumerate(spec):
        x = x0 + i * (cw + gap)
        bg = rect(s, x, y0, cw, 4.3, fill=WHITE, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.14, shadow=True)
        ph = pic(s, PHOTOS / f, x + 0.08, y0 + 0.08, cw - 0.16, 2.2, rounded=True, focus=foc)
        tab = rect(s, x + 0.08, y0 + 2.3, cw - 0.16, 0.09, fill=col)
        tt = txt(s, x + 0.17, y0 + 2.5, cw - 0.34, 0.76, t, size=14.5, bold=True, color=CHARCOAL, font=HEAD_FONT)
        dd = txt(s, x + 0.17, y0 + 3.3, cw - 0.34, 0.95, d, size=13, color=STEEL)
        cards.append(group(s, [bg, ph, tab, tt, dd], name=f"Industry card {i + 1}"))
    note = txt(s, 0.7, 6.66, 11.9, 0.3, "Potential applications only, not customers or deployments. Relevant where work can be rescheduled within the rules. "
               "Illustrative stock photos.", size=11.5, color=MUTED, name="Note")
    footer(s, 5)
    notes(s, NOTES[5])
    finish(s, [[A(hd, "fade", 700)]] + [[A(c, "wipe_down", 500)] for c in cards] + [[A(note, "fade", 600)]])


def slide6(prs):
    s = new_slide(prs, WHITE)
    kicker(s, "HOW IT WORKS")
    hd = headline(s, "Simple Inputs. Smarter Work Plans.")
    steps_ = [("STEP 1", "Enter Tasks", "Add work activities, workloads, and time restrictions.", ORANGE, "clipboard"),
              ("STEP 2", "Update Crews", "Enter available teams, skills, and scheduling limits.", YELLOW, "users"),
              ("STEP 3", "Enter WBGT", "Provide environmental heat values for each time slot.", CYAN, "thermometer"),
              ("STEP 4", "Generate Schedule", "Click one button to calculate a proposed work plan.", ORANGE, "zap"),
              ("STEP 5", "Review & Export", "View task assignments, explanations, and exportable results.", CYAN, "download")]
    track = line(s, 1.8, 3.15, 11.55, 3.15, color="D5DBE0", lw=4, name="Workflow line")
    items = []
    for i, (k, t, d, col, ic) in enumerate(steps_):
        cx = 1.815 + i * 2.43
        halo = rect(s, cx - 0.82, 2.33, 1.64, 1.64, fill=col, kind=MSO_SHAPE.OVAL, alpha=22)
        circ = rect(s, cx - 0.66, 2.49, 1.32, 1.32, fill=col, kind=MSO_SHAPE.OVAL, shadow=True)
        ico = icon(s, ic, "charcoal", cx, 3.15, 0.66)
        kk = txt(s, cx - 1.1, 4.2, 2.2, 0.3, k, size=12, bold=True, color=ORANGE if col != YELLOW else "B8860B", align=PP_ALIGN.CENTER, spc=250)
        tt = txt(s, cx - 1.15, 4.5, 2.3, 0.7, t, size=20, bold=True, color=CHARCOAL, align=PP_ALIGN.CENTER, font=HEAD_FONT)
        dd = txt(s, cx - 1.1, 5.3, 2.2, 0.95, d, size=14, color=STEEL, align=PP_ALIGN.CENTER)
        items.append(group(s, [halo, circ, ico, kk, tt, dd], name=f"Step {i + 1}"))
    strip = rect(s, 0.7, 6.32, 11.93, 0.62, fill=YELLOW, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.3)
    st_ = txt(s, 0.95, 6.32, 11.45, 0.62, "The user provides the WBGT values. Live weather feeds and IoT sensors are not part of the working prototype.",
              size=14.5, bold=True, color=CHARCOAL, anchor=MSO_ANCHOR.MIDDLE)
    note = group(s, [strip, st_], name="WBGT note")
    footer(s, 6)
    notes(s, NOTES[6])
    finish(s, [[A(hd, "fade", 700), A(track, "wipe_left", 1500)]] + [[A(it, "fade", 500)] for it in items] + [[A(note, "fade", 600)]])


def slide7(prs):
    s = new_slide(prs, OFFWHITE)
    kicker(s, "THE WORKING PROTOTYPE")
    hd = headline(s, "Not Just an Idea. A Working Prototype.", h=0.8)
    crops = SHOTS / "crops"
    crops.mkdir(exist_ok=True)
    c1 = crop_image(SHOTS / "planner_tasks.png", (620, 1085, 2380, 1545), crops / "tile_planner.png")
    c2 = crop_image(SHOTS / "wbgt_input.png", (680, 1190, 3200, 1855), crops / "tile_wbgt.png")
    c3 = crop_image(SHOTS / "lab_result_top.png", (620, 715, 2400, 1180), crops / "tile_generate.png")
    # main screenshot in a white frame
    frame = rect(s, 0.6, 1.9, 7.25, 4.62, fill=WHITE, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.14, shadow=True, name="Main frame")
    top = rect(s, 0.6, 1.9, 7.25, 0.09, fill=ORANGE)
    main = pic(s, SHOTS / "dashboard.png", 0.72, 2.05, 7.01, 4.38, focus=(0.5, 0.0), name="Screenshot: Operations Dashboard")
    cap = rect(s, 0.6, 6.58, 3.45, 0.38, fill=ORANGE, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.19)
    capt = txt(s, 0.6, 6.58, 3.45, 0.38, "Professional Work Planning", size=14, bold=True, color=CHARCOAL, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    srcnote = txt(s, 4.2, 6.62, 3.65, 0.3, "Real screenshots · synthetic demo data", size=11, color=MUTED, align=PP_ALIGN.RIGHT)
    maing = group(s, [frame, top, main, cap, capt, srcnote], name="Main screenshot")
    tiles = []
    spec = [(c1, "Easy Data Entry: tasks and crews", CYAN), (c2, "Easy Data Entry: manual WBGT", CYAN), (c3, "One-Click Scheduling", YELLOW)]
    for i, (img, label, col) in enumerate(spec):
        y = 1.9 + i * 1.7
        fr = rect(s, 8.15, y, 4.55, 1.28, fill=WHITE, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.1, shadow=True)
        bar = rect(s, 8.15, y, 0.09, 1.28, fill=col)
        im = pic(s, img, 8.32, y + 0.08, 4.3, 1.12, focus=(0.0, 0.0))
        lb = txt(s, 8.15, y + 1.32, 4.55, 0.3, label, size=14, bold=True, color=CHARCOAL, name="Caption")
        tiles.append(group(s, [fr, bar, im, lb], name=f"Screenshot tile {i + 1}"))
    notes(s, NOTES[7])
    footer(s, 7)
    finish(s, [[A(hd, "fade", 700)], [A(maing, "wipe_left", 900)]] + [[A(t, "fade", 600)] for t in tiles])


def slide8(prs):
    s = new_slide(prs, CHARCOAL)
    kicker(s, "DEMONSTRATED RESULTS", color=YELLOW)
    hd = txt(s, 0.7, 0.95, 12, 0.75, "From the Current Plan to a Proposed Schedule", size=36, bold=True, color=WHITE, font=HEAD_FONT, name="Headline")
    g1, g2 = SHOTS / "gantt_current.png", SHOTS / "gantt_proposed.png"
    pw, ph_ = 5.69, 5.69 / 2.577
    fh = ph_ + 0.16
    lb1 = rect(s, 0.6, 1.8, 3.7, 0.4, fill=ORANGE, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.2)
    lt1 = txt(s, 0.6, 1.8, 3.7, 0.4, "BEFORE — Current Schedule", size=14, bold=True, color=CHARCOAL, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    f1 = rect(s, 0.6, 2.28, 5.85, fh, fill=WHITE, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12, shadow=True)
    p1 = pic(s, g1, 0.68, 2.36, pw, ph_, name="Gantt: current schedule")
    before = group(s, [lb1, lt1, f1, p1], name="Before")
    lb2 = rect(s, 6.88, 1.8, 3.7, 0.4, fill=CYAN, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.2)
    lt2 = txt(s, 6.88, 1.8, 3.7, 0.4, "AFTER — Proposed Schedule", size=14, bold=True, color=CHARCOAL, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    f2 = rect(s, 6.88, 2.28, 5.85, fh, fill=WHITE, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12, shadow=True)
    p2 = pic(s, g2, 6.96, 2.36, pw, ph_, name="Gantt: proposed schedule")
    after = group(s, [lb2, lt2, f2, p2], name="After")
    arrow = rect(s, 6.47, 3.3, 0.4, 0.5, fill=YELLOW, kind=MSO_SHAPE.CHEVRON, name="Arrow")
    stats = []
    spec = [(f"{ORIG:.1f}", "Original experimental planning score", ORANGE), (f"{OPT:.1f}", "Optimised experimental planning score", CYAN),
            (f"{PCT:.1f}%", "Relative score reduction", YELLOW)]
    big = None
    for i, (v, lab, col) in enumerate(spec):
        x = 0.7 + i * 4.1
        bar = rect(s, x, 4.98, 0.09, 1.2, fill=col)
        nv = txt(s, x + 0.25, 4.84, 3.4, 0.95, v, size=54, bold=True, color=col, font=HEAD_FONT, name=f"Value {v}")
        tl = txt(s, x + 0.25, 5.78, 3.7, 0.55, lab, size=14, color="D5DBE0")
        stats.append((group(s, [bar, nv, tl], name=f"Stat {i + 1}"), nv))
    dis = txt(s, 0.7, 6.42, 12.0, 0.5, [[("Synthetic demonstration. ", {"bold": True, "color": YELLOW}),
                                           ("Experimental planning-score improvement only; not a measured worker-safety improvement.", {"color": "E6EAED"})]],
              size=13.5, name="Disclaimer")
    footer(s, 8, dark=True)
    notes(s, NOTES[8])
    finish(s, [[A(hd, "fade", 700)], [A(before, "wipe_left", 900)], [A(arrow, "wipe_left", 400)], [A(after, "wipe_left", 900)],
               [A(stats[0][0], "fade", 600)], [A(stats[1][0], "fade", 600)], [A(stats[2][0], "fade", 600)],
               [A(stats[1][1], "grow", 700)], [A(dis, "fade", 600)]])


def slide9(prs):
    s = new_slide(prs, OFFWHITE)
    kicker(s, "BUSINESS VALUE")
    hd = headline(s, "Why Industrial Companies Could Benefit", h=0.8)
    spec = [("Easier Replanning", "Explore alternative schedules when conditions change.", ORANGE, "repeat"),
            ("Better Planning Visibility", "See tasks, crews, and work assignments clearly.", CYAN, "eye"),
            ("Explainable Decisions", "Understand why tasks were moved.", YELLOW, "message"),
            ("Heat-Aware Planning", "Consider WBGT conditions alongside operational rules.", ORANGE, "sun")]
    cards = []
    for i, (t, d, col, ic) in enumerate(spec):
        x = 0.7 + i * 3.02
        bg = rect(s, x, 1.95, 2.85, 2.35, fill=WHITE, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.16, shadow=True)
        top = rect(s, x, 1.95, 2.85, 0.1, fill=col)
        ring = rect(s, x + 0.25, 2.2, 0.7, 0.7, fill=col, kind=MSO_SHAPE.OVAL)
        ico = icon(s, ic, "charcoal", x + 0.6, 2.55, 0.4)
        tt = txt(s, x + 0.25, 2.98, 2.4, 0.62, t, size=16, bold=True, color=CHARCOAL, font=HEAD_FONT)
        dd = txt(s, x + 0.25, 3.62, 2.4, 0.66, d, size=13, color=STEEL)
        cards.append(group(s, [bg, top, ring, ico, tt, dd], name=f"Value card {i + 1}"))
    # roadmap: current vs future
    now = rect(s, 0.7, 4.65, 3.3, 1.55, fill=CYAN, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.14)
    nt = txt(s, 0.92, 4.8, 2.9, 0.3, "WORKING TODAY", size=12, bold=True, color=CHARCOAL, spc=200)
    nd = txt(s, 0.92, 5.14, 2.9, 1.0, "A prototype that plans with user-entered or synthetic WBGT values.", size=15, bold=True, color=CHARCOAL)
    today = group(s, [now, nt, nd], name="Current")
    fut_t = txt(s, 4.3, 4.6, 8.3, 0.3, "FUTURE DEVELOPMENT (NOT BUILT YET)", size=12, bold=True, color=ORANGE, spc=200)
    fut = []
    items = ["Real site-specific WBGT measurement", "Optional IoT WBGT sensor integration", "Industrial pilot testing", "Longer tasks and work-rest modelling"]
    for i, t in enumerate(items):
        x = 4.3 + i * 2.1
        b = rect(s, x, 4.98, 1.98, 1.22, fill=WHITE, line=ORANGE, lw=1.75, dash=True, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12)
        n = txt(s, x + 0.12, 5.04, 0.5, 0.3, str(i + 1), size=15, bold=True, color=ORANGE, font=HEAD_FONT)
        tx = txt(s, x + 0.12, 5.34, 1.78, 0.82, t, size=12.5, bold=True, color=CHARCOAL)
        fut.append(group(s, [b, n, tx], name=f"Future {i + 1}"))
    msg = txt(s, 0.7, 6.4, 8.3, 0.4, "A practical decision-support tool with industrial development potential.", size=17, bold=True, color=CHARCOAL, name="Main message")
    nb = txt(s, 0.7, 6.78, 11.9, 0.26, "No cost savings, injury reduction, productivity gains or real-world deployment have been measured or claimed.", size=11, color=MUTED)
    footer(s, 9)
    notes(s, NOTES[9])
    finish(s, [[A(hd, "fade", 700)]] + [[A(c, "fade", 500)] for c in cards] + [[A(today, "fade", 500), A(fut_t, "fade", 500)]] + [[A(f, "fade", 400)] for f in fut]
           + [[A(msg, "fade", 600), A(nb, "fade", 600)]])


def slide10(prs):
    s = new_slide(prs, CHARCOAL)
    photo = pic(s, PHOTOS / "pexels-2326876.jpg", 0, 0, W, H, focus=(0.5, 0.55), name="Closing photo")
    grad_rect(s, 0, 0, W, H, [(0, CHARCOAL, 88), (50, CHARCOAL, 62), (100, CHARCOAL, 8)], angle=0, name="Overlay")
    grad_rect(s, 0, 5.2, W, 2.3, [(0, CHARCOAL, 0), (100, CHARCOAL, 82)], angle=90, name="Bottom overlay")
    hd = txt(s, 0.8, 0.6, 12, 0.9, "Smarter Planning Starts Here.", size=44, bold=True, color=WHITE, font=HEAD_FONT, name="Headline")
    bar = rect(s, 0.8, 1.55, 1.6, 0.09, fill=ORANGE)
    stmt = txt(s, 0.8, 1.85, 8.2, 1.65, "HeatWise AI helps industrial planners explore alternative work schedules, understand changes, and make better-informed planning decisions.",
               size=22, color="EEF1F3", line_spacing=1.05, name="Statement")
    chips = []
    for i, (t, col) in enumerate([("PLAN SMARTER", ORANGE), ("ADAPT FASTER", CYAN), ("EXPLAIN EVERY DECISION", YELLOW)]):
        wdt = [2.55, 2.55, 4.15][i]
        x = 0.8 + [0, 2.75, 5.5][i]
        b = rect(s, x, 3.75, wdt, 0.62, fill=col, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.31, shadow=True)
        tt = txt(s, x, 3.75, wdt, 0.62, t, size=17, bold=True, color=CHARCOAL, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, font=HEAD_FONT)
        chips.append(group(s, [b, tt], name=f"Message {t}"))
    shield = icon(s, "shield", "white", 1.05, 4.78, 0.5)
    nt = txt(s, 1.45, 4.55, 7.6, 0.5, "Qualified human safety review is essential before real-world use.", size=16, bold=True, color=YELLOW, anchor=MSO_ANCHOR.MIDDLE)
    note = group(s, [shield, nt], name="Safety note")
    brand = txt(s, 0.8, 5.55, 8, 0.6, [[("HeatWise", {"color": WHITE}), (" AI", {"color": ORANGE})]], size=34, bold=True, font=HEAD_FONT, name="Brand")
    tag = txt(s, 0.8, 6.15, 9, 0.4, "Protect Workers. Plan Smarter. Explain Every Decision.", size=18, bold=True, color="D5DBE0", name="Tagline")
    thanks = rect(s, 7.55, 5.5, 5.2, 1.35, fill=ORANGE, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.2, shadow=True)
    tt1 = txt(s, 7.55, 5.62, 5.2, 0.6, "THANK YOU", size=36, bold=True, color=CHARCOAL, align=PP_ALIGN.CENTER, font=HEAD_FONT)
    tt2 = txt(s, 7.55, 6.28, 5.2, 0.45, "QUESTIONS?", size=24, bold=True, color=CHARCOAL, align=PP_ALIGN.CENTER, font=HEAD_FONT)
    ty = group(s, [thanks, tt1, tt2], name="Thank you")
    team = txt(s, 0.8, 7.0, 11.9, 0.3, f"{TEAM_NAME}  ·  Albukhary International University  ·  {MEMBERS}", size=11.5, color="C3CBD2")
    notes(s, NOTES[10])
    finish(s, [[A(photo, "fade", 1400)], [A(hd, "wipe_left", 800), A(bar, "wipe_left", 800)], [A(stmt, "fade", 800)], [A(chips[0], "fade", 500)],
               [A(chips[1], "fade", 500)], [A(chips[2], "fade", 500)], [A(note, "fade", 600)], [A(brand, "fade", 600), A(tag, "fade", 600, 200)],
               [A(ty, "fade", 800), A(team, "fade", 800)]])


def main() -> None:
    build_icons()
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(W), Inches(H)
    for fn in (slide1, slide2, slide3, slide4, slide5, slide6, slide7, slide8, slide9, slide10):
        fn(prs)
    assert len(prs.slides) == 10
    prs.core_properties.title = "HeatWise AI: Final 10-Slide Pitch"
    prs.core_properties.author = TEAM_NAME
    prs.core_properties.subject = "MMC Upstart 2026 Catalyst: Igniting Future Innovation"
    prs.save(OUT)
    print("saved", OUT.relative_to(ROOT), f"({len(prs.slides)} slides, submission date on record {SUBMISSION_DATE})")


if __name__ == "__main__":
    main()
