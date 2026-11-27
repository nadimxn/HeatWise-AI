"""Plotly figures. All charts are drawn from computed data, never typed values."""
from __future__ import annotations

from typing import Optional

import plotly.graph_objects as go

from .planning_score import relative_tenths, workload_weight
from .schemas import Problem

# Light industrial palette (matches assets/heatwise.css). INK / NAVY is the navy used for text, lines and outlines on
# the white chart surface; DARK is the dark ink used on bright fills (workload bars keep dark labels).
INK = NAVY = "#102A43"
DARK = "#0B1B2B"
SURFACE, GRID = "#FFFFFF", "#D6DEE8"
TEAL, ORANGE, BLUE = "#0E9488", "#F59E32", "#6AA9FF"          # industrial teal, safety amber, muted blue (bar fills)
TEAL_DARK = "#0B7A70"                                          # teal with white-text contrast >= 4.5
GREY, LIGHT = "#8CA0B5", GRID                                  # LIGHT is the grid colour in this theme
# Bar fills + the text colour that keeps >= 4.5:1 contrast on each fill (dark ink on bright fills).
WL_COLOR = {"Light": TEAL, "Moderate": BLUE, "Heavy": ORANGE}
WL_TEXT = {"Light": DARK, "Moderate": DARK, "Heavy": DARK}
FONT = dict(family="Source Sans Pro, Segoe UI, Helvetica, Arial, sans-serif", size=13, color=INK)
PLOT_CONFIG = {"displaylogo": False, "displayModeBar": "hover",
               "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"]}


def present_style(fig: go.Figure) -> go.Figure:
    """Larger type for presentation mode (applied per figure, so no shared global state)."""
    fig.update_layout(font=dict(size=16), title=dict(font=dict(size=20)), legend=dict(font=dict(size=15)))
    return fig


def _layout(fig: go.Figure, title: str, height: int = 360) -> go.Figure:
    fig.update_layout(template="plotly_white",
                      title=dict(text=title, font=dict(size=16, color=INK), x=0.01, xanchor="left"),
                      height=height, font=FONT, paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
                      margin=dict(l=10, r=10, t=56, b=10), legend=dict(orientation="h", y=-0.18),
                      hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=GRID, font=dict(family=FONT["family"], size=13,
                                                                                    color=INK)))
    fig.update_xaxes(gridcolor=GRID, linecolor=GRID, zerolinecolor=GRID)
    fig.update_yaxes(gridcolor=GRID, linecolor=GRID, zerolinecolor=GRID)
    return fig


def _slot_labels(problem: Problem) -> list:
    return [f"{s.slot_id}<br>{s.start}" for s in problem.slots]


def wbgt_figure(problem: Problem, title: Optional[str] = None) -> go.Figure:
    rel = relative_tenths(problem.slots)
    fig = go.Figure(go.Bar(
        x=_slot_labels(problem), y=[s.wbgt_c for s in problem.slots],
        marker=dict(color=[r for r in rel], colorscale=[[0, "#FDE7C3"], [0.5, ORANGE], [1, "#C2410C"]], showscale=False,
                    line=dict(color=SURFACE, width=0.6)),
        textfont=dict(color=INK),
        text=[f"{s.wbgt_c:.1f}" for s in problem.slots], textposition="outside",
        customdata=[[r / 10] for r in rel],
        hovertemplate="%{x}<br>hypothetical WBGT %{y:.1f} °C<br>relative to coolest slot +%{customdata[0]:.1f}"
                      " °C<extra></extra>"))
    lo = min(s.wbgt_c for s in problem.slots)
    hi = max(s.wbgt_c for s in problem.slots)
    fig.update_yaxes(title="hypothetical WBGT (°C)", range=[max(0, lo - 3), hi + 1.5], gridcolor=LIGHT)
    return _layout(fig, title or "Hypothetical WBGT by slot (synthetic, not measured)", 340)


