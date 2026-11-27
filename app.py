"""HeatWise AI - explainable heat-aware work planning (SIMULATION ONLY).

Run:  streamlit run app.py

Layout / styling: assets/heatwise.css (+ assets/presentation.css), HTML builders in src/ui_components.py.
The optimisation, scoring, validation and explanation logic live in src/ and are unchanged by the UI.
"""
from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from src import sensor_adapter as sa
from src import ui_components as ui
from src import visualisations as viz
from src.baseline import build_baseline
from src.data_loader import empty_table, load_tables, read_table, tables_signature
from src.explanations import explain, tradeoff_summary
from src.export import explanations_csv, result_json, schedule_csv
from src.optimizer import SolverSettings, optimise, tradeoff_curve
from src.planning_score import compare_scores, relative_tenths, workload_weight
from src.scenarios import SCENARIOS, apply_scenario, apply_wbgt_overrides
from src.schemas import DISCLAIMER, SYNTHETIC_LABEL, TABLE_COLUMNS, TABLE_NAMES, WORKLOADS
from src.validator import validate_tables
from src.wbgt_input import merge_wbgt_edits, to_edit_view

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
TABLE_TITLES = {"heat_slots": "Hypothetical WBGT slots", "tasks": "Tasks", "crews": "Crews",
                "assignment_rules": "Allow / deny rules"}

# Friendly labels + help for the editable tables (the underlying CSV column names are unchanged).
COLUMN_GUIDE = {
    "heat_slots": {
        "slot_id": ("Slot ID", "CSV column slot_id. Unique ID such as S1, referenced by tasks, crews and rules."),
        "start_time": ("Start", "CSV column start_time. 24-hour HH:MM."),
        "end_time": ("End", "CSV column end_time. HH:MM, after the start time."),
        "wbgt_c": ("Hypothetical WBGT (°C)", "CSV column wbgt_c. A hypothetical input, NOT a measurement or a "
                                                  "forecast. One decimal place recommended."),
        "data_origin": ("Data origin", "CSV column data_origin. Provenance label, e.g. synthetic."),
    },
    "tasks": {
        "task_id": ("Task ID", "CSV column task_id. Unique ID such as T01."),
        "task_name": ("Task name", "CSV column task_name. Short description; no hazardous instructions."),
        "workload": ("Workload", "CSV column workload. Light, Moderate or Heavy: a coarse planning category "
                                 "(planning weights 1/2/4), not a validated metabolic class."),
        "required_skill": ("Required skill", "CSV column required_skill. Must appear in at least one crew's skills."),
        "duration_slots": ("Duration (slots)", "CSV column duration_slots. Must be 1 in this MVP; other values "
                                               "are rejected rather than mis-scheduled."),
        "earliest_slot": ("Earliest slot", "CSV column earliest_slot. First slot the task may use."),
        "deadline_slot": ("Deadline slot", "CSV column deadline_slot. Latest allowable slot (inclusive)."),
        "baseline_slot": ("Original slot", "CSV column baseline_slot. Slot in the original plan."),
        "movable": ("Movable", "CSV column movable. false pins the task to its original slot."),
    },
    "crews": {
        "crew_id": ("Crew ID", "CSV column crew_id. Fictitious ID such as CREW-A."),
        "skills": ("Skills", "CSV column skills. Semicolon-separated list, e.g. lifting;logistics."),
        "available_slots": ("Available slots", "CSV column available_slots. Semicolon-separated slot IDs, "
                                               "e.g. S1;S2;S3."),
        "max_tasks": ("Max tasks per day", "CSV column max_tasks. Whole number, 0 or more."),
    },
    "assignment_rules": {
        "task_id": ("Task ID", "CSV column task_id. Must exist in Tasks."),
        "slot_id": ("Slot ID", "CSV column slot_id. Must exist in Slots."),
        "allowed": ("Allowed", "CSV column allowed. true or false. A missing task/slot pair means NOT allowed."),
        "reason": ("Reason", "CSV column reason. Hypothetical planning restriction, never a safety approval."),
    },
}
TABLE_HINTS = {
    "heat_slots": "Hypothetical WBGT in °C — not measurements and not forecasts. Slots must be chronological.",
    "tasks": "One row per task. duration_slots must be 1. movable=false pins a task to its original slot.",
    "crews": "Fictitious crews. skills and available_slots are semicolon-separated lists.",
    "assignment_rules": "Hypothetical planning restrictions. A missing task/slot pair means NOT allowed.",
}

st.set_page_config(page_title="HeatWise AI", page_icon="\U0001F321️", layout="wide",
                   initial_sidebar_state="auto")
present = bool(st.session_state.get("present", False))
st.markdown(f"<style>{ui.load_css(present)}</style>", unsafe_allow_html=True)


# ---------------------------------------------------------------- helpers
def html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def footer() -> None:
    html(ui.footer())


def show_chart(fig, key: str, alt: str) -> None:
    """Chart inside a bordered card, with shared Plotly config; larger type in presentation mode."""
    if present:
        viz.present_style(fig)
    with st.container(border=True):
        st.plotly_chart(fig, key=key, config=viz.PLOT_CONFIG, alt=alt)


def guarded(section: str):
    """Decorator: show a short, actionable error instead of a traceback."""
    def wrap(fn):
        def inner(*a, **k):
            try:
                return fn(*a, **k)
            except Exception as exc:  # noqa: BLE001
                st.error(f"Something went wrong in **{section}** ({type(exc).__name__}). Your data is unchanged; "
                         "check the inputs in *Task Planner*, or reset to the sample dataset, then try again.")
                with st.expander("Technical detail (for the team)"):
                    st.code(f"{type(exc).__name__}: {exc}")
        return inner
    return wrap


def clean(df: pd.DataFrame, table: str) -> pd.DataFrame:
    """Editor output -> all-string table without fully blank rows. Values are never altered otherwise."""
    df = df.copy()
    for c in TABLE_COLUMNS[table]:
        if c not in df.columns:
            df[c] = ""
    df = df[TABLE_COLUMNS[table]].fillna("").astype(str).apply(lambda col: col.str.strip())
    df = df[~(df == "").all(axis=1)].reset_index(drop=True)
    return df


def load_sample() -> None:
    tables, issues = load_tables(DATA_DIR)
    for name in TABLE_NAMES:
        tables.setdefault(name, empty_table(name))
    st.session_state.base = tables
    st.session_state.load_issues = issues
    st.session_state.source = "Bundled synthetic sample dataset (data/*.csv)"
    st.session_state.ver = st.session_state.get("ver", 0) + 1


def reset_sample() -> None:
    load_sample()
    st.session_state.up_ver = st.session_state.get("up_ver", 0) + 1
    for k in ("sc_name", "sc_slots", "sc_crew", "sc_skill", "sc_delta", "ch_wbgt", "ch_locks"):
        st.session_state.pop(k, None)
    st.session_state.pop("run", None)
    st.session_state.upload_msgs = ["Reset to the bundled synthetic sample dataset. Edits, uploads, scenario and "
                                    "challenge settings were discarded."]


def apply_uploads() -> None:
    files = st.session_state.get(f"uploader_{st.session_state.get('up_ver', 0)}") or []
    msgs, base = [], dict(st.session_state.base)
    got = 0
    for f in files:
        stem = Path(f.name).stem
        if stem not in TABLE_NAMES:
            msgs.append(f"Ignored '{f.name}': name must be one of " + ", ".join(f"{n}.csv" for n in TABLE_NAMES))
            continue
        df, issues = read_table(f.getvalue(), stem)
        if df is None:
            msgs.extend(str(i) for i in issues)
            continue
        base[stem] = df
        got += 1
    if got:
        st.session_state.base = base
        st.session_state.ver += 1
        st.session_state.source = f"Uploaded CSV(s) replacing {got} table(s)"
        st.session_state.pop("run", None)
        st.session_state.up_ver = st.session_state.get("up_ver", 0) + 1
    st.session_state.upload_msgs = msgs or ([f"Loaded {got} file(s)."] if got else ["No usable files selected."])


def add_missing_rules() -> None:
    """Explicit, user-triggered helper: add 'allowed' rows for task/slot pairs that have no rule."""
    w = st.session_state.working
    slots, tasks, rules = w["heat_slots"], w["tasks"], w["assignment_rules"]
    have = set(zip(rules["task_id"], rules["slot_id"]))
    rows = [{"task_id": t, "slot_id": s, "allowed": "true", "reason": "added by user action: default allow"}
            for t in tasks["task_id"] for s in slots["slot_id"] if t and s and (t, s) not in have]
    if rows:
        new = dict(w)
        new["assignment_rules"] = pd.concat([rules, pd.DataFrame(rows)], ignore_index=True)
        st.session_state.base = new
        st.session_state.ver += 1
    st.session_state.upload_msgs = [f"Added {len(rows)} explicit allow-row(s) (visible in the Rules table)."]


