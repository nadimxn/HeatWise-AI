"""Small HTML builders for the HeatWise UI.

Pure functions (no Streamlit import) so they are unit-testable. Every dynamic string is HTML-escaped
because task names, crew IDs and rule reasons can come from user-uploaded CSV files.
Styling lives in assets/heatwise.css.
"""
from __future__ import annotations

import html
from pathlib import Path
from typing import Optional

from .schemas import DISCLAIMER, HUMAN_REVIEW_STATE, SYNTHETIC_LABEL

SUBTITLE = "Intelligent Work Scheduling for Heat-Exposed Industrial Operations"
ASSETS = Path(__file__).resolve().parents[1] / "assets"

# Light industrial palette (documented in assets/heatwise.css). Text/background pairs are contrast-tested.
PALETTE = {
    "bg": "#F6F8FB", "bg_side": "#102A43", "surface": "#FFFFFF", "surface_2": "#EEF3F8", "border": "#D6DEE8",
    "text": "#102A43", "muted": "#4A5E73", "teal": "#0E9488", "teal_700": "#0B7A70", "amber": "#F59E32",
    "amber_700": "#8A5200", "red": "#C0392B", "green": "#15803D", "blue": "#2F6FB0", "ink": "#0B1B2B",
    "side_text": "#E6EEF7", "side_muted": "#A9BCD0",
}

# Solver status -> (css class, badge label, one-line meaning). Distinct class AND distinct label for
# each status so colour is never the only cue, and UNKNOWN is never shown as INFEASIBLE.
STATUS_STYLE = {
    "OPTIMAL": ("optimal", "OPTIMAL", "Minimum score proven by the solver."),
    "FEASIBLE": ("feasible", "FEASIBLE", "Best schedule found; optimality NOT proven (time limit)."),
    "INFEASIBLE": ("infeasible", "INFEASIBLE", "No schedule satisfies all hard constraints. Nothing was relaxed."),
    "UNKNOWN": ("unknown", "UNKNOWN", "No feasible schedule found within the time limit; this does NOT prove infeasibility."),
    "MODEL_INVALID": ("invalid", "MODEL INVALID", "The solver rejected the model; no schedule produced."),
    "SOLUTION_REJECTED": ("invalid", "RESULT WITHHELD", "The independent validator disagreed with the solver; schedule withheld."),
}


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def load_css(presentation: bool = False) -> str:
    css = (ASSETS / "heatwise.css").read_text(encoding="utf-8")
    if presentation:
        css += "\n" + (ASSETS / "presentation.css").read_text(encoding="utf-8")
    return css


MARK_SVG = ("<svg class='hw-mark' viewBox='0 0 48 48' role='img' aria-label='HeatWise logo'>"
            "<rect width='48' height='48' rx='10' fill='#0E9488'/>"
            "<path d='M10 32 L18 20 L25 27 L38 12' fill='none' stroke='#FFFFFF' stroke-width='4' "
            "stroke-linecap='round' stroke-linejoin='round'/><circle cx='38' cy='12' r='4' fill='#F59E32'/></svg>")


def brand_block() -> str:
    return (f"<div class='hw-brand'>{MARK_SVG}<div><div class='hw-wordmark'>HEATWISE</div>"
            f"<div class='hw-brand-tag'>Protect Workers. Plan Smarter. Explain Every Decision.</div></div></div>")


def side_status() -> str:
    return ("<div class='hw-side-status'><div class='row'><span class='hw-dot'></span><b>Simulation only</b></div>"
            "<div>Synthetic data · human review required</div></div>")


def shell_header() -> str:
    return (f"<div class='hw-topbar'><div><div class='hw-title'>HeatWise AI</div>"
            f"<div class='hw-subtitle'>{esc(SUBTITLE)}</div></div>"
            f"<div class='hw-pills'><span class='hw-pill amber'>{esc(SYNTHETIC_LABEL)}</span>"
            f"<span class='hw-pill outline'>SIMULATION ONLY</span>"
            f"<span class='hw-pill red'>HUMAN REVIEW REQUIRED</span></div></div>"
            f"<div class='hw-notice'><b>{esc(DISCLAIMER)}</b> HeatWise is a planning-research demonstrator, not a "
            f"heat-illness predictor, work-authorisation tool or exposure-limit checker.</div>")