def gantt_figure(problem: Problem, placements: list, title: str, moved: Optional[set] = None,
                 ghosts: Optional[dict] = None) -> go.Figure:
    """placements: [(task_id, slot_index, crew_id|None)] ; one row per task.

    ``ghosts`` {task_id: original_slot_index} draws a dotted outline where a moved task used to be."""
    moved = moved or set()
    by_task = {p[0]: p for p in placements}
    fig = go.Figure()
    order = [t.task_id for t in problem.tasks][::-1]
    for wl in ("Light", "Moderate", "Heavy"):
        xs, ys, texts, hover, lines = [], [], [], [], []
        for t in problem.tasks:
            if t.workload != wl or t.task_id not in by_task:
                continue
            _, s, c = by_task[t.task_id]
            xs.append(s)
            ys.append(t.task_id)
            texts.append(f"{c or ''}")
            lines.append(3 if t.task_id in moved else 0)
            hover.append(f"{t.task_id} — {t.task_name}<br>{wl} (weight {workload_weight(wl)})<br>"
                         f"slot {problem.slots[s].slot_id} {problem.slots[s].start}–{problem.slots[s].end}"
                         f"<br>crew {c or 'n/a'}<br>hypothetical WBGT {problem.slots[s].wbgt_c:.1f} °C"
                         f"{'<br><b>moved vs baseline</b>' if t.task_id in moved else ''}")
        fig.add_trace(go.Bar(
            x=[0.92] * len(xs), y=ys, base=[x + 0.04 for x in xs], orientation="h", name=wl,
            marker=dict(color=WL_COLOR[wl], line=dict(color=NAVY, width=lines)), text=texts,
            textposition="inside", insidetextanchor="middle", textfont=dict(color=WL_TEXT[wl], size=11),
            hovertext=hover, hoverinfo="text"))
    fig.update_xaxes(tickmode="array", tickvals=[i + 0.5 for i in range(len(problem.slots))],
                     ticktext=_slot_labels(problem), range=[0, len(problem.slots)], gridcolor=LIGHT)
    fig.update_yaxes(categoryorder="array", categoryarray=order, gridcolor=LIGHT)
    fig.update_layout(barmode="overlay")
    for tid, s_ in (ghosts or {}).items():
        if tid in order:
            idx = order.index(tid)
            fig.add_shape(type="rect", x0=s_ + 0.04, x1=s_ + 0.96, y0=idx - 0.42, y1=idx + 0.42, layer="below",
                          line=dict(color=GREY, width=1.6, dash="dot"), fillcolor="rgba(0,0,0,0)")
    return _layout(fig, title, 120 + 34 * len(problem.tasks))


def weighted_load_figure(problem: Problem, base_placements: Optional[list], opt_placements: list) -> go.Figure:
    def load(pl):
        out = [0] * len(problem.slots)
        for tid, s, _ in pl:
            out[s] += workload_weight(problem.task(tid).workload)
        return out

    labels = _slot_labels(problem)
    fig = go.Figure()
    if base_placements:
        fig.add_bar(x=labels, y=load(base_placements), name="Original", marker_color=GREY)
    fig.add_bar(x=labels, y=load(opt_placements), name="Optimised", marker_color=TEAL)
    fig.add_trace(go.Scatter(x=labels, y=[s.wbgt_c for s in problem.slots], name="hypothetical WBGT (°C)",
                             yaxis="y2", mode="lines+markers", line=dict(color=ORANGE, width=3)))
    fig.update_layout(barmode="group", yaxis=dict(title="sum of workload weights", gridcolor=LIGHT),
                      yaxis2=dict(title="hypothetical WBGT (°C)", overlaying="y", side="right", tickformat=".1f",
                                  showgrid=False))
    return _layout(fig, "Where the workload sits relative to hypothetical WBGT", 360)


def score_figure(baseline_units: Optional[float], optimised_units: float) -> go.Figure:
    names, vals, cols = [], [], []
    if baseline_units is not None:
        names.append("Original"); vals.append(baseline_units); cols.append(GREY)
    names.append("Optimised"); vals.append(optimised_units); cols.append(TEAL)
    fig = go.Figure(go.Bar(x=names, y=vals, marker_color=cols, text=[f"{v:.1f}" for v in vals],
                           textposition="outside"))
    fig.update_yaxes(title="relative planning-priority units", gridcolor=LIGHT, rangemode="tozero")
    return _layout(fig, "Experimental planning score (proxy, lower = lower proxy value)", 340)