def placements_from_baseline(problem, baseline):
    if baseline is not None and baseline.valid:
        return [(a.task_id, a.slot_index, a.crew_id) for a in baseline.assignments]
    return [(t.task_id, t.baseline, None) for t in problem.tasks]


def slot_label(problem, s: int) -> str:
    sl = problem.slots[s]
    return f"{sl.slot_id} ({sl.start}–{sl.end})"


def ch_apply_wbgt() -> None:
    slot, val = st.session_state.get("ch_slot"), st.session_state.get("ch_value")
    if slot is not None and val is not None:
        d = dict(st.session_state.get("ch_wbgt", {}))
        d[slot] = float(val)
        st.session_state.ch_wbgt = d
        st.session_state.auto_run = True


def ch_apply_lock() -> None:
    task, slot = st.session_state.get("ch_task"), st.session_state.get("ch_lock_slot")
    if task and slot:
        d = dict(st.session_state.get("ch_locks", {}))
        d[task] = slot
        st.session_state.ch_locks = d
        st.session_state.auto_run = True


def ch_clear() -> None:
    st.session_state.ch_wbgt = {}
    st.session_state.ch_locks = {}
    st.session_state.auto_run = True


def go_tab(label: str) -> None:
    """Switch the main tab from a button. Tabs are created with a key + on_change='rerun', so Streamlit
    supports setting the selected tab through session state; no other state is touched."""
    st.session_state["main_tabs"] = label


def show_status(res) -> None:
    """Badge + meaning, then a native alert whose type matches the solver status (never conflated)."""
    html(ui.status_line(res.status, res.headline))
    if res.status == "OPTIMAL":
        st.success(res.headline)
    elif res.status == "FEASIBLE":
        st.warning(res.headline)
    elif res.status == "UNKNOWN":
        st.info(res.headline)
    else:
        st.error(res.headline)


# ------------------------------------------------- guided editing helpers (tasks, crews, WBGT)
# Every guided action starts from the latest editor output (st.session_state.working), applies ONE explicit change, and writes
# the result back as the new base table. Nothing is changed silently and the optimiser input is exactly what the tables show.
NEW_CREW = "(new crew)"


def _w() -> dict:
    return {k: v.copy() for k, v in st.session_state.working.items()}


def _next_id(existing, prefix: str, width: int = 2) -> str:
    nums = []
    for x in existing:
        x = str(x).strip()
        if x.upper().startswith(prefix) and x[len(prefix):].isdigit():
            nums.append(int(x[len(prefix):]))
    return f"{prefix}{(max(nums) + 1) if nums else 1:0{width}d}"


def _split(text: str) -> list:
    return [t.strip() for t in str(text).replace(",", ";").split(";") if t.strip()]


def _known_skills(w: dict) -> list:
    out = {s for v in w["crews"]["skills"] for s in _split(v)} | {str(v).strip() for v in w["tasks"]["required_skill"] if str(v).strip()}
    return sorted(out)


def _msgs(*items) -> None:
    st.session_state.form_msgs = list(items)


def _commit(new: dict) -> None:
    st.session_state.base = new
    st.session_state.ver += 1


def add_task_cb() -> None:
    ss, w = st.session_state, _w()
    tasks, slots, rules = w["tasks"], w["heat_slots"], w["assignment_rules"]
    slot_ids = [s for s in slots["slot_id"] if s]
    name = (ss.get("nt_name") or "").strip()
    skill = (ss.get("nt_skill_new") or "").strip() or ss.get("nt_skill")
    e, d, b = ss.get("nt_earliest"), ss.get("nt_deadline"), ss.get("nt_original")
    problems = []
    if not name:
        problems.append("Enter a task name.")
    if not skill:
        problems.append("Choose or enter a required skill.")
    if not slot_ids:
        problems.append("There are no time slots yet. Add them in the WBGT Input tab first.")
    elif e not in slot_ids or d not in slot_ids or b not in slot_ids:
        problems.append("Choose the earliest, deadline and original slots from the lists.")
    else:
        i = {s: n for n, s in enumerate(slot_ids)}
        if i[e] > i[d]:
            problems.append("The earliest slot must not come after the deadline slot.")
        elif not i[e] <= i[b] <= i[d]:
            problems.append("The original slot must lie between the earliest slot and the deadline slot.")
    if problems:
        _msgs(*[("error", p) for p in problems])
        return
    tid = _next_id(tasks["task_id"], "T")
    row = {"task_id": tid, "task_name": name, "workload": ss.get("nt_workload", WORKLOADS[0]), "required_skill": skill,
           "duration_slots": "1", "earliest_slot": e, "deadline_slot": d, "baseline_slot": b,
           "movable": "true" if ss.get("nt_movable", True) else "false"}
    new = dict(w)
    new["tasks"] = pd.concat([tasks, pd.DataFrame([row])], ignore_index=True)
    extra = ""
    if ss.get("nt_allow_all", True):
        have = set(zip(rules["task_id"], rules["slot_id"]))
        add = [{"task_id": tid, "slot_id": s, "allowed": "true", "reason": "added by user action: default allow"}
               for s in slot_ids if (tid, s) not in have]
        new["assignment_rules"] = pd.concat([rules, pd.DataFrame(add)], ignore_index=True)
        extra = f" and {len(add)} visible allow-rules (see Advanced)"
    _commit(new)
    ss.nt_name = ""
    ss.nt_skill_new = ""
    _msgs(("success", f"Added task {tid} ({name}){extra}."))


def remove_task_cb() -> None:
    ss, w = st.session_state, _w()
    tid = ss.get("rm_task")
    if not tid:
        return
    new = dict(w)
    new["tasks"] = w["tasks"][w["tasks"]["task_id"] != tid].reset_index(drop=True)
    gone = int((w["assignment_rules"]["task_id"] == tid).sum())
    new["assignment_rules"] = w["assignment_rules"][w["assignment_rules"]["task_id"] != tid].reset_index(drop=True)
    _commit(new)
    _msgs(("success", f"Removed task {tid} and its {gone} allow/deny rule row(s)."))


def save_crew_cb() -> None:
    ss, w = st.session_state, _w()
    crews, slot_ids = w["crews"], [s for s in w["heat_slots"]["slot_id"] if s]
    pick = ss.get("cr_pick")
    cid = (ss.get("cr_new_id") or "").strip() if pick == NEW_CREW else pick
    skills = list(ss.get("cr_skills") or []) + _split(ss.get("cr_skill_extra") or "")
    skills = list(dict.fromkeys(skills))
    avail = [s for s in slot_ids if s in (ss.get("cr_slots") or [])]
    problems = []
    if not cid:
        problems.append("Enter a crew ID (for example CREW-D).")
    elif pick == NEW_CREW and cid in set(crews["crew_id"]):
        problems.append(f"Crew {cid} already exists; choose it from the list to update it.")
    if not skills:
        problems.append("Choose at least one skill.")
    if not avail:
        problems.append("Choose at least one available time slot.")
    if problems:
        _msgs(*[("error", p) for p in problems])
        return
    row = {"crew_id": cid, "skills": ";".join(skills), "available_slots": ";".join(avail), "max_tasks": str(int(ss.get("cr_max", 5)))}
    new = dict(w)
    if pick == NEW_CREW:
        new["crews"] = pd.concat([crews, pd.DataFrame([row])], ignore_index=True)
        verb = "Added"
    else:
        c2 = crews.copy()
        c2.loc[c2["crew_id"] == cid, list(row)] = list(row.values())
        new["crews"] = c2
        verb = "Updated"
    _commit(new)
    ss.cr_prev = None
    _msgs(("success", f"{verb} crew {cid}: {len(avail)} available slot(s), skills {', '.join(skills)}."))


def remove_crew_cb() -> None:
    ss, w = st.session_state, _w()
    cid = ss.get("rm_crew")
    if not cid:
        return
    new = dict(w)
    new["crews"] = w["crews"][w["crews"]["crew_id"] != cid].reset_index(drop=True)
    _commit(new)
    _msgs(("success", f"Removed crew {cid}. Tasks that only this crew could do will now make the plan infeasible, and HeatWise will say so."))


def show_form_msgs() -> None:
    for kind, text in st.session_state.get("form_msgs", []):
        (st.success if kind == "success" else st.error)(text)