def page_header(title: str, subtitle: str) -> str:
    return f"<div class='hw-page-title'>{esc(title)}</div><div class='hw-page-sub'>{esc(subtitle)}</div>"


def section(title: str) -> str:
    return f"<div class='hw-section'>{esc(title)}</div>"


def footer() -> str:
    return (f"<div class='hw-foot'><b>{esc(SYNTHETIC_LABEL)}</b> &middot; {esc(DISCLAIMER)} &middot; "
            f"Review state: {esc(HUMAN_REVIEW_STATE.lower())}.</div>")


ICONS = {   # 24x24 stroke icons (Feather-style paths), drawn inline; no external assets
    "clock": "<circle cx='12' cy='12' r='9'/><path d='M12 7v5l3 2'/>",
    "list": "<path d='M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01'/>",
    "users": "<circle cx='9' cy='8' r='3.5'/><path d='M2.5 20c.6-3.4 3.2-5.5 6.5-5.5s5.9 2.1 6.5 5.5'/>"
             "<path d='M16 4.6a3.5 3.5 0 0 1 0 6.8M18 14.8c2 .7 3.2 2.4 3.5 5.2'/>",
    "check": "<circle cx='12' cy='12' r='9'/><path d='M8 12.5l2.7 2.7L16 9.5'/>",
    "alert": "<path d='M12 3.5l9.5 16.5h-19z'/><path d='M12 10v4.5M12 17.5h.01'/>",
    "thermo": "<path d='M10 14.5V5a2 2 0 0 1 4 0v9.5a4 4 0 1 1-4 0z'/>",
}
TILE_TONE = {"teal": "", "amber": " amber", "red": " red", "green": " green", "blue": " blue"}


def icon_tile(name: str, tone: str = "teal") -> str:
    path = ICONS.get(name, "")
    return (f"<div class='hw-tile{TILE_TONE.get(tone, '')}' aria-hidden='true'><svg viewBox='0 0 24 24' fill='none' "
            f"stroke='currentColor' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'>{path}</svg></div>")


def kpi_card(label: str, value, note: str = "", tone: str = "teal", icon: str = "") -> str:
    tile = icon_tile(icon, tone) if icon else ""
    ncls = f" {esc(tone)}" if tone in ("green", "red", "amber") else ""
    return (f"<div class='hw-kpi'><div><div class='l'>{esc(label)}</div><div class='v'>{esc(value)}</div>"
            f"<div class='n{ncls}'>{esc(note)}</div></div>{tile}</div>")


def card(title: str, body_html: str, tone: str = "") -> str:
    """body_html must already be safe (built from esc()'d parts)."""
    cls = f"hw-card {esc(tone)}".strip()
    return f"<div class='{cls}'><h4>{esc(title)}</h4>{body_html}</div>"


def bullets(items) -> str:
    return "<ul>" + "".join(f"<li>{esc(i)}</li>" for i in items) + "</ul>"


def chip(text: str, tone: str = "") -> str:
    return f"<span class='hw-chip {esc(tone)}'>{esc(text)}</span>".replace("hw-chip '", "hw-chip'")


def status_badge(status: str) -> str:
    cls, label, _ = STATUS_STYLE.get(status, ("unknown", str(status), ""))
    return f"<span class='hw-badge {cls}'><span class='dot'></span>{esc(label)}</span>"


def status_meaning(status: str) -> str:
    return STATUS_STYLE.get(status, ("unknown", status, ""))[2]


def status_line(status: str, headline: str) -> str:
    return (f"<div class='hw-status-line'>{status_badge(status)}"
            f"<span class='t'>{esc(status_meaning(status))}</span></div>")


