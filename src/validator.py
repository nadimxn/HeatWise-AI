"""Two independent layers of validation.

1. ``validate_tables``  - turns raw CSV text tables into a typed ``Problem`` and
   reports every schema / type / reference problem (not just the first).
2. ``validate_schedule`` - pure-Python re-check of a set of assignments against
   all hard constraints. It never consults the solver or the model.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Iterable, Optional

from .planning_score import has_sub_tenth_precision
from .schemas import (
    TABLE_COLUMNS, WORKLOADS, Assignment, Crew, Issue, Problem, Slot, Task,
)

_TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})$")
_TRUE = {"true", "t", "yes", "y", "1"}
_FALSE = {"false", "f", "no", "n", "0"}


def parse_bool(value: str) -> Optional[bool]:
    v = str(value).strip().lower()
    if v in _TRUE:
        return True
    if v in _FALSE:
        return False
    return None


def parse_list(value: str) -> list:
    """Semicolon- or comma-delimited list; blanks removed, order kept."""
    return [p.strip() for p in re.split(r"[;,]", str(value)) if p.strip()]


def parse_minutes(value: str) -> Optional[int]:
    m = _TIME_RE.match(str(value).strip())
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2))
    if h > 23 or mi > 59:
        return None
    return h * 60 + mi


def _parse_int(value: str) -> Optional[int]:
    s = str(value).strip()
    try:
        f = float(s)
    except ValueError:
        return None
    if not math.isfinite(f) or f != int(f):
        return None
    return int(f)


@dataclass
class ValidationReport:
    problem: Optional[Problem]
    issues: list = field(default_factory=list)

    @property
    def errors(self) -> list:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self) -> list:
        return [i for i in self.issues if i.severity == "warning"]

    @property
    def ok(self) -> bool:
        return self.problem is not None and not self.errors


def _check_columns(tables: dict, issues: list) -> bool:
    ok = True
    for name, cols in TABLE_COLUMNS.items():
        df = tables.get(name)
        if df is None:
            issues.append(Issue("error", name, None, None, "Table is missing."))
            ok = False
            continue
        missing = [c for c in cols if c not in df.columns]
        if missing:
            issues.append(Issue("error", name, 1, None,
                                f"Missing required column(s): {', '.join(missing)}."))
            ok = False
        extra = [c for c in df.columns if c not in cols]
        if extra:
            issues.append(Issue("warning", name, 1, None,
                                f"Unknown column(s) ignored: {', '.join(extra)}."))
    return ok


def validate_tables(tables: dict) -> ValidationReport:
    """Validate raw string tables and build a Problem. Collects all issues."""
    issues: list = []
    if not _check_columns(tables, issues):
        return ValidationReport(None, issues)

    def err(t, row, col, msg):
        issues.append(Issue("error", t, row, col, msg))

    def warn(t, row, col, msg):
        issues.append(Issue("warning", t, row, col, msg))

    # ------------------------------------------------------------- heat_slots
    slots = []
    seen = {}
    prev_end = None
    df = tables["heat_slots"]
    if len(df) == 0:
        err("heat_slots", None, None, "At least one time slot is required.")
    for i, r in df.iterrows():
        line = i + 2
        sid = r["slot_id"]
        if not sid:
            err("heat_slots", line, "slot_id", "slot_id is blank.")
            continue
        if sid in seen:
            err("heat_slots", line, "slot_id", f"Duplicate slot_id '{sid}' (first on line {seen[sid]}).")
            continue
        seen[sid] = line
        st, en = parse_minutes(r["start_time"]), parse_minutes(r["end_time"])
        bad_time = False
        if st is None:
            err("heat_slots", line, "start_time", f"'{r['start_time']}' is not a valid HH:MM time.")
            bad_time = True
        if en is None:
            err("heat_slots", line, "end_time", f"'{r['end_time']}' is not a valid HH:MM time.")
            bad_time = True
        if not bad_time:
            if en <= st:
                err("heat_slots", line, "end_time", f"Slot {sid}: end_time must be after start_time.")
            elif prev_end is not None and st < prev_end:
                err("heat_slots", line, "start_time",
                    f"Slot {sid} starts before the previous slot ends (slots must be chronological, "
                    "non-overlapping).")
            elif en - st != 60:
                warn("heat_slots", line, "end_time",
                     f"Slot {sid} is {en - st} min long; the model treats each slot as one allocation unit.")
            prev_end = en if prev_end is None or en > prev_end else prev_end
        raw_w = r["wbgt_c"]
        w = None
        if raw_w == "":
            err("heat_slots", line, "wbgt_c", f"Slot {sid}: WBGT value is missing.")
        else:
            try:
                w = float(raw_w)
            except ValueError:
                err("heat_slots", line, "wbgt_c", f"'{raw_w}' is not a number.")
            else:
                if not math.isfinite(w):
                    err("heat_slots", line, "wbgt_c", f"'{raw_w}' is not a finite number.")
                    w = None
                elif not (0.0 <= w <= 50.0):
                    warn("heat_slots", line, "wbgt_c",
                         f"{w} °C is outside the 0-50 °C typo-guard range (a data-entry check, "
                         "not a safety threshold).")
        if not r["data_origin"]:
            err("heat_slots", line, "data_origin", "data_origin is blank (provenance label required).")
        if not bad_time and w is not None and r["data_origin"]:
            slots.append(Slot(len(slots), sid, r["start_time"], r["end_time"], w, r["data_origin"]))
    slot_idx = {s.slot_id: s.index for s in slots}
    n_slot_rows = len(df)
    if len(slots) == n_slot_rows and has_sub_tenth_precision(slots):
        warn("heat_slots", None, "wbgt_c",
             "Some WBGT values have more than one decimal place; scoring rounds to 0.1 °C.")
    if len(slots) == n_slot_rows:
        origins = {s.data_origin.lower() for s in slots}
        if origins - {"synthetic"}:
            warn("heat_slots", None, "data_origin",
                 "data_origin contains non-'synthetic' labels. The UI still labels data as hypothetical; "
                 "confirm provenance and consent yourself.")

    # ----------------------------------------------------------------- crews
    crews = []
    cseen = {}
    df = tables["crews"]
    if len(df) == 0:
        err("crews", None, None, "At least one crew is required.")
    for i, r in df.iterrows():
        line = i + 2
        cid = r["crew_id"]
        if not cid:
            err("crews", line, "crew_id", "crew_id is blank.")
            continue
        if cid in cseen:
            err("crews", line, "crew_id", f"Duplicate crew_id '{cid}' (first on line {cseen[cid]}).")
            continue
        cseen[cid] = line
        skills = frozenset(parse_list(r["skills"]))
        if not skills:
            warn("crews", line, "skills", f"Crew {cid} has no skills and cannot be assigned any task.")
        avail, bad = set(), False
        for token in parse_list(r["available_slots"]):
            if token in slot_idx:
                avail.add(slot_idx[token])
            else:
                err("crews", line, "available_slots", f"Crew {cid}: unknown slot id '{token}'.")
                bad = True
        if not avail and not bad:
            warn("crews", line, "available_slots", f"Crew {cid} has no available slots.")
        mt = _parse_int(r["max_tasks"])
        if mt is None:
            err("crews", line, "max_tasks", f"Crew {cid}: '{r['max_tasks']}' is not a whole number.")
        elif mt < 0:
            err("crews", line, "max_tasks", f"Crew {cid}: max_tasks must be non-negative.")
        if mt is not None and mt >= 0 and not bad:
            crews.append(Crew(cid, skills, frozenset(avail), mt))

    # ----------------------------------------------------------------- tasks
    tasks = []
    tseen = {}
    df = tables["tasks"]
    if len(df) == 0:
        err("tasks", None, None, "At least one task is required.")
    for i, r in df.iterrows():
        line = i + 2
        tid = r["task_id"]
        if not tid:
            err("tasks", line, "task_id", "task_id is blank.")
            continue
        if tid in tseen:
            err("tasks", line, "task_id", f"Duplicate task_id '{tid}' (first on line {tseen[tid]}).")
            continue
        tseen[tid] = line
        good = True
        if not r["task_name"]:
            err("tasks", line, "task_name", f"Task {tid}: task_name is blank.")
            good = False
        wl = r["workload"].capitalize() if r["workload"] else ""
        if wl not in WORKLOADS:
            err("tasks", line, "workload",
                f"Task {tid}: workload '{r['workload']}' must be one of {', '.join(WORKLOADS)}.")
            good = False
        if not r["required_skill"]:
            err("tasks", line, "required_skill", f"Task {tid}: required_skill is blank.")
            good = False
        dur = _parse_int(r["duration_slots"])
        if dur is None:
            err("tasks", line, "duration_slots", f"Task {tid}: '{r['duration_slots']}' is not a whole number.")
            good = False
        elif dur != 1:
            err("tasks", line, "duration_slots",
                f"Task {tid}: duration_slots={dur} is unsupported in this MVP (must be 1); "
                "it is rejected rather than silently mis-scheduled.")
            good = False
        idx = {}
        for col in ("earliest_slot", "deadline_slot", "baseline_slot"):
            v = r[col]
            if v in slot_idx:
                idx[col] = slot_idx[v]
            else:
                err("tasks", line, col, f"Task {tid}: unknown slot id '{v}'.")
                good = False
        mv = parse_bool(r["movable"])
        if mv is None:
            err("tasks", line, "movable", f"Task {tid}: '{r['movable']}' is not a boolean (true/false).")
            good = False
        if good and idx["earliest_slot"] > idx["deadline_slot"]:
            err("tasks", line, "deadline_slot",
                f"Task {tid}: deadline_slot is earlier than earliest_slot.")
            good = False
        if good:
            tasks.append(Task(tid, r["task_name"], wl, r["required_skill"], idx["earliest_slot"],
                              idx["deadline_slot"], idx["baseline_slot"], mv, dur))

    # ------------------------------------------------------ assignment_rules
    rules = {}
    rseen = {}
    task_ids = set(tseen)
    df = tables["assignment_rules"]
    for i, r in df.iterrows():
        line = i + 2
        tid, sid = r["task_id"], r["slot_id"]
        good = True
        if tid not in task_ids:
            err("assignment_rules", line, "task_id", f"Unknown task_id '{tid}'.")
            good = False
        if sid not in slot_idx:
            err("assignment_rules", line, "slot_id", f"Unknown slot_id '{sid}'.")
            good = False
        allowed = parse_bool(r["allowed"])
        if allowed is None:
            err("assignment_rules", line, "allowed", f"'{r['allowed']}' is not a boolean (true/false).")
            good = False
        if not good:
            continue
        key = (tid, slot_idx[sid])
        if key in rseen:
            err("assignment_rules", line, "task_id",
                f"Duplicate rule for {tid}/{sid} (first on line {rseen[key]}).")
            continue
        rseen[key] = line
        if not allowed and not r["reason"]:
            warn("assignment_rules", line, "reason", f"Rule {tid}/{sid} denies a slot without a reason.")
        rules[key] = (allowed, r["reason"])
    for t in tasks:
        n_missing = sum(1 for s in slots if (t.task_id, s.index) not in rules)
        if n_missing:
            warn("assignment_rules", None, None,
                 f"Task {t.task_id} has no rule row for {n_missing} slot(s); missing pairs are treated as "
                 "NOT allowed.")

    has_err = any(i.severity == "error" for i in issues)
    if has_err or not (slots and tasks and crews):
        return ValidationReport(None, issues)
    return ValidationReport(Problem(tuple(slots), tuple(tasks), tuple(crews), rules), issues)


# =====================================================================
# Independent schedule validator
# =====================================================================

@dataclass(frozen=True)
class Violation:
    code: str        # C1..C8
    message: str
    task_id: Optional[str] = None


@dataclass(frozen=True)
class ConstraintCheck:
    code: str
    name: str
    passed: bool
    detail: str


@dataclass
class ScheduleReport:
    checks: list
    violations: list

    @property
    def valid(self) -> bool:
        return not self.violations


CONSTRAINT_NAMES = {
    "C1": "Each task assigned exactly once",
    "C2": "At most one task per crew per slot",
    "C3": "Crew available and has the required skill",
    "C4": "Within earliest / deadline window",
    "C5": "Fixed tasks stay at baseline slot",
    "C6": "Only explicitly allowed task-slot pairs",
    "C7": "Crew daily max_tasks respected",
    "C8": "Single one-slot horizon; no phantom allocations",
}


def validate_schedule(problem: Problem, assignments: Iterable[Assignment],
                      locks: Optional[dict] = None) -> ScheduleReport:
    """Check every hard constraint directly from the extracted assignments."""
    assignments = list(assignments)
    v: list = []
    n_slots = len(problem.slots)
    task_ids = {t.task_id for t in problem.tasks}
    crew_ids = {c.crew_id for c in problem.crews}

    # C8 - phantom / out-of-horizon allocations
    for a in assignments:
        if a.task_id not in task_ids:
            v.append(Violation("C8", f"Assignment refers to unknown task '{a.task_id}'.", a.task_id))
        if a.crew_id not in crew_ids:
            v.append(Violation("C8", f"Assignment of {a.task_id} uses unknown crew '{a.crew_id}'.", a.task_id))
        if not (0 <= a.slot_index < n_slots):
            v.append(Violation("C8", f"Assignment of {a.task_id} uses slot index {a.slot_index} outside "
                                     "the horizon.", a.task_id))
    valid_a = [a for a in assignments if a.task_id in task_ids and a.crew_id in crew_ids
               and 0 <= a.slot_index < n_slots]

    # C1 - exactly once
    counts: dict = {}
    for a in valid_a:
        counts[a.task_id] = counts.get(a.task_id, 0) + 1
    for t in problem.tasks:
        n = counts.get(t.task_id, 0)
        if n != 1:
            v.append(Violation("C1", f"Task {t.task_id} is assigned {n} times (must be exactly 1).", t.task_id))

    # C2 - crew/slot conflicts
    occupancy: dict = {}
    for a in valid_a:
        occupancy.setdefault((a.crew_id, a.slot_index), []).append(a.task_id)
    for (c, s), tl in occupancy.items():
        if len(tl) > 1:
            v.append(Violation("C2", f"Crew {c} has {len(tl)} tasks in {problem.slots[s].slot_id}: "
                                     f"{', '.join(tl)}."))

    for a in valid_a:
        t, c, slot = problem.task(a.task_id), problem.crew(a.crew_id), problem.slots[a.slot_index]
        # C3
        if t.required_skill not in c.skills:
            v.append(Violation("C3", f"Crew {c.crew_id} lacks skill '{t.required_skill}' for {t.task_id}.",
                               t.task_id))
        if a.slot_index not in c.available:
            v.append(Violation("C3", f"Crew {c.crew_id} is not available in {slot.slot_id} for {t.task_id}.",
                               t.task_id))
        # C4
        if not (t.earliest <= a.slot_index <= t.deadline):
            v.append(Violation("C4", f"{t.task_id} in {slot.slot_id} is outside its window "
                                     f"{problem.slots[t.earliest].slot_id}-{problem.slots[t.deadline].slot_id}.",
                               t.task_id))
        # C5
        if not t.movable and a.slot_index != t.baseline:
            v.append(Violation("C5", f"Fixed task {t.task_id} moved from {problem.slots[t.baseline].slot_id} "
                                     f"to {slot.slot_id}.", t.task_id))
        # C6
        rule = problem.rules.get((t.task_id, a.slot_index))
        if rule is None:
            v.append(Violation("C6", f"No allow-rule exists for {t.task_id}/{slot.slot_id} "
                                     "(missing = not allowed).", t.task_id))
        elif not rule[0]:
            v.append(Violation("C6", f"{t.task_id}/{slot.slot_id} is denied by rule: {rule[1] or 'no reason'}.",
                               t.task_id))

    # C7 - max_tasks
    per_crew: dict = {}
    for a in valid_a:
        per_crew[a.crew_id] = per_crew.get(a.crew_id, 0) + 1
    for c in problem.crews:
        if per_crew.get(c.crew_id, 0) > c.max_tasks:
            v.append(Violation("C7", f"Crew {c.crew_id} has {per_crew[c.crew_id]} tasks; max_tasks is "
                                     f"{c.max_tasks}."))

    # C9 - judge-challenge locks (only checked when locks are supplied)
    if locks:
        placed = {a.task_id: a.slot_index for a in valid_a}
        for tid, s in locks.items():
            if placed.get(tid) != s:
                v.append(Violation("C9", f"Locked task {tid} is not in its locked slot "
                                         f"{problem.slots[s].slot_id if 0 <= s < n_slots else s}.", tid))

    names = dict(CONSTRAINT_NAMES)
    if locks:
        names["C9"] = "Judge-challenge locks honoured"
    checks = []
    for code, name in names.items():
        mine = [x for x in v if x.code == code]
        detail = "OK" if not mine else "; ".join(x.message for x in mine[:3]) + (
            f" (+{len(mine) - 3} more)" if len(mine) > 3 else "")
        checks.append(ConstraintCheck(code, name, not mine, detail))
    return ScheduleReport(checks, v)