# ------------------------------------------------------------ session state
if "base" not in st.session_state:
    st.session_state.ver = 0
    st.session_state.up_ver = 0
    load_sample()
if "working" not in st.session_state:
    st.session_state.working = {k: v.copy() for k, v in st.session_state.base.items()}

# ------------------------------------------------------------------ shell
html(ui.shell_header())
journey_box = st.container()             # filled once the inputs and the latest run have been evaluated

with st.sidebar:
    html(ui.brand_block())
    html("<div class='hw-side-h'>Workspace</div>")
    st.caption(f"Dataset: {st.session_state.source}")
    st.button("Reset to sample dataset", on_click=reset_sample, width="stretch",
              help="Reloads data/*.csv and discards edits, uploads, scenario and challenge settings.")
    html("<div class='hw-side-h'>Settings</div>")
    with st.expander("Environmental data source"):
        st.radio("Data source", sa.SOURCE_OPTIONS, key="data_source",
                 help="Manual WBGT Input is the default and needs no hardware. The IoT option is a placeholder for future "
                      "work: no device is supported, so nothing can be connected.")
        src_info = sa.describe_source(st.session_state.get("data_source", sa.MANUAL))
        html(ui.source_panel(src_info))
        st.button("Connect device (not available)", disabled=True, key="iot_connect", width="stretch",
                  help="Future work. No IoT device support is implemented.")
        html(ui.source_instructions(src_info))
    with st.expander("Solver settings"):
        time_limit = st.slider("Time limit per CP-SAT pass (seconds)", 2, 30, 10, 1,
                               help="The solver is bounded so the UI never hangs. If the limit is reached the "
                                    "result is labelled 'best found; optimality not proven'.")
        st.caption("Workers: 1 and fixed seed 0, so repeated runs are reproducible.")
    html("<div class='hw-side-h'>Display</div>")
    present_toggle = st.toggle("Presentation mode", key="present",
                               help="Larger KPI and chart typography and a reduced sidebar for a projector. "
                                    "Results and numbers are identical.")
    if not present_toggle:
        html("<div class='hw-side-h'>About</div>")
        with st.expander("What is the 'AI' here?"):
            st.write("Constraint-based automated planning and optimisation with **Google OR-Tools CP-SAT**. "
                     "It is not a machine-learning disease-risk model and not an LLM; there is no runtime LLM "
                     "or paid API.")
        html("<div class='hw-side-h'>Responsible use</div>")
        st.caption("Synthetic data only. Simulation only. A qualified EHS professional must review any plan.")
        st.caption("FUTURE WORK (not built): live WBGT sensor feeds, multi-slot tasks, rest-cycle modelling.")
    else:
        html(ui.chip("SIMULATION ONLY", "amber"))
    html(ui.side_status())

settings = SolverSettings(time_limit_s=float(time_limit), num_workers=1, seed=0)

t_over, t_plan, t_wbgt, t_lab, t_exp = st.tabs(["Operations Overview", "Task Planner", "WBGT Input", "AI Scheduling Lab",
                                                "Explainability & EHS Review"], key="main_tabs", on_change="rerun")

# ================================================================ TASK PLANNER (guided editors first)
working: dict = {}
with t_plan:
    html(ui.page_header("Task Planner", "Enter your tasks, then set each crew's skills and availability. Your values "
                                        "are never changed silently, and every edit marks earlier results stale."))
    planner_status = st.container()          # filled once the inputs have been validated (below)

with t_wbgt:
    html(ui.page_header("WBGT Input", "Enter the WBGT measurement for each work period. Values you type are "
                                      "labelled user-entered; they are never presented as verified site measurements."))
    wbgt_status = st.container()             # filled once the inputs have been validated (below)


@guarded("Task Planner (editors)")
def render_editors() -> None:
    prev = st.session_state.working
    ver = st.session_state.ver
    base = st.session_state.base
    slot_opts = list(dict.fromkeys(s for s in prev["heat_slots"]["slot_id"] if s))
    skills_all = _known_skills(prev)
    show_form_msgs_once()
    for name in st.session_state.load_issues:
        st.error(str(name))

    # ---------------------------------------------------------------- step 1: tasks
    html(ui.section("Step 1 · Tasks"))
    st.caption("One row per task. Choose from the lists; the checks run as you type. Tasks last exactly one slot in this "
               "version, and Movable = false pins a task to its original slot.")
    task_skill_opts = sorted(set(skills_all) | {v for v in base["tasks"]["required_skill"] if v})
    cfg = {}
    for col, (label, helptext) in COLUMN_GUIDE["tasks"].items():
        if col == "workload":
            cfg[col] = st.column_config.SelectboxColumn(label, options=list(WORKLOADS), required=True, help=helptext)
        elif col == "movable":
            cfg[col] = st.column_config.SelectboxColumn(label, options=["true", "false"], required=True, help=helptext)
        elif col == "required_skill":
            cfg[col] = st.column_config.SelectboxColumn(label, options=task_skill_opts, help=helptext)
        elif col in ("earliest_slot", "deadline_slot", "baseline_slot"):
            opts = list(dict.fromkeys(slot_opts + [v for v in base["tasks"][col] if v]))
            cfg[col] = st.column_config.SelectboxColumn(label, options=opts, help=helptext)
        else:
            cfg[col] = st.column_config.TextColumn(label, help=helptext)
    edited = st.data_editor(base["tasks"], key=f"ed_tasks_{ver}", num_rows="dynamic", column_config=cfg, hide_index=True,
                            alt="Editable table: Tasks")
    working["tasks"] = clean(edited, "tasks")

    with st.expander("Add a task (guided form)"):
        with st.form("add_task_form", border=False):
            r1 = st.columns([2, 1, 1])
            r1[0].text_input("Task name", key="nt_name", placeholder="e.g. Quay-side crane inspection")
            r1[1].selectbox("Workload", list(WORKLOADS), key="nt_workload",
                            help="Light / Moderate / Heavy: a coarse planning category (weights 1/2/4), not a metabolic class.")
            r1[2].checkbox("Movable", value=True, key="nt_movable", help="Untick to pin the task to its original slot.")
            r2 = st.columns(2)
            r2[0].selectbox("Required skill", skills_all or [""], key="nt_skill")
            r2[1].text_input("...or a new skill", key="nt_skill_new", help="Leave empty to use the skill chosen on the left.")
            r3 = st.columns(3)
            r3[0].selectbox("Earliest slot", slot_opts or [""], key="nt_earliest")
            r3[1].selectbox("Deadline slot", slot_opts or [""], index=max(len(slot_opts) - 1, 0), key="nt_deadline",
                            help="The latest slot the task may use (inclusive).")
            r3[2].selectbox("Original slot", slot_opts or [""], key="nt_original", help="Where the task sits in the original plan.")
            st.checkbox("Allow this task in every slot (adds visible allow-rules)", value=True, key="nt_allow_all",
                        help="A missing task/slot rule means NOT allowed. The rows are added to the rules table so you can "
                             "see and change them.")
            st.form_submit_button("Add task", on_click=add_task_cb, type="primary")
    with st.expander("Remove a task"):
        ids = list(working["tasks"]["task_id"])
        st.selectbox("Task to remove", ids or [""], key="rm_task")
        st.button("Remove task and its rules", on_click=remove_task_cb, key="rm_task_btn", disabled=not ids)

    # ------------------------------------------------------------- step 2: crews and availability
    html(ui.section("Step 2 · Crews and availability"))
    st.caption("Fictitious crews. A task can only go to a crew whose skills include the task's skill and who is available "
               "in that slot. Skills and slots are semicolon-separated in the table; the guided form below uses lists.")
    cfg = {col: st.column_config.TextColumn(label, help=helptext) for col, (label, helptext) in COLUMN_GUIDE["crews"].items()}
    edited = st.data_editor(base["crews"], key=f"ed_crews_{ver}", num_rows="dynamic", column_config=cfg, hide_index=True,
                            alt="Editable table: Crews")
    working["crews"] = clean(edited, "crews")

    with st.expander("Update crew skills and availability (guided form)"):
        crew_list = list(prev["crews"]["crew_id"])
        pick = st.selectbox("Crew", [*crew_list, NEW_CREW], key="cr_pick")
        if st.session_state.get("cr_prev") != (pick, ver):                 # prefill before the widgets are created
            row = prev["crews"][prev["crews"]["crew_id"] == pick]
            if pick != NEW_CREW and len(row):
                r0 = row.iloc[0]
                st.session_state.cr_skills = [s for s in _split(r0["skills"]) if s in skills_all]
                st.session_state.cr_slots = [s for s in _split(r0["available_slots"]) if s in slot_opts]
                st.session_state.cr_max = int(r0["max_tasks"]) if str(r0["max_tasks"]).strip().isdigit() else 5
            else:
                st.session_state.cr_skills, st.session_state.cr_slots, st.session_state.cr_max = [], [], 5
            st.session_state.cr_prev = (pick, ver)
        if pick == NEW_CREW:
            st.text_input("New crew ID", key="cr_new_id", placeholder="CREW-D")
        st.multiselect("Skills", skills_all, key="cr_skills")
        st.text_input("Add another skill (optional)", key="cr_skill_extra")
        st.multiselect("Available time slots", slot_opts, key="cr_slots")
        st.number_input("Max tasks per day", min_value=0, step=1, key="cr_max")
        st.button("Save crew", on_click=save_crew_cb, type="primary", key="cr_save")
    with st.expander("Remove a crew"):
        st.selectbox("Crew to remove", list(working["crews"]["crew_id"]) or [""], key="rm_crew")
        st.button("Remove crew", on_click=remove_crew_cb, key="rm_crew_btn", disabled=not len(working["crews"]))

    # ---------------------------------------------------------------- advanced (kept, collapsed)
    with st.expander("Advanced settings: allow / deny rules, CSV upload and reset"):
        st.markdown(f"**Dataset source:** {st.session_state.source}")
        st.caption("Uploaded data must be synthetic, public or anonymised, with no personal, student, patient "
                   "or biometric data (PDPA 2010). Files are processed in this session only.")
        st.button("Reset to sample dataset ", on_click=reset_sample, key="reset_planner",
                  help="Discard all edits, uploads, scenario and challenge settings.")
        st.file_uploader("Upload one or more of heat_slots.csv, tasks.csv, crews.csv, assignment_rules.csv",
                         type=["csv"], accept_multiple_files=True, key=f"uploader_{st.session_state.up_ver}",
                         help="File names decide which table is replaced. Other tables are kept.")
        st.button("Load uploaded files", on_click=apply_uploads, type="primary")
        for m in st.session_state.get("upload_msgs", []):
            st.info(m)
        st.markdown("**Allow / deny rules**")
        st.caption(TABLE_HINTS["assignment_rules"])
        cfg = {}
        for col, (label, helptext) in COLUMN_GUIDE["assignment_rules"].items():
            if col == "allowed":
                cfg[col] = st.column_config.SelectboxColumn(label, options=["true", "false"], required=True, help=helptext)
            else:
                cfg[col] = st.column_config.TextColumn(label, help=helptext)
        edited = st.data_editor(base["assignment_rules"], key=f"ed_assignment_rules_{ver}", num_rows="dynamic",
                                column_config=cfg, hide_index=True, alt="Editable table: Allow / deny rules")
        working["assignment_rules"] = clean(edited, "assignment_rules")
        st.markdown("**Field guide**")
        st.markdown(
            "- **Workload** (Light / Moderate / Heavy): a coarse planning category with team-selected planning "
            "weights 1 / 2 / 4. It is not a validated metabolic class.\n"
            "- **Required skill / crew skills:** a task can only go to a crew that lists its skill.\n"
            "- **Earliest / deadline slot:** the window a task may use; the deadline is the latest allowable slot.\n"
            "- **Original slot / Movable:** the original plan's slot; movable=false pins the task there.\n"
            "- **Allow / deny rules:** hypothetical planning restrictions. A missing pair means NOT allowed.\n"
            "- Time slots and WBGT values are edited in the **WBGT Input** tab.")
    for name in ("tasks", "crews", "assignment_rules"):
        st.session_state.working[name] = working[name].copy()