def crew_load_figure(problem: Problem, placements: list) -> go.Figure:
    used = {c.crew_id: 0 for c in problem.crews}
    for _, _, c in placements:
        used[c] = used.get(c, 0) + 1
    ids = [c.crew_id for c in problem.crews]
    fig = go.Figure()
    fig.add_bar(x=ids, y=[c.max_tasks for c in problem.crews], name="max_tasks", marker_color="#B8C7D9",
                marker_line=dict(color=GREY, width=1))
    fig.add_bar(x=ids, y=[used[i] for i in ids], name="tasks assigned", marker_color=TEAL)
    fig.update_layout(barmode="overlay")
    fig.update_yaxes(gridcolor=LIGHT, dtick=1)
    return _layout(fig, "Crew staffing: tasks assigned vs max_tasks", 320)


def crew_slot_grid(problem: Problem, placements: list) -> go.Figure:
    occ = {(c, s): tid for tid, s, c in placements}
    z, text = [], []
    for c in problem.crews:
        zr, tr = [], []
        for s in range(len(problem.slots)):
            if (c.crew_id, s) in occ:
                zr.append(2); tr.append(occ[(c.crew_id, s)])
            elif s in c.available:
                zr.append(1); tr.append("")
            else:
                zr.append(0); tr.append("n/a")
        z.append(zr); text.append(tr)
    fig = go.Figure(go.Heatmap(
        z=z, x=_slot_labels(problem), y=[c.crew_id for c in problem.crews], text=text, texttemplate="%{text}",
        colorscale=[[0, "#EEF3F8"], [0.5, "#B9DDD9"], [1, "#6FC3BA"]], showscale=False, xgap=3, ygap=3,
        textfont=dict(color=INK),
        hovertemplate="%{y} · %{x}<br>%{text}<extra></extra>"))
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(side="top")
    return _layout(fig, "Crew × slot occupancy (darkest = unavailable, mid = idle, teal = assigned)", 120 + 60 * len(problem.crews))


