"""Constraint-based planning with Google OR-Tools CP-SAT.

Decision variable x[j,s,c] = 1 if task j is assigned to slot s and crew c.
Only combinations that satisfy the per-triple hard constraints (availability,
skill, window, fixed baseline, explicit allow-rule) get a variable at all;
the remaining hard constraints (exactly-once, one task per crew-slot,
max_tasks) are explicit model constraints.

Lexicographic objective (two passes, no weighted-sum shortcut):
  pass 1: minimise PrimaryCost (integer tenths) and try to prove optimality;
  pass 2: if pass 1 is OPTIMAL, fix PrimaryCost == optimum and minimise the
          number of tasks moved from their baseline slot. Crew changes for
          unmoved tasks are a further tie-break encoded exactly as
          (n_tasks+1)*moves + crew_changes (crew_changes <= n_tasks, so moves
          strictly dominate).
If pass 1 is only FEASIBLE at the time limit, the validated candidate is kept
and labelled "best found; optimality not proven"; pass 2 is NOT run.

Every returned schedule is re-checked by the independent pure-Python validator
and its cost is recomputed independently. Hard constraints are never relaxed
when producing a schedule.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Optional

from ortools.sat.python import cp_model

from .planning_score import relative_tenths, schedule_cost_tenths, workload_weight
from .schemas import Assignment, Problem, Task
from .validator import ScheduleReport, validate_schedule

RELAXABLE = ("rules", "windows", "fixed", "availability", "skills", "max_tasks")


@dataclass(frozen=True)
class SolverSettings:
    time_limit_s: float = 10.0   # per CP-SAT pass
    num_workers: int = 1         # 1 => reproducible
    seed: int = 0


# --------------------------------------------------------------------------
# Option enumeration (shared by the model, diagnostics and explanations)
# --------------------------------------------------------------------------

def slot_reasons(problem: Problem, task: Task, s: int, relax=frozenset()) -> list:
    """Slot-level hard-constraint reasons excluding task from slot index s."""
    out = []
    sid = problem.slots[s].slot_id
    if "windows" not in relax and not (task.earliest <= s <= task.deadline):
        out.append(f"outside the task window {problem.slots[task.earliest].slot_id}"
                   f"–{problem.slots[task.deadline].slot_id}")
    if "fixed" not in relax and not task.movable and s != task.baseline:
        out.append(f"task is fixed at {problem.slots[task.baseline].slot_id}")
    if "rules" not in relax:
        rule = problem.rules.get((task.task_id, s))
        if rule is None:
            out.append(f"no allow-rule row for {task.task_id}/{sid} (missing = not allowed)")
        elif not rule[0]:
            out.append(f"rule denies this pair: {rule[1] or 'no reason given'}")
    return out


def crew_reason(problem: Problem, task: Task, crew, s: int, relax=frozenset()) -> Optional[str]:
    if "skills" not in relax and task.required_skill not in crew.skills:
        return f"{crew.crew_id} lacks skill '{task.required_skill}'"
    if "availability" not in relax and s not in crew.available:
        return f"{crew.crew_id} unavailable in {problem.slots[s].slot_id}"
    return None


def task_options(problem: Problem, task: Task, relax=frozenset()) -> list:
    """All (slot_index, crew_id) pairs that satisfy the per-triple hard constraints."""
    opts = []
    for s in range(len(problem.slots)):
        if slot_reasons(problem, task, s, relax):
            continue
        for c in problem.crews:
            if crew_reason(problem, task, c, s, relax) is None:
                opts.append((s, c.crew_id))
    return opts


def why_no_options(problem: Problem, task: Task) -> list:
    """Human-readable reasons that explain a task having zero eligible (slot, crew) pairs."""
    reasons = []
    slot_ok = [s for s in range(len(problem.slots)) if not slot_reasons(problem, task, s)]
    if not slot_ok:
        counts: dict = {}
        for s in range(len(problem.slots)):
            for r in slot_reasons(problem, task, s):
                key = r.split(":")[0].split(" for ")[0]
                counts[key] = counts.get(key, 0) + 1
        reasons.append("no slot passes the window / fixed-task / allow-rule restrictions ("
                       + "; ".join(f"{k} blocks {n} slot(s)" for k, n in counts.items()) + ")")
        return reasons
    skilled = [c for c in problem.crews if task.required_skill in c.skills]
    if not skilled:
        reasons.append(f"no crew has the required skill '{task.required_skill}'")
        return reasons
    slots_txt = ", ".join(problem.slots[s].slot_id for s in slot_ok)
    reasons.append(f"skilled crew ({', '.join(c.crew_id for c in skilled)}) are unavailable in every "
                   f"permitted slot ({slots_txt})")
    return reasons


# --------------------------------------------------------------------------
# Model construction
# --------------------------------------------------------------------------

def _add_infeasible(model: cp_model.CpModel) -> None:
    z = model.NewBoolVar("infeasible_marker")
    model.Add(z == 0)
    model.Add(z == 1)


class _Built:
    def __init__(self):
        self.model = cp_model.CpModel()
        self.x: dict = {}
        self.cost = None
        self.moves = None
        self.crew_changes = None


def build_model(problem: Problem, relax=frozenset(), forced: Optional[dict] = None,
                baseline_crews: Optional[dict] = None, max_moves: Optional[int] = None) -> _Built:
    b = _Built()
    m = b.model
    rel = relative_tenths(problem.slots)
    by_crew_slot: dict = {}
    by_crew: dict = {}
    cost_terms, move_terms, crew_terms = [], [], []
    for t in problem.tasks:
        lits = []
        for (s, c) in task_options(problem, t, relax):
            if forced and t.task_id in forced and forced[t.task_id] != s:
                continue
            v = m.NewBoolVar(f"x_{t.task_id}_{problem.slots[s].slot_id}_{c}")
            b.x[(t.task_id, s, c)] = v
            lits.append(v)
            by_crew_slot.setdefault((c, s), []).append(v)
            by_crew.setdefault(c, []).append(v)
            cost_terms.append(workload_weight(t.workload) * rel[s] * v)
        if lits:
            m.AddExactlyOne(lits)                                  # C1
        else:
            _add_infeasible(m)
        stay = [b.x[(t.task_id, t.baseline, c.crew_id)] for c in problem.crews
                if (t.task_id, t.baseline, c.crew_id) in b.x]
        move_terms.append(1 - sum(stay) if stay else 1)
        if baseline_crews and t.task_id in baseline_crews:
            other = [b.x[(t.task_id, t.baseline, c.crew_id)] for c in problem.crews
                     if c.crew_id != baseline_crews[t.task_id]
                     and (t.task_id, t.baseline, c.crew_id) in b.x]
            crew_terms.extend(other)
    for lits in by_crew_slot.values():                             # C2
        if len(lits) > 1:
            m.AddAtMostOne(lits)
    if "max_tasks" not in relax:                                   # C7
        for c in problem.crews:
            lits = by_crew.get(c.crew_id, [])
            if lits:
                m.Add(sum(lits) <= c.max_tasks)
    b.cost = sum(cost_terms) if cost_terms else 0
    b.moves = sum(move_terms)
    b.crew_changes = sum(crew_terms) if crew_terms else 0
    if max_moves is not None:                                      # trade-off analysis only
        m.Add(b.moves <= max_moves)
    return b


def _new_solver(settings: SolverSettings, limit: Optional[float] = None) -> cp_model.CpSolver:
    s = cp_model.CpSolver()
    s.parameters.max_time_in_seconds = float(limit if limit is not None else settings.time_limit_s)
    s.parameters.num_workers = int(settings.num_workers)
    s.parameters.random_seed = int(settings.seed)
    return s


def _extract(problem: Problem, built: _Built, solver: cp_model.CpSolver) -> list:
    out = []
    for (tid, s, c), v in built.x.items():
        if solver.BooleanValue(v):
            out.append(Assignment(tid, s, c))
    order = {t.task_id: i for i, t in enumerate(problem.tasks)}
    return sorted(out, key=lambda a: (order[a.task_id], a.slot_index))


def count_moves(problem: Problem, assignments) -> int:
    base = {t.task_id: t.baseline for t in problem.tasks}
    return sum(1 for a in assignments if a.slot_index != base[a.task_id])


# --------------------------------------------------------------------------
# Result object
# --------------------------------------------------------------------------

@dataclass
class OptimizationResult:
    status: str                       # OPTIMAL FEASIBLE INFEASIBLE MODEL_INVALID UNKNOWN SOLUTION_REJECTED
    headline: str
    assignments: Optional[list] = None
    cost_tenths: Optional[int] = None
    moves: Optional[int] = None
    crew_changes: Optional[int] = None
    primary_proven: bool = False
    secondary_proven: Optional[bool] = None
    pass1_status: Optional[str] = None
    pass2_status: Optional[str] = None
    solve_seconds: float = 0.0
    n_variables: int = 0
    n_constraints: int = 0
    report: Optional[ScheduleReport] = None
    messages: list = field(default_factory=list)       # reasons / diagnostics for failures
    settings: Optional[SolverSettings] = None
    locks: Optional[dict] = None                       # judge-challenge locks (task_id -> slot index)

    @property
    def has_schedule(self) -> bool:
        return self.assignments is not None


def _fail(status: str, headline: str, messages, settings, t0, pass1=None, nv=0, nc=0) -> OptimizationResult:
    return OptimizationResult(status=status, headline=headline, messages=list(messages), settings=settings,
                              pass1_status=pass1, solve_seconds=time.perf_counter() - t0,
                              n_variables=nv, n_constraints=nc)


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------

def _lock_messages(problem: Problem, locks: Optional[dict]) -> list:
    """Explain judge-challenge locks that cannot be honoured (no eligible crew in that slot)."""
    msgs = []
    for tid, s in (locks or {}).items():
        t = problem.task(tid)
        if t is None:
            msgs.append(f"Lock on unknown task '{tid}'.")
            continue
        if any(sl == s for sl, _ in task_options(problem, t)):
            continue
        sid = problem.slots[s].slot_id
        why = slot_reasons(problem, t, s)
        if not why:
            why = [crew_reason(problem, t, c, s) for c in problem.crews]
            why = [w for w in why if w] or ["no crew is eligible"]
        msgs.append(f"Judge-challenge lock {tid} -> {sid} is impossible: " + "; ".join(why) + ".")
    return msgs


def optimise(problem: Problem, settings: Optional[SolverSettings] = None,
             baseline_crews: Optional[dict] = None, locks: Optional[dict] = None) -> OptimizationResult:
    """Run the two-pass lexicographic optimisation on a validated Problem.

    ``locks`` (task_id -> slot index) are optional extra HARD constraints used by the judge-challenge
    workflow; they are enforced in both passes and re-checked by the independent validator (C9).
    """
    settings = settings or SolverSettings()
    t0 = time.perf_counter()
    locks = dict(locks) if locks else None
    lock_msgs = _lock_messages(problem, locks)
    if lock_msgs:
        return _fail("INFEASIBLE", "INFEASIBLE - a judge-challenge lock cannot be honoured. "
                     "No schedule produced; no constraint was relaxed.", lock_msgs, settings, t0)

    # Pre-check: a task with no eligible (slot, crew) can never be assigned.
    dead = [t for t in problem.tasks if not task_options(problem, t)]
    if dead:
        msgs = [f"Task {t.task_id} ({t.task_name}) cannot be assigned anywhere: "
                + "; ".join(why_no_options(problem, t)) + "." for t in dead]
        return _fail("INFEASIBLE", "INFEASIBLE — at least one task has no eligible slot/crew. "
                     "No schedule produced; no constraint was relaxed.", msgs, settings, t0)

    built = build_model(problem, forced=locks, baseline_crews=baseline_crews)
    nv, nc = len(built.x), len(built.model.Proto().constraints)
    built.model.Minimize(built.cost)
    solver = _new_solver(settings)
    st1 = solver.Solve(built.model)
    name1 = solver.StatusName(st1)

    if st1 == cp_model.INFEASIBLE:
        return _fail("INFEASIBLE", "INFEASIBLE — no schedule satisfies all hard constraints together. "
                     "No schedule produced; no constraint was relaxed.",
                     diagnose_infeasibility(problem, settings, locks), settings, t0, name1, nv, nc)
    if st1 == cp_model.MODEL_INVALID:
        return _fail("MODEL_INVALID", "MODEL_INVALID — the solver rejected the model. No schedule produced.",
                     [solver.ResponseStats()[:300] if hasattr(solver, "ResponseStats") else ""],
                     settings, t0, name1, nv, nc)
    if st1 not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return _fail("UNKNOWN", f"UNKNOWN — no feasible schedule was found within the "
                     f"{settings.time_limit_s:g}s per-pass limit; this does not prove infeasibility.",
                     [], settings, t0, name1, nv, nc)

    cand = _extract(problem, built, solver)
    final, name2, secondary = cand, None, None
    primary_proven = st1 == cp_model.OPTIMAL

    if primary_proven:
        opt_cost = int(round(solver.ObjectiveValue()))
        b2 = build_model(problem, forced=locks, baseline_crews=baseline_crews)
        b2.model.Add(b2.cost == opt_cost)
        chosen = {(a.task_id, a.slot_index, a.crew_id) for a in cand}
        for k, v in b2.x.items():                        # warm start: one hint per variable
            b2.model.AddHint(v, 1 if k in chosen else 0)
        n = len(problem.tasks)
        b2.model.Minimize((n + 1) * b2.moves + b2.crew_changes)
        s2 = _new_solver(settings)
        st2 = s2.Solve(b2.model)
        name2 = s2.StatusName(st2)
        if st2 in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            final = _extract(problem, b2, s2)
            secondary = st2 == cp_model.OPTIMAL
        else:                                            # keep pass-1 optimum, say so
            secondary = False

    report = validate_schedule(problem, final, locks=locks)
    cost = schedule_cost_tenths(problem, final)
    elapsed = time.perf_counter() - t0
    if not report.valid or (primary_proven and cost != int(round(solver.ObjectiveValue()))):
        why = [v.message for v in report.violations] or [
            f"independent cost {cost} != solver objective {solver.ObjectiveValue():g}"]
        res = _fail("SOLUTION_REJECTED", "SOLUTION_REJECTED — the independent validator disagreed with the "
                    "solver; the schedule is withheld.", why, settings, t0, name1, nv, nc)
        res.pass2_status = name2
        return res

    if primary_proven:
        if secondary:
            headline = ("OPTIMAL — minimum experimental score proven; fewest moves among "
                        "minimum-score schedules proven.")
        else:
            headline = ("OPTIMAL score proven; fewest-moves tie-break NOT proven within the time limit "
                        "(valid minimum-score schedule returned).")
    else:
        headline = "FEASIBLE — best found; optimality not proven (time limit reached)."
    return OptimizationResult(
        status="OPTIMAL" if primary_proven else "FEASIBLE", headline=headline, assignments=final,
        cost_tenths=cost, moves=count_moves(problem, final),
        crew_changes=_crew_changes(problem, final, baseline_crews), primary_proven=primary_proven,
        secondary_proven=secondary, pass1_status=name1, pass2_status=name2, solve_seconds=elapsed,
        n_variables=nv, n_constraints=nc, report=report, settings=settings, locks=locks)


def _crew_changes(problem: Problem, assignments, baseline_crews) -> Optional[int]:
    if not baseline_crews:
        return None
    return sum(1 for a in assignments
               if a.slot_index == problem.task(a.task_id).baseline
               and baseline_crews.get(a.task_id) not in (None, a.crew_id))


def evaluate_forced(problem: Problem, task_id: str, slot_index: int,
                    settings: Optional[SolverSettings] = None, time_limit_s: float = 2.0,
                    locks: Optional[dict] = None):
    """Counterfactual: best total cost (tenths) if one task is forced into a slot.

    Returns (status_name, cost_tenths or None). Used only for explanations;
    it never produces the displayed schedule.
    """
    settings = settings or SolverSettings()
    forced = dict(locks or {})
    forced[task_id] = slot_index
    built = build_model(problem, forced=forced)
    built.model.Minimize(built.cost)
    solver = _new_solver(settings, time_limit_s)
    st = solver.Solve(built.model)
    if st == cp_model.OPTIMAL:
        return "OPTIMAL", int(round(solver.ObjectiveValue()))
    if st == cp_model.FEASIBLE:
        return "FEASIBLE", int(round(solver.ObjectiveValue()))
    return solver.StatusName(st), None


_RELAX_TEXT = {
    "rules": "the explicit allow-rules (assignment_rules.csv)",
    "windows": "the earliest/deadline windows",
    "fixed": "the 'fixed task' (movable=false) restriction",
    "availability": "crew availability",
    "skills": "crew skill requirements",
    "max_tasks": "the crew max_tasks limits",
}


def diagnose_infeasibility(problem: Problem, settings: Optional[SolverSettings] = None,
                           locks: Optional[dict] = None) -> list:
    """Explain an INFEASIBLE model. Diagnostic only: no relaxed schedule is ever returned."""
    settings = settings or SolverSettings()
    out = []
    for t in problem.tasks:
        if not task_options(problem, t):
            out.append(f"Task {t.task_id} has no eligible slot/crew: " + "; ".join(why_no_options(problem, t)) + ".")
    if out:
        return out
    cap = sum(c.max_tasks for c in problem.crews)
    if cap < len(problem.tasks):
        out.append(f"Total crew max_tasks capacity ({cap}) is below the number of tasks ({len(problem.tasks)}).")
    single = []
    if locks:
        b = build_model(problem)
        sv = _new_solver(settings, min(settings.time_limit_s, 3.0))
        if sv.Solve(b.model) in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            out.append("Diagnostic only: the problem is feasible WITHOUT the judge-challenge lock(s) "
                       + ", ".join(f"{k}→{problem.slots[v].slot_id}" for k, v in locks.items())
                       + ", so the lock(s) cause the conflict. Remove or change them to re-plan.")
            return out
    for g in RELAXABLE:
        b = build_model(problem, relax=frozenset({g}), forced=locks)
        s = _new_solver(settings, min(settings.time_limit_s, 3.0))
        if s.Solve(b.model) in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            single.append(g)
    if single:
        out.append("Diagnostic only (no schedule produced): the problem would become feasible if "
                   + " or ".join(_RELAX_TEXT[g] for g in single) + " were relaxed. Edit the inputs "
                   "yourself and re-run; HeatWise never relaxes them silently.")
    else:
        out.append("The conflict involves several constraint groups at once (crew capacity, slot "
                   "conflicts and windows interact). Check crew availability, max_tasks and windows together.")
    return out


def tradeoff_curve(problem: Problem, settings: Optional[SolverSettings] = None,
                   locks: Optional[dict] = None, baseline_crews: Optional[dict] = None) -> list:
    """Lowest achievable experimental score when at most k tasks may move, for k = 0, 1, 2, ...

    Each point is a real CP-SAT solve (minimise PrimaryCost subject to moves <= k). It is a
    what-if for the human reader: it shows what a lower-disruption plan would cost in proxy score.
    It does NOT change the objective used by ``optimise`` (score first, then moves). Moves count
    slot changes relative to the submitted baseline slots. Iteration stops at the first k that
    reaches the unrestricted minimum score.
    """
    settings = settings or SolverSettings()
    free = build_model(problem, forced=locks, baseline_crews=baseline_crews)
    free.model.Minimize(free.cost)
    sv = _new_solver(settings)
    st = sv.Solve(free.model)
    if st != cp_model.OPTIMAL:
        return []
    best = int(round(sv.ObjectiveValue()))
    points = []
    for k in range(0, len(problem.tasks) + 1):
        b = build_model(problem, forced=locks, baseline_crews=baseline_crews, max_moves=k)
        b.model.Minimize(b.cost)
        s2 = _new_solver(settings)
        st2 = s2.Solve(b.model)
        if st2 == cp_model.OPTIMAL:
            cost = int(round(s2.ObjectiveValue()))
            points.append({"max_moves": k, "cost_tenths": cost, "status": "OPTIMAL"})
            if cost == best:
                break
        elif st2 == cp_model.INFEASIBLE:
            points.append({"max_moves": k, "cost_tenths": None, "status": "INFEASIBLE"})
        else:
            points.append({"max_moves": k, "cost_tenths": None, "status": s2.StatusName(st2)})
    return points