def show_form_msgs_once() -> None:
    msgs = st.session_state.pop("form_msgs", [])
    for kind, text in msgs:
        (st.success if kind == "success" else st.error)(text)


with t_plan:
    render_editors()


# ================================================================ WBGT INPUT
@guarded("WBGT Input")
def render_wbgt() -> None:
    ver = st.session_state.ver
    base_h = st.session_state.base["heat_slots"]
    view = to_edit_view(base_h)
    info = sa.describe_source(st.session_state.get("data_source", sa.MANUAL))
    html(ui.section("Hourly WBGT by time slot"))
    if info["selected"] != sa.MANUAL:
        st.info(info["message"])
    st.caption("Edit a value to replace it. Add a row for another time slot; remove a row to delete a slot. WBGT = Wet Bulb "
               "Globe Temperature, in °C. Time slots must be chronological and one hour long in this version.")
    cfg = {"Time slot": st.column_config.TextColumn("Time slot", help="Unique ID such as S1; tasks, crews and rules refer to it."),
           "Start": st.column_config.TextColumn("Start", help="24-hour HH:MM."),
           "End": st.column_config.TextColumn("End", help="HH:MM, after the start time."),
           "WBGT (°C)": st.column_config.NumberColumn("WBGT (°C)", format="%.1f", step=0.1,
                                                       help="Enter the WBGT measurement for this work period. A value "
                                                            "you type is labelled 'user-entered', not verified.")}
    edited = st.data_editor(view, key=f"wbgt_ed_{ver}", num_rows="dynamic", column_config=cfg, hide_index=True,
                            alt="Editable table: time slot and WBGT in degrees Celsius")
    working["heat_slots"] = clean(merge_wbgt_edits(base_h, edited), "heat_slots")
    st.session_state.working["heat_slots"] = working["heat_slots"].copy()


with t_wbgt:
    render_wbgt()
if "heat_slots" not in working:                    # editor failed: fall back to the last good table
    working["heat_slots"] = st.session_state.working["heat_slots"].copy()
for _t in ("tasks", "crews", "assignment_rules"):
    if _t not in working:
        working[_t] = st.session_state.working[_t].copy()

# --------------------------------------------------- scenario + validation
sc_name = st.session_state.get("sc_name", SCENARIOS[0])
slot_ids = list(working["heat_slots"]["slot_id"]) if "heat_slots" in working else []
crew_ids = list(working["crews"]["crew_id"]) if "crews" in working else []
skills = sorted({s.strip() for v in working["tasks"]["required_skill"] for s in [v] if s.strip()}) \
    if "tasks" in working else []
for key, opts in (("sc_crew", crew_ids), ("sc_skill", skills)):
    if st.session_state.get(key) not in opts:
        st.session_state.pop(key, None)
if "sc_slots" in st.session_state:
    st.session_state.sc_slots = [s for s in st.session_state.sc_slots if s in slot_ids]
eff0, sc_desc = apply_scenario(
    working, sc_name, delta_c=float(st.session_state.get("sc_delta", 2.0)),
    slot_ids=st.session_state.get("sc_slots") or None,      # empty selection -> scenario default (12:00-13:59)
    crew_id=st.session_state.get("sc_crew"), skill=st.session_state.get("sc_skill"))
ch_wbgt = dict(st.session_state.get("ch_wbgt", {}))
ch_locks_ids = dict(st.session_state.get("ch_locks", {}))        # task_id -> slot_id
eff, ch_desc = apply_wbgt_overrides(eff0, ch_wbgt)
report = validate_tables(eff)
problem = report.problem if report.ok else None
baseline = build_baseline(problem) if problem else None
locks: dict = {}
if problem:
    for _tid, _sid in ch_locks_ids.items():
        _si = problem.slot_index(_sid)
        if problem.task(_tid) is not None and _si is not None:
            locks[_tid] = _si
challenge_active = bool(ch_wbgt or locks)
sig = tables_signature(eff) + f"|{time_limit}|{sorted(locks.items())}"
run = st.session_state.get("run")
fresh = bool(run and run["sig"] == sig)