def workload_vs_wbgt_figure(problem: Problem, base_placements: Optional[list], opt_placements: list) -> go.Figure:
    """Per-slot stacked workload (one segment per task, height = planning weight) against the hypothetical
    WBGT line. Left: original plan, right: optimised plan. Segment labels are task IDs."""
    from plotly.subplots import make_subplots

    panels = ([("Original plan", base_placements)] if base_placements else []) + [("Optimised plan", opt_placements)]
    fig = make_subplots(rows=1, cols=len(panels), shared_yaxes=True, subplot_titles=[p[0] for p in panels],
                        specs=[[{"secondary_y": True}] * len(panels)], horizontal_spacing=0.06)
    labels = _slot_labels(problem)
    ymax = 1
    for ci, (_, pl) in enumerate(panels, start=1):
        load = [0] * len(problem.slots)
        for tid, s, _c in pl:
            load[s] += workload_weight(problem.task(tid).workload)
        ymax = max(ymax, max(load))
    for ci, (_, pl) in enumerate(panels, start=1):
        for tid, s, c in pl:
            t = problem.task(tid)
            w = workload_weight(t.workload)
            fig.add_trace(go.Bar(
                x=[labels[s]], y=[w], name=t.workload, showlegend=False, text=[tid], textposition="inside",
                insidetextanchor="middle", textfont=dict(color=WL_TEXT[t.workload], size=11),
                marker=dict(color=WL_COLOR[t.workload], line=dict(color=SURFACE, width=1)),
                hovertext=f"{tid} \u2014 {t.task_name}<br>{t.workload}, weight {w}<br>{problem.slots[s].slot_id} "
                          f"hypothetical WBGT {problem.slots[s].wbgt_c:.1f} \u00b0C<br>crew {c or 'n/a'}",
                hoverinfo="text"), row=1, col=ci, secondary_y=False)
        fig.add_trace(go.Scatter(
            x=labels, y=[s.wbgt_c for s in problem.slots], mode="lines+markers", showlegend=False,
            line=dict(color=NAVY, width=3), marker=dict(size=7), hovertemplate="%{x}<br>hypothetical WBGT %{y:.1f} \u00b0C"
                                                                       "<extra></extra>"), row=1, col=ci, secondary_y=True)
    lo = min(s.wbgt_c for s in problem.slots)
    hi = max(s.wbgt_c for s in problem.slots)
    for wl in ("Light", "Moderate", "Heavy"):                       # legend proxies
        fig.add_trace(go.Bar(x=[None], y=[None], name=f"{wl} (weight {workload_weight(wl)})",
                             marker_color=WL_COLOR[wl]), row=1, col=1, secondary_y=False)
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="lines", name="hypothetical WBGT (\u00b0C, right axis)",
                             line=dict(color=NAVY, width=3)), row=1, col=1, secondary_y=True)
    fig.update_layout(barmode="stack")
    fig.update_xaxes(categoryorder="array", categoryarray=labels)      # chronological, not first-seen
    fig.update_yaxes(title_text="workload weight in slot", range=[0, ymax + 1], gridcolor=LIGHT, secondary_y=False,
                     row=1, col=1)
    for ci in range(1, len(panels) + 1):
        fig.update_yaxes(range=[lo - 1.5, hi + 1.5], showgrid=False, secondary_y=True, row=1, col=ci,
                         title_text="hypothetical WBGT (\u00b0C)" if ci == len(panels) else None)
    _layout(fig, "Workload placed against hypothetical WBGT, by slot (each block = one task)", 460)
    fig.update_layout(margin=dict(l=10, r=10, t=70, b=40), legend=dict(orientation="h", y=-0.3))   # keep legend clear of tick labels
    return fig


def contribution_figure(tasks: list) -> go.Figure:
    """tasks: list of TaskExplanation. Per-task experimental score contribution before vs after."""
    ids = [t.task_id for t in tasks][::-1]
    fig = go.Figure()
    fig.add_bar(y=ids, x=[t.contribution_before_tenths / 10 for t in tasks][::-1], name="Original", orientation="h",
                marker_color=GREY)
    fig.add_bar(y=ids, x=[t.contribution_after_tenths / 10 for t in tasks][::-1], name="Optimised", orientation="h",
                marker_color=TEAL)
    fig.update_xaxes(title="contribution to experimental score (units)", gridcolor=LIGHT)
    fig.update_layout(barmode="group")
    return _layout(fig, "Per-task contribution to the experimental score", 120 + 38 * len(tasks))


def tradeoff_figure(curve: list, baseline_units: Optional[float]) -> go.Figure:
    pts = [p for p in curve if p["cost_tenths"] is not None]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[p["max_moves"] for p in pts], y=[p["cost_tenths"] / 10 for p in pts],
                             mode="lines+markers", name="lowest score with at most k moves",
                             line=dict(color=NAVY, width=3, shape="hv"), marker=dict(size=9)))
    if pts:
        last = pts[-1]
        fig.add_trace(go.Scatter(x=[last["max_moves"]], y=[last["cost_tenths"] / 10], mode="markers+text",
                                 name="HeatWise choice (min score, then fewest moves)",
                                 marker=dict(size=16, color=ORANGE, symbol="star"),
                                 text=[f"{last['cost_tenths'] / 10:.1f}"], textposition="top center"))
    if baseline_units is not None:
        fig.add_hline(y=baseline_units, line_dash="dash", line_color=GREY,
                      annotation_text=f"original plan {baseline_units:.1f}", annotation_position="top right")
    fig.update_xaxes(title="maximum number of moved tasks allowed", dtick=1, gridcolor=LIGHT)
    fig.update_yaxes(title="lowest experimental score (units)", gridcolor=LIGHT, rangemode="tozero")
    return _layout(fig, "Trade-off: experimental score vs operational disruption", 360)
