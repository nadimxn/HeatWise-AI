"""Typed data structures and shared constants for HeatWise AI.

Everything here is a SIMULATION / PLANNING-RESEARCH construct. Nothing in this
module is a medical, regulatory or exposure-limit definition.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

DISCLAIMER = (
    "Simulation only; site-specific WBGT measurements and qualified EHS review "
    "required before operational use."
)
SYNTHETIC_LABEL = "SYNTHETIC DATA — NOT MMC DATA"
HUMAN_REVIEW_STATE = "HUMAN REVIEW REQUIRED — NOT REVIEWED"

WORKLOADS = ("Light", "Moderate", "Heavy")
# Team-selected planning weights. NOT official exposure or physiology factors.
WORKLOAD_WEIGHT = {"Light": 1, "Moderate": 2, "Heavy": 4}

TABLE_NAMES = ("heat_slots", "tasks", "crews", "assignment_rules")
TABLE_COLUMNS = {
    "heat_slots": ["slot_id", "start_time", "end_time", "wbgt_c", "data_origin"],
    "tasks": [
        "task_id", "task_name", "workload", "required_skill", "duration_slots",
        "earliest_slot", "deadline_slot", "baseline_slot", "movable",
    ],
    "crews": ["crew_id", "skills", "available_slots", "max_tasks"],
    "assignment_rules": ["task_id", "slot_id", "allowed", "reason"],
}


@dataclass(frozen=True)
class Slot:
    index: int
    slot_id: str
    start: str
    end: str
    wbgt_c: float
    data_origin: str


@dataclass(frozen=True)
class Task:
    task_id: str
    task_name: str
    workload: str
    required_skill: str
    earliest: int      # slot index (inclusive)
    deadline: int      # slot index (inclusive): latest allowable slot
    baseline: int      # slot index of the original plan
    movable: bool
    duration_slots: int = 1


@dataclass(frozen=True)
class Crew:
    crew_id: str
    skills: frozenset
    available: frozenset   # slot indices
    max_tasks: int


@dataclass(frozen=True)
class Problem:
    slots: tuple
    tasks: tuple
    crews: tuple
    # (task_id, slot_index) -> (allowed, reason). A missing pair means NOT allowed.
    rules: dict = field(default_factory=dict)

    def slot_index(self, slot_id: str) -> Optional[int]:
        for s in self.slots:
            if s.slot_id == slot_id:
                return s.index
        return None

    def task(self, task_id: str) -> Optional[Task]:
        for t in self.tasks:
            if t.task_id == task_id:
                return t
        return None

    def crew(self, crew_id: str) -> Optional[Crew]:
        for c in self.crews:
            if c.crew_id == crew_id:
                return c
        return None


@dataclass(frozen=True)
class Assignment:
    task_id: str
    slot_index: int
    crew_id: str


@dataclass(frozen=True)
class Issue:
    severity: str          # "error" | "warning"
    table: str
    row: Optional[int]     # 1-based CSV line number (header = line 1), if known
    column: Optional[str]
    message: str

    def __str__(self) -> str:
        where = self.table
        if self.row is not None:
            where += f" line {self.row}"
        if self.column:
            where += f" [{self.column}]"
        return f"{self.severity.upper()}: {where}: {self.message}"