def journey_steps() -> list:
    """State of the five-step workflow, derived only from real app state (inputs valid? fresh result?)."""
    has_sched = bool(fresh and run["result"].has_schedule)

    def errs(*tables) -> list:
        return [i for i in report.errors if i.table in tables]

    n_tasks, n_crews = len(working["tasks"]), len(working["crews"])
    steps = []
    slot_errors = bool(errs("heat_slots"))      # tasks/crews/rules refer to slots, so a slot error cascades into them
    e = errs("tasks", "assignment_rules")
    if slot_errors:
        steps.append(("Enter tasks", "Task Planner — re-checked once the WBGT / time-slot errors are fixed", "todo", "fix WBGT first"))
    elif e:
        steps.append(("Enter tasks", "Task Planner — fix the task errors", "warn", f"{len(e)} errors"))
    elif n_tasks:
        steps.append(("Enter tasks", "Task Planner — tasks and allow-rules are valid", "done", f"{n_tasks} tasks"))
    else:
        steps.append(("Enter tasks", "Task Planner — add at least one task", "current", "no tasks"))
    e = errs("crews")
    if slot_errors:
        steps.append(("Set crew availability", "Task Planner — re-checked once the WBGT / time-slot errors are fixed", "todo",
                      "fix WBGT first"))
    elif e:
        steps.append(("Set crew availability", "Task Planner — fix the crew errors", "warn", f"{len(e)} errors"))
    elif n_crews:
        steps.append(("Set crew availability", "Task Planner — crews, skills and availability are valid", "done", f"{n_crews} crews"))
    else:
        steps.append(("Set crew availability", "Task Planner — add at least one crew", "current", "no crews"))
    e = errs("heat_slots")
    origins = sorted({str(o).lower() for o in working["heat_slots"]["data_origin"]})
    src_note = "synthetic demo" if origins == ["synthetic"] else ("user-entered" if origins == ["user-entered"] else "mixed sources")
    if e:
        steps.append(("Enter WBGT", "WBGT Input — fix the WBGT errors", "warn", f"{len(e)} errors"))
    elif len(working["heat_slots"]):
        steps.append(("Enter WBGT", "WBGT Input — one value per time slot", "done", src_note))
    else:
        steps.append(("Enter WBGT", "WBGT Input — add the time slots", "current", "no slots"))
    lab = "AI Scheduling Lab — press Generate Optimised Schedule"
    if not report.ok:
        steps.append(("Optimise schedule", lab, "todo", "fix inputs"))
    elif fresh and has_sched:
        steps.append(("Optimise schedule", lab, "done", run["result"].status))
    elif fresh:
        steps.append(("Optimise schedule", lab + " (no schedule was produced)", "warn", run["result"].status))
    elif run:
        steps.append(("Optimise schedule", lab + " (inputs changed since the last run)", "current", "re-run"))
    else:
        steps.append(("Optimise schedule", lab, "current", ""))
    steps.append(("Review results", "AI Scheduling Lab and Explainability & EHS Review — schedule, reasons, export",
                  "ready" if has_sched else "todo", ""))
    return steps


with journey_box:
    html(ui.journey(journey_steps()))


def issues_panel(rep) -> None:
    if rep.errors:
        st.error(f"{len(rep.errors)} error(s) must be fixed before optimising. HeatWise will not guess or "
                 "silently repair inputs.")
    if rep.issues:
        df = pd.DataFrame([{"severity": i.severity, "table": i.table, "line": i.row or "", "column": i.column or "",
                            "message": i.message} for i in rep.issues])
        st.dataframe(df, hide_index=True)
    else:
        st.success("All four tables passed validation.")


with wbgt_status:
    wh = working["heat_slots"]
    h_issues = [i for i in report.issues if i.table == "heat_slots"]
    base_h = st.session_state.base["heat_slots"]
    changed = [s for s, o in zip(wh["slot_id"], wh["data_origin"]) if str(o).lower() != "synthetic"]
    html(ui.wbgt_source_line(wh["data_origin"] if len(wh) else ["synthetic"], len(changed), len(wh)))
    if changed:
        st.caption("Changed by you: " + ", ".join(changed) + ". These values are user-entered and are not verified site measurements.")
    if any(i.severity == "error" for i in h_issues):
        st.error("Fix these WBGT / time-slot errors before optimising: " + " | ".join(str(i) for i in h_issues if i.severity == "error"))
    for i in (x for x in h_issues if x.severity == "warning"):
        st.warning(str(i))
    if not h_issues:
        st.success("WBGT values and time slots passed validation.")


with planner_status:
    n_err, n_warn = len(report.errors), len(report.warnings)
    k = st.columns(3)
    k[0].markdown(ui.kpi_card("Input status", "VALID" if report.ok else "ERRORS",
                              "All four tables passed validation" if report.ok else "Fix the errors below to optimise",
                              "green" if report.ok else "red", "check" if report.ok else "alert"),
                  unsafe_allow_html=True)
    k[1].markdown(ui.kpi_card("Errors", n_err, "must be fixed", "red" if n_err else "teal", "alert"),
                  unsafe_allow_html=True)
    k[2].markdown(ui.kpi_card("Warnings", n_warn, "worth a look; not blocking", "amber" if n_warn else "teal",
                              "alert"), unsafe_allow_html=True)


@guarded("Task Planner (checks)")
def render_planner_extras() -> None:
    with st.expander("Validation details and original-plan check", expanded=bool(report.errors)):
        html(ui.section("Input validation"))
        issues_panel(report)
        st.button("Add explicit allow-rows for task/slot pairs with no rule", on_click=add_missing_rules,
                  help="Optional helper: appends visible 'allowed=true' rows. HeatWise never adds them silently.")
        if problem:
            html(ui.section("Originally assigned tasks (baseline)"))
            if baseline.valid:
                st.success("Baseline is valid under all hard constraints. Baseline crews are derived "
                           "deterministically because tasks.csv stores baseline slots only.")
            else:
                st.error("**Baseline invalid** — the original plan breaks hard constraints, so no before/after "
                         "improvement is calculated from it:")
                for v in baseline.violations:
                    st.write(f"- {v.code}: {v.message}")
            cm = baseline.crew_map or {}
            rows = [{"Task": t.task_id, "Name": t.task_name, "Workload": t.workload, "Fixed": not t.movable,
                     "Original slot": slot_label(problem, t.baseline), "Original crew": cm.get(t.task_id, "—"),
                     "Hypothetical WBGT (°C)": problem.slots[t.baseline].wbgt_c} for t in problem.tasks]
            st.dataframe(pd.DataFrame(rows), hide_index=True)
            show_chart(viz.gantt_figure(problem, placements_from_baseline(problem, baseline),
                                        "Original plan (slot per task)"), "gantt_orig_planner",
                       "Gantt chart of the original plan: one bar per task in its original slot")
    footer()


with t_plan:
    render_planner_extras()


@guarded("WBGT Input (preview)")
def render_wbgt_preview() -> None:
    if problem:
        html(ui.section("Preview"))
        show_chart(viz.wbgt_figure(problem, None if {s.data_origin.lower() for s in problem.slots} == {"synthetic"}
                                   else "WBGT by slot (as entered; not independently verified)"),
                   "wbgt_chart_input", "Bar chart of WBGT for each one-hour slot")
    footer()


with t_wbgt:
    render_wbgt_preview()