def source_panel(info: dict) -> str:
    """Settings panel for the optional environmental data source. ``info`` comes from sensor_adapter.describe_source();
    every value shown is the adapter's own report, so a missing device can only ever read 'Not connected'."""
    rows = [("Selected data source", info["selected"]), ("Active data source", info["active"]),
            ("Device connection status", info["status"]), ("Device identifier", info["device_id"]),
            ("Last data update", info["last_update"]), ("Data provenance", info["provenance"]),
            ("Sensor reading units", info["unit"])]
    body = "".join(f"<div class='k'>{esc(k)}</div><div class='v'>{esc(v)}</div>" for k, v in rows)
    none = "" if info["connected"] else f"<div class='none'>{esc(info['message'])}</div>"
    return f"<div class='hw-source'>{body}{none}</div>"


def source_instructions(info: dict) -> str:
    return "<div class='hw-source'><div class='k'>Connection instructions</div>" + bullets(info["instructions"]) + "</div>"


def wbgt_source_line(origins, n_edited: int, n_total: int) -> str:
    """One honest line about where the WBGT values came from. Values typed by a user are 'user-entered', never
    'verified site measurements'; only the bundled data is labelled 'synthetic demonstration'."""
    o = sorted({str(x).lower() for x in origins})
    if o == ["synthetic"]:
        label, note = "Synthetic Demonstration", "bundled hypothetical values"
    elif o == ["user-entered"]:
        label, note = "User-entered WBGT", "provenance not independently verified"
    else:
        label = "Mixed sources: " + ", ".join(o)
        note = "provenance not independently verified"
    edited = f"{n_edited} of {n_total} slots changed by you" if n_edited else "no slots changed by you"
    return (f"<div class='hw-datasrc'><span><b>Source:</b> {esc(label)}</span>{chip(note, 'amber')}{chip(edited, 'grey')}</div>")


def hypothetical_notice(text: str = "Hypothetical WBGT — a synthetic input. Not a weather forecast and not a "
                                    "site measurement.") -> str:
    return f"<div class='hw-hypo'>{esc(text)}</div>"


def empty_state(title: str, body: str) -> str:
    return f"<div class='hw-empty'><b>{esc(title)}</b>{esc(body)}</div>"


STEP_LABEL = {"done": "Done", "current": "Next", "ready": "Ready", "warn": "Needs attention", "todo": "Waiting"}


def journey(steps) -> str:
    """Main user journey strip. steps: [(title, where, state, note)], state in STEP_LABEL.

    The state is always spelled out in text (Done / Next / Ready / Needs attention / Waiting) so colour is
    never the only cue."""
    items = []
    for i, (title, where, state, note) in enumerate(steps, 1):
        state = state if state in STEP_LABEL else "todo"
        status = STEP_LABEL[state] + (f" \u00b7 {esc(note)}" if note else "")
        items.append(f"<li class='hw-step {state}' title='{esc(where)}'><span class='n'>{i}</span>"
                     f"<span class='b'><b>{esc(title)}</b><small class='st'>{status}</small></span></li>")
    return "<ol class='hw-journey' aria-label='Main user journey'>" + "".join(items) + "</ol>"


def result_hero(status: str, optimised: float, original, pct, moved: int, movable: int, message: str) -> str:
    """Presentation-mode highlight of the optimisation result. All numbers are passed in from the computed
    result (nothing is typed here); the caveat keeps the proxy-vs-risk distinction visible."""
    orig = "invalid baseline" if original is None else f"{original:.1f}"
    chg = "n/a" if pct is None else f"{pct:+.1f}%"
    return (f"<div class='hw-hero'>{status_badge(status)}<div class='row'>"
            f"<div class='stat main'><div class='l'>Optimised score</div><div class='v'>{optimised:.1f}</div>"
            f"<div class='n'>relative planning-priority units</div></div>"
            f"<div class='stat'><div class='l'>Original score</div><div class='v'>{esc(orig)}</div></div>"
            f"<div class='stat'><div class='l'>Change</div><div class='v'>{esc(chg)}</div></div>"
            f"<div class='stat'><div class='l'>Tasks moved</div><div class='v'>{moved} of {movable}</div></div></div>"
            f"<div class='caveat'>{esc(message)} Not a validated heat-risk assessment.</div></div>")