# ================================================================ OPERATIONS OVERVIEW
with t_over:
    @guarded("Operations Overview")
    def render_overview() -> None:
        html(ui.page_header("Operations Overview", "A fictional outdoor port / industrial yard planning day. Pick a "
                            "scenario, check the inputs, then solve in the AI Scheduling Lab."))
        with st.container(border=True, key="scenario_card"):
            st.markdown("**Scenario picker**")
            st.radio("Scenario picker", SCENARIOS, key="sc_name", horizontal=True, label_visibility="collapsed",
                     help="Each scenario transforms the loaded data; the optimiser then re-solves it.")
            if sc_name == "Midday higher WBGT":
                pc = st.columns(2)
                with pc[0]:
                    st.slider("Raise hypothetical WBGT by (°C)", 0.5, 6.0, 2.0, 0.5, key="sc_delta")
                with pc[1]:
                    st.multiselect("In slot(s)", slot_ids, default=None, key="sc_slots",
                                   placeholder="Default: slots starting 12:00–13:59")
            elif sc_name == "Crew unavailable":
                if crew_ids:
                    st.selectbox("Crew that becomes unavailable", crew_ids, index=len(crew_ids) - 1, key="sc_crew")
            elif sc_name.startswith("Infeasible"):
                if skills:
                    st.selectbox("Skill removed from every crew", skills,
                                 index=skills.index("lifting") if "lifting" in skills else 0, key="sc_skill")
            html(ui.card("Scenario in effect", f"<p>{ui.esc(sc_desc)}</p>", "teal"))
        if problem is None:
            st.error("The current data has validation errors, so the overview cannot be drawn. "
                     "Open **Task Planner** to see and fix them.")
            issues_panel(report)
            footer()
            return

        with st.container(border=True, key="next_step"):
            c1, c2 = st.columns([2, 3])
            with c1:
                html("<div class='hw-nextstep'><p><b>Next:</b> enter your tasks and crews, check the WBGT values, then "
                     "generate the schedule. Your scenario, edits and results are kept.</p></div>")
            with c2:
                b1, b2 = st.columns(2)
                b1.button("Review tasks", on_click=go_tab, args=("Task Planner",), key="go_planner", width="stretch",
                          help="Open the Task Planner (steps 1 and 2).")
                b2.button("Open AI Scheduling Lab", on_click=go_tab, args=("AI Scheduling Lab",), key="go_lab",
                          type="primary", width="stretch", help="Open the AI Scheduling Lab to optimise (step 4).")
        n_fixed = sum(not t.movable for t in problem.tasks)
        capacity = sum(c.max_tasks for c in problem.crews)
        k = st.columns(4)
        k[0].markdown(ui.kpi_card("Time slots", len(problem.slots),
                                  f"{problem.slots[0].start}–{problem.slots[-1].end}, one-hour slots",
                                  "teal", "clock"), unsafe_allow_html=True)
        k[1].markdown(ui.kpi_card("Tasks", len(problem.tasks), f"{len(problem.tasks) - n_fixed} movable · "
                                                                  f"{n_fixed} fixed", "blue", "list"),
                      unsafe_allow_html=True)
        k[2].markdown(ui.kpi_card("Crews", len(problem.crews), f"fictitious IDs · capacity {capacity} tasks",
                                  "teal", "users"), unsafe_allow_html=True)
        if baseline.valid:
            k[3].markdown(ui.kpi_card("Original plan", "VALID", f"proxy score {baseline.cost_tenths / 10:.1f} units",
                                      "green", "check"), unsafe_allow_html=True)
        else:
            k[3].markdown(ui.kpi_card("Original plan", "INVALID", f"{len(baseline.violations)} hard-constraint "
                                                                  "violation(s); see Task Planner", "red", "alert"),
                          unsafe_allow_html=True)

        all_synthetic = {s.data_origin.lower() for s in problem.slots} == {"synthetic"}
        left, right = st.columns([1.7, 1])
        with left:
            html(ui.section("WBGT by slot"))
            html(ui.hypothetical_notice() if all_synthetic else ui.hypothetical_notice(
                "WBGT as entered by the user: a planning input, not a forecast and not independently verified."))
            show_chart(viz.wbgt_figure(problem, None if all_synthetic else "WBGT by slot (as entered; not independently verified)"),
                       "wbgt_chart", "Bar chart of WBGT for each one-hour slot")
            vals = [(s.wbgt_c, s.slot_id) for s in problem.slots]
            lo, hi = min(vals), max(vals)
            html(ui.chip(f"Coolest: {lo[1]} {lo[0]:.1f} °C", "teal") +
                 ui.chip(f"Hottest: {hi[1]} {hi[0]:.1f} °C", "amber") +
                 ui.chip(f"Spread: {hi[0] - lo[0]:.1f} °C") + ui.chip("hypothetical" if all_synthetic else "user-entered", "grey"))
        with right:
            html(ui.section("Data provenance"))
            origins = ", ".join(sorted({s.data_origin for s in problem.slots}))
            html(ui.card("Synthetic and reproducible" if all_synthetic else "Includes user-entered WBGT",
                         ui.bullets([f"Label: {SYNTHETIC_LABEL}", f"WBGT origin field: {origins}",
                                     f"Source: {st.session_state.source}",
                                     "Generator: scripts/generate_synthetic_data.py, seed 2026",
                                     "No personal or biometric data; crews are fictitious IDs"]), "teal" if all_synthetic else "amber"))
            html(ui.section("Simulation only"))
            html(ui.card("Human review required",
                         "<p>" + ui.esc(DISCLAIMER) + "</p><p>The optimiser proposes a plan for a human to "
                         "review. It does not approve or authorise any work, and its output is not a certification.</p>", "amber"))
        html(ui.section("Original plan"))
        show_chart(viz.gantt_figure(problem, placements_from_baseline(problem, baseline),
                                    "Original plan (slot per task)"), "gantt_orig_overview",
                   "Gantt chart of the original plan: one bar per task in its original slot")
        footer()

    render_overview()

# ================================================================ AI SCHEDULING LAB
with t_lab:
    @guarded("AI Scheduling Lab")
    def render_lab() -> None:
        html(ui.page_header("AI Scheduling Lab", "Generate a proposed schedule from your tasks, crews and WBGT values. The "
                            "optimiser runs on your data each time; nothing here is pre-computed."))
        hero_slot = st.container()          # presentation mode: the result highlight goes here, above the controls
        if problem is None:
            st.error("**Cannot optimise:** the inputs have validation errors. Fix them in *Task Planner*:")
            for i in report.errors[:12]:
                st.write(f"- {i}")
            footer()
            return
        n_run = st.session_state.get("n_runs", 0)
        r = st.session_state.get("run")

        with st.container(border=True, key="run_panel"):
            c1, c2 = st.columns([3, 2])
            with c1:
                chips = (ui.chip(f"Scenario: {sc_name}", "teal") + ui.chip(f"{len(problem.tasks)} tasks") +
                         ui.chip(f"{len(problem.crews)} crews") + ui.chip(f"{len(problem.slots)} slots") +
                         ui.chip(f"Time limit {time_limit} s per pass") +
                         (ui.chip("Judge challenge active", "amber") if challenge_active else ""))
                html(f"<div>{chips}</div>")
                clicked = st.button("Generate Optimised Schedule", type="primary", key="optimise_btn",
                                    help="Runs the CP-SAT optimiser on the data as currently edited and "
                                         "scenario-adjusted.")
            with c2:
                if not r:
                    html(ui.empty_state("No result yet", "Press Generate Optimised Schedule to compute one."))
                elif r["sig"] != sig:
                    html(ui.empty_state("Result is stale", "Inputs, scenario or settings changed since run "
                                                           f"#{r['n']}."))
                else:
                    html(ui.empty_state("Result is current", f"Run #{r['n']} at {r['at']} matches the inputs "
                                                             "shown above."))

        with st.expander("Advanced settings: Judge challenge and scenario testing — change a hypothetical WBGT value or lock a task, "
                         "then re-run the real optimiser", expanded=challenge_active):
            slot_opts = [s_.slot_id for s_ in problem.slots]
            cA, cB = st.columns(2)
            with cA:
                st.markdown("**Change a hypothetical WBGT value**")
                sl = st.selectbox("Slot", slot_opts, key="ch_slot")
                cur = next(s_.wbgt_c for s_ in problem.slots if s_.slot_id == sl)
                if st.session_state.get("ch_slot_prev") != (sl, cur):
                    st.session_state["ch_value"] = float(cur)
                    st.session_state["ch_slot_prev"] = (sl, cur)
                st.number_input("New hypothetical WBGT (°C)", min_value=0.0, max_value=50.0, step=0.1,
                                format="%.1f", key="ch_value")
                st.button("Apply WBGT change & re-run optimiser", on_click=ch_apply_wbgt, key="ch_apply_wbgt")
            with cB:
                st.markdown("**Lock a task into a slot** (extra hard constraint)")
                tsel = st.selectbox("Task", [t_.task_id for t_ in problem.tasks], key="ch_task")
                if st.session_state.get("ch_task_prev") != tsel:
                    st.session_state["ch_lock_slot"] = problem.slots[problem.task(tsel).baseline].slot_id
                    st.session_state["ch_task_prev"] = tsel
                st.selectbox("Lock to slot", slot_opts, key="ch_lock_slot")
                st.button("Lock task & re-run optimiser", on_click=ch_apply_lock, key="ch_apply_lock")
            if challenge_active:
                parts = [f"{k}: WBGT set to {v:.1f} °C" for k, v in ch_wbgt.items()] + \
                        [f"{k} locked at {v}" for k, v in ch_locks_ids.items()]
                st.info("Active challenge — " + "; ".join(parts))
                st.button("Clear challenge & re-run", on_click=ch_clear, key="ch_clear")
            st.caption("Challenges are applied to the data, then the real CP-SAT optimiser re-solves from scratch. "
                       "An impossible lock returns INFEASIBLE with the reason; nothing is relaxed.")

        auto = st.session_state.pop("auto_run", False)
        if clicked or auto:
            with st.spinner("Solving with OR-Tools CP-SAT…"):
                t0 = time.perf_counter()
                bcrews = baseline.crew_map if baseline.valid else None
                result = optimise(problem, settings, baseline_crews=bcrews, locks=locks or None)
                expl = explain(problem, baseline, result, settings, locks=locks or None) \
                    if result.has_schedule else None
                curve = tradeoff_curve(problem, settings, locks or None, bcrews) if result.has_schedule else []
                ref = None
                if challenge_active:                       # same scenario, without the challenge
                    rep0 = validate_tables(eff0)
                    if rep0.ok:
                        b0 = build_baseline(rep0.problem)
                        r0 = optimise(rep0.problem, settings, baseline_crews=b0.crew_map if b0.valid else None)
                        ref = dict(problem=rep0.problem, baseline=b0, result=r0)
                total = time.perf_counter() - t0
            st.session_state.n_runs = n_run + 1
            st.session_state.run = dict(
                sig=sig, problem=problem, baseline=baseline, result=result, expl=expl, curve=curve, ref=ref,
                scenario=sc_name, desc=sc_desc, total=total, n=n_run + 1, at=datetime.now().strftime("%H:%M:%S"),
                challenge={"wbgt_overrides_c": ch_wbgt, "locks": ch_locks_ids, "description": ch_desc})
            st.rerun()
        if not r:
            st.info("No result yet. Press **Generate Optimised Schedule** to compute one.")
            footer()
            return
        if r["sig"] != sig:
            st.warning("The inputs, scenario or solver settings changed since the last run, so that result is "
                       "hidden as stale. Press **Generate Optimised Schedule** to recompute.")
            footer()
            return
        res, base, p, ex = r["result"], r["baseline"], r["problem"], r["expl"]
        st.caption(f"Run #{r['n']} at {r['at']} · scenario: {r['scenario']} · recomputed from current data")

        show_status(res)
        if not res.has_schedule:
            st.markdown("**No schedule was produced and no constraint was relaxed.** Reasons / diagnostics:")
            for m in res.messages:
                st.write(f"- {m}")
            if res.status == "INFEASIBLE":
                st.markdown("**What to try:** restore availability or skills, widen a task window, or lift a "
                            "specific allow-rule in *Task Planner*, then re-run. HeatWise will not do this for you.")
            elif res.status == "UNKNOWN":
                st.markdown("**What to try:** raise the time limit in the sidebar and re-run. UNKNOWN is not a "
                            "proof that the problem is infeasible.")
            footer()
            return

        cmp = compare_scores(base.cost_tenths, res.cost_tenths, base.valid, res.primary_proven)
        if present:                                          # the result is the highlight of presentation mode
            with hero_slot:
                html(ui.result_hero(res.status, cmp.optimised_units, cmp.baseline_units, cmp.pct_change, res.moves,
                                    sum(t.movable for t in p.tasks), cmp.message))

        opt_pl = [(a.task_id, a.slot_index, a.crew_id) for a in res.assignments]
        base_pl = placements_from_baseline(p, base)
        moved = {a.task_id for a in res.assignments if a.slot_index != p.task(a.task_id).baseline}
        amap = {a.task_id: a for a in res.assignments}
        rel = relative_tenths(p.slots)

        # ---- the proposed schedule comes first, in plain terms
        html(ui.section("Proposed schedule"))
        rows = []
        for t in p.tasks:
            a = amap[t.task_id]
            sl = p.slots[a.slot_index]
            status = ("Fixed task" if not t.movable else "Locked by judge challenge" if t.task_id in locks
                      else "Moved" if t.task_id in moved else "Unchanged")
            rows.append({"Task": t.task_id, "Task name": t.task_name, "Assigned crew": a.crew_id,
                         "Scheduled time": f"{sl.start}–{sl.end} ({sl.slot_id})", "Workload": t.workload,
                         "Moved": t.task_id in moved, "Status": status, "_s": a.slot_index})
        sched_df = pd.DataFrame(rows).sort_values(["_s", "Task"], kind="stable").drop(columns="_s")
        st.dataframe(sched_df, hide_index=True)
        st.caption(f"{res.moves} of {sum(t.movable for t in p.tasks)} movable tasks moved; "
                   f"{sum(not t.movable for t in p.tasks)} fixed. A proposal for human review, not an approved plan.")
        chips = ""
        for t in p.tasks:
            a = amap[t.task_id]
            w = workload_weight(t.workload)
            chips += ui.move_chip(t.task_id, p.slots[t.baseline].slot_id, p.slots[a.slot_index].slot_id,
                                  w * rel[a.slot_index] - w * rel[t.baseline], fixed=not t.movable,
                                  locked=t.task_id in locks)
        with st.expander("Task movement summary (chips)"):
            html(f"<div>{chips}</div>")
            st.caption("Chip colour shows only the change in that task's experimental score contribution (teal lower, "
                       "amber higher, grey unchanged) — not a safety judgement.")

        # ---- schedule views
        html(ui.section("Schedule views"))
        view = st.radio("View", ["Current Schedule", "Proposed Schedule", "Compare Both"], index=1, horizontal=True,
                        key="sched_view", label_visibility="collapsed",
                        help="Current = the original plan. Proposed = the optimised plan. Compare Both shows them one above the other.")
        if view in ("Current Schedule", "Compare Both"):
            show_chart(viz.gantt_figure(p, base_pl, "CURRENT — original plan"), "gantt_before",
                       "Gantt chart of the current (original) plan")
        if view in ("Proposed Schedule", "Compare Both"):
            show_chart(viz.gantt_figure(p, opt_pl, "PROPOSED — optimised plan (thick outline = moved, dotted = "
                                                   "original slot)", moved,
                                        ghosts={tid: p.task(tid).baseline for tid in moved}), "gantt_after",
                       "Gantt chart of the proposed (optimised) plan; moved tasks have a thick outline and a dotted "
                       "outline marks their original slot")
        st.caption("Fill = workload category (teal Light, blue Moderate, amber Heavy). Task bars are labelled "
                   "with the assigned crew.")

        # ---- experimental score: a secondary summary
        html(ui.section("Experimental planning score (secondary summary)"))
        k = st.columns(3)                                   # key comparison first, solver facts below
        k[0].metric("Original score", f"{cmp.baseline_units:.1f}" if cmp.baseline_units is not None else "invalid")
        k[1].metric("Optimised score", f"{cmp.optimised_units:.1f}",
                    f"{cmp.pct_change:+.1f}%" if cmp.pct_change is not None else "n/a", delta_color="off")
        k[2].metric("Tasks moved", f"{res.moves} of {sum(t.movable for t in p.tasks)}", "movable tasks",
                    delta_color="off")
        st.info(cmp.message)
        if not present:
            st.caption("An experimental planning score in relative planning-priority units: it has no clinical meaning, "
                       "is not a verified safety improvement and not a validated heat-risk assessment. A lower value is "
                       "not 'safer'.")

        ref = r.get("ref")
        if ref:
            html(ui.section("Judge-challenge impact (real re-solve of the same scenario, without the challenge)"))
            r0 = ref["result"]
            if r0.has_schedule:
                m0 = {a.task_id: a.slot_index for a in r0.assignments}
                diff = [f"{a.task_id}: {ref['problem'].slots[m0[a.task_id]].slot_id} → "
                        f"{p.slots[a.slot_index].slot_id}" for a in res.assignments if m0[a.task_id] != a.slot_index]
                k4 = st.columns(2)
                k4[0].metric("Score without challenge", f"{r0.cost_tenths / 10:.1f}")
                k4[1].metric("Score with challenge", f"{res.cost_tenths / 10:.1f}",
                             f"{(res.cost_tenths - r0.cost_tenths) / 10:+.1f}", delta_color="off")
                k5 = st.columns(2)
                k5[0].metric("Moves without / with", f"{r0.moves} / {res.moves}")
                k5[1].metric("Tasks placed differently", len(diff))
                st.write("Differences: " + (", ".join(diff) if diff else "none — the challenge did not change "
                                            "the plan."))
                st.caption("Both scores are optimal values of the experimental proxy on their own hypothetical "
                           "inputs; a WBGT change alters the inputs, so the two numbers are not a before/after "
                           "improvement.")
            else:
                st.warning("Without the challenge the same scenario has no feasible schedule: " + r0.headline)

        with st.expander("Original vs proposed: full move details"):
            rows = []
            for t in p.tasks:
                a = amap[t.task_id]
                w = workload_weight(t.workload)
                rows.append({"Task": t.task_id, "Name": t.task_name, "Workload": t.workload,
                             "Moved": a.slot_index != t.baseline, "From": slot_label(p, t.baseline),
                             "To": slot_label(p, a.slot_index), "Crew": a.crew_id,
                             "Δ contribution (units)": (w * rel[a.slot_index] - w * rel[t.baseline]) / 10,
                             "Within window": t.earliest <= a.slot_index <= t.deadline,
                             "Window": f"{p.slots[t.earliest].slot_id}–{p.slots[t.deadline].slot_id}"})
            st.dataframe(pd.DataFrame(rows).sort_values("Moved", ascending=False, kind="stable"), hide_index=True)

        more = st.expander("Advanced settings: solver details, trade-off analysis and graphs")
        with more:
            k2 = st.columns(3)                              # technical solver facts live here, not in the main view
            k2[0].metric("Solver", res.status)
            k2[1].metric("Solve time", f"{res.solve_seconds:.2f} s")
            k2[2].metric("Model size", f"{res.n_variables} vars")
            v_heat, v_score, v_staff = st.tabs(["Heat vs workload", "Score & trade-off", "Staffing & verification"])
        with v_heat:
            html(ui.hypothetical_notice())
            show_chart(viz.workload_vs_wbgt_figure(p, base_pl, opt_pl), "heat_vs_workload",
                       "Stacked workload per slot for the original and optimised plans, with the hypothetical "
                       "WBGT line")
            st.caption("Each block is one task (height = planning weight). The line is the hypothetical WBGT. The "
                       "optimiser pushes high-weight tasks toward lower relative WBGT slots when the hard "
                       "constraints allow it — a statement about the proxy score, not about risk.")
            show_chart(viz.contribution_figure(ex.tasks), "contribution_chart",
                       "Per-task contribution to the experimental score, original versus optimised")
        with v_score:
            c = st.columns(2)
            with c[0]:
                show_chart(viz.score_figure(cmp.baseline_units, cmp.optimised_units), "score_chart",
                           "Bar chart comparing original and optimised experimental scores")
            with c[1]:
                curve = r.get("curve") or []
                if curve:
                    show_chart(viz.tradeoff_figure(curve, cmp.baseline_units if base.valid else None),
                               "tradeoff_chart", "Line chart of the lowest score reachable with at most k moved "
                                                 "tasks")
            if curve:
                html(ui.section("Trade-off: experimental score vs operational disruption"))
                html(ui.card("What the curve shows", ui.bullets(tradeoff_summary(curve, res)), "teal"))
                st.caption("Each point is a real CP-SAT solve with a cap on moved tasks. The objective is "
                           "unchanged: score first, then moves. Moves count slot changes from the submitted baseline.")
        with v_staff:
            u = st.columns(2)
            with u[0]:
                show_chart(viz.crew_load_figure(p, opt_pl), "crew_load", "Tasks assigned per crew versus max_tasks")
            with u[1]:
                show_chart(viz.crew_slot_grid(p, opt_pl), "crew_grid", "Crew by slot occupancy grid")
            html(ui.section("Hard-constraint verification (independent pure-Python validator)"))
            st.caption("Re-checked from the extracted assignments without consulting the solver.")
            chk = pd.DataFrame([{"Code": c_.code, "Constraint": c_.name, "Result": "PASS" if c_.passed else "FAIL",
                                 "Detail": c_.detail} for c_ in res.report.checks])
            st.dataframe(chk, hide_index=True)
            if not present:
                with st.expander("Solver details"):
                    st.json({"status": res.status, "pass1_status": res.pass1_status,
                             "pass2_status": res.pass2_status, "primary_proven_optimal": res.primary_proven,
                             "secondary_proven_optimal": res.secondary_proven, "variables": res.n_variables,
                             "constraints": res.n_constraints, "solve_seconds": round(res.solve_seconds, 4),
                             "time_limit_per_pass_s": settings.time_limit_s, "workers": settings.num_workers,
                             "seed": settings.seed, "total_incl_explanations_s": round(r["total"], 3)})
        footer()

    render_lab()