def review_banner() -> str:
    return f"<div class='hw-review-banner'>{esc(HUMAN_REVIEW_STATE)}</div>"


def move_chip(task_id: str, from_slot: str, to_slot: str, delta_tenths: int, fixed: bool = False,
              locked: bool = False) -> str:
    """Chip summarising one task's movement. Colour reflects ONLY the change in that task's proxy
    contribution (teal = lower, amber = higher, grey = unchanged); it is not a safety judgement."""
    if fixed:
        return f"<span class='hw-chip fixed'>{esc(task_id)} fixed at {esc(to_slot)}</span>"
    lock = " (locked)" if locked else ""
    if from_slot == to_slot:
        return f"<span class='hw-chip grey'>{esc(task_id)} stays {esc(to_slot)}{lock}</span>"
    tone = "teal" if delta_tenths < 0 else ("amber" if delta_tenths > 0 else "grey")
    return (f"<span class='hw-chip {tone}'>{esc(task_id)} {esc(from_slot)} → {esc(to_slot)} "
            f"({delta_tenths / 10:+.1f}){lock}</span>")


def task_review_notice() -> str:
    return ("<div class='hw-review'>Planning proposal only. Requires review by a qualified EHS professional "
            "against site measurements; not an approval for work.</div>")


def assignment_card(t, slot_times: dict, include_review: bool = True) -> str:
    """HTML for one task explanation: original vs proposed assignment, facts, constraints, review notice.

    ``t`` is an explanations.TaskExplanation; ``slot_times`` maps slot_id -> 'HH:MM-HH:MM'.
    """
    def box(kind: str, title: str, sid: str, wbgt: float, extra: str = "") -> str:
        return (f"<div class='hw-slotbox {kind}'><div class='k'>{esc(title)}</div>"
                f"<div class='s'>{esc(sid)} <span class='w'>{esc(slot_times.get(sid, ''))}</span></div>"
                f"<div class='w'>Hypothetical WBGT <b>{wbgt:.1f} °C</b>{extra}</div></div>")

    delta = t.delta_contribution_tenths
    proposal = "Proposed assignment" + (" (unchanged)" if not t.moved else "")
    facts = [("Workload", f"{t.workload} (weight {t.weight}, priority rank {t.priority_rank})"),
             ("Crew", f"{t.assigned_crew}; eligible in this slot: {', '.join(t.eligible_crews_at_assigned) or 'none'}"),
             ("Proxy contribution",
              f"{t.contribution_before_tenths / 10:.1f} → {t.contribution_after_tenths / 10:.1f} units "
              f"({delta / 10:+.1f})")]
    facts_html = "".join(f"<span><b>{esc(k)}:</b> {esc(v)}</span>" for k, v in facts)
    flags = []
    if not t.movable:
        flags.append(chip("Fixed task", "fixed"))
    if t.locked:
        flags.append(chip("Locked by judge challenge", "amber"))
    cons = "".join(chip(c) for c in t.constraints)
    return (f"<div class='hw-assign'>{box('', 'Original assignment', t.baseline_slot, t.baseline_wbgt_c)}"
            f"<div class='hw-arrow' aria-hidden='true'>→</div>"
            f"{box('new', proposal, t.assigned_slot, t.assigned_wbgt_c)}</div>"
            f"<div class='hw-facts'>{facts_html}</div>"
            f"<div>{''.join(flags)}{cons}</div>" + (task_review_notice() if include_review else ""))


# ----------------------------------------------------------------- accessibility helpers
def _lin(c: float) -> float:
    c /= 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast_ratio(fg: str, bg: str) -> float:
    """WCAG 2.x contrast ratio between two #RRGGBB colours."""
    a, b = luminance(fg), luminance(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)