# ================================================================ EXPLAINABILITY & EHS REVIEW
with t_exp:
    @guarded("Explainability & EHS Review")
    def render_explain() -> None:
        html(ui.page_header("Explainability & EHS Review", "Every explanation is generated from the schedule just "
                            "computed. HeatWise produces a planning proposal only."))
        html(ui.review_banner())
        st.caption("There is deliberately no approval button: a qualified EHS professional must review any plan "
                   "against site measurements and official guidance.")
        r = st.session_state.get("run")
        if not r or r["sig"] != sig:
            html(ui.empty_state("No explanations yet", "Press Generate Optimised Schedule in the AI Scheduling Lab (with the "
                                                       "current inputs) to generate them."))
            st.info("Press **Generate Optimised Schedule** in the AI Scheduling Lab (with the current inputs) to generate "
                    "explanations.")
            footer()
            return
        res, base, p, ex = r["result"], r["baseline"], r["problem"], r["expl"]
        if ex is None:
            show_status(res)
            for m in res.messages:
                st.write(f"- {m}")
            st.download_button("Download result JSON (no schedule)", result_json(p, base, res, None),
                               "heatwise_result.json", "application/json")
            footer()
            return
        html(ui.status_line(res.status, res.headline))
        st.markdown(f"**Result status:** {res.headline}")
        n_moved = sum(t.moved for t in ex.tasks)
        n_fixed = sum(not t.movable for t in ex.tasks)
        n_locked = sum(t.locked for t in ex.tasks)
        html(ui.chip(f"{n_moved} moved", "teal") + ui.chip(f"{len(ex.tasks) - n_moved - n_fixed} kept") +
             ui.chip(f"{n_fixed} fixed", "fixed") + (ui.chip(f"{n_locked} locked by judge", "amber") if n_locked else ""))
        with st.expander("Advanced settings: score contribution chart"):
            show_chart(viz.contribution_figure(ex.tasks), "contrib_exp",
                       "Per-task contribution to the experimental score, original versus optimised")

        html(ui.section("Why each task is where it is"))
        st.caption("Generated from the schedule just computed: every number below is read from the solver output "
                   "and the input data, and alternatives are real counterfactual re-solves.")
        flt = st.radio("Show", ["All tasks", "Moved", "Kept", "Fixed"], horizontal=True, key="ex_filter")
        slot_times = {s.slot_id: f"{s.start}–{s.end}" for s in p.slots}
        shown = [t for t in sorted(ex.tasks, key=lambda x: (not x.moved, x.task_id))
                 if flt == "All tasks" or (flt == "Moved" and t.moved) or (flt == "Fixed" and not t.movable)
                 or (flt == "Kept" and not t.moved and t.movable)]
        if not shown:
            html(ui.empty_state("No tasks in this view", "Choose another filter."))
        for t in shown:
            tag = f"MOVED {t.baseline_slot} → {t.assigned_slot}" if t.moved else (
                "FIXED" if not t.movable else f"kept at {t.assigned_slot}")
            with st.expander(f"{t.task_id} · {t.task_name} — {tag}"):
                html(ui.assignment_card(t, slot_times, include_review=False))
                st.write(t.reason)
                if t.alternatives:
                    st.markdown("**Alternative allowed slots (counterfactual re-solves):**")
                    st.dataframe(pd.DataFrame([{
                        "Slot": a.slot_id, "Hypothetical WBGT (°C)": a.wbgt_c, "Crews able": ", ".join(a.crews),
                        "Best total score if forced here": None if a.cf_total_tenths is None else a.cf_total_tenths / 10}
                        for a in t.alternatives]), hide_index=True)
                    for a in t.alternatives:
                        st.caption(f"{a.slot_id}: {a.note}")
                if t.restrictions:
                    st.markdown("**Restrictions applied to this task:**")
                    st.dataframe(pd.DataFrame([{"Slot": x["slot"], "Excluded because": "; ".join(x["reasons"])}
                                               for x in t.restrictions]), hide_index=True)
                html(ui.task_review_notice())
        c = st.columns(2)
        with c[0]:
            html(ui.card("Experimental weighting", f"<p>{ui.esc(ex.weighting_note)}</p>", "amber"))
            html(ui.card("Evidence & assumptions", ui.bullets(ex.assumptions)))
        with c[1]:
            html(ui.card("Missing real-world validation", ui.bullets(ex.missing_validations), "red"))
            html(ui.card("Hard-constraint checks", ui.bullets(
                [f"{'PASS' if c_.passed else 'FAIL'} — {c_.code}: {c_.name}" for c_ in res.report.checks]),
                "teal"))
        with st.expander(f"All explicit restrictions in this data ({len(ex.denied_rules)} denied task/slot pairs)"):
            st.dataframe(pd.DataFrame(ex.denied_rules, columns=["task_id", "slot_id", "reason"]), hide_index=True)
        html(ui.section("Export"))
        e = st.columns(3)
        e[0].download_button("Schedule (CSV)", schedule_csv(p, base, res), "heatwise_schedule.csv", "text/csv")
        e[1].download_button("Explanations (CSV)", explanations_csv(ex), "heatwise_explanations.csv", "text/csv")
        e[2].download_button("Full result (JSON)",
                             result_json(p, base, res, ex, r.get("curve"), r.get("challenge")),
                             "heatwise_result.json", "application/json")
        footer()

    render_explain()
