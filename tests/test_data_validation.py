import re
from pathlib import Path

import pandas as pd
import pytest

from src.data_loader import load_tables, read_table
from src.schemas import TABLE_COLUMNS
from src.validator import validate_tables
from tests.helpers import make_tables

ROOT = Path(__file__).resolve().parents[1]


def _good():
    return make_tables(
        [26.0, 28.0], [("T1", "Light", "a", 1, 2, 1, True), ("T2", "Heavy", "a", 1, 2, 2, True)],
        [{"id": "CREW-A", "skills": ["a"], "slots": [1, 2], "max": 2}])


def _errors(tables):
    rep = validate_tables(tables)
    return rep, [str(i) for i in rep.errors]


def test_bundled_datasets_are_valid():
    for d in (ROOT / "data", ROOT / "data" / "fixture_four_slot"):
        tables, load_issues = load_tables(d)
        assert not load_issues
        rep = validate_tables(tables)
        assert rep.ok, [str(i) for i in rep.errors]


def test_showcase_shape_matches_spec():
    rep = validate_tables(load_tables(ROOT / "data")[0])
    p = rep.problem
    assert len(p.slots) == 8 and 8 <= len(p.tasks) <= 12 and 2 <= len(p.crews) <= 3
    assert any(not t.movable for t in p.tasks)


def test_valid_minimal_tables():
    assert validate_tables(_good()).ok


@pytest.mark.parametrize("table,col", [("heat_slots", "wbgt_c"), ("tasks", "workload"), ("crews", "max_tasks"),
                                       ("assignment_rules", "allowed")])
def test_missing_column_reported(table, col):
    t = _good()
    t[table] = t[table].drop(columns=[col])
    rep, errs = _errors(t)
    assert rep.problem is None
    assert any(col in e and "Missing required column" in e for e in errs)


def test_missing_table_reported():
    t = _good()
    del t["crews"]
    rep, errs = _errors(t)
    assert rep.problem is None and any("crews" in e for e in errs)


@pytest.mark.parametrize("table,col,msg", [("heat_slots", "slot_id", "Duplicate slot_id"),
                                           ("tasks", "task_id", "Duplicate task_id"),
                                           ("crews", "crew_id", "Duplicate crew_id")])
def test_duplicate_ids(table, col, msg):
    t = _good()
    if table == "crews":
        t["crews"] = pd.concat([t["crews"], t["crews"].iloc[[0]]], ignore_index=True)
    else:
        df = t[table]
        df.loc[1, col] = df.loc[0, col]
    _, errs = _errors(t)
    assert any(msg in e for e in errs)


def test_duplicate_rule_pair():
    t = _good()
    t["assignment_rules"] = pd.concat([t["assignment_rules"], t["assignment_rules"].iloc[[0]]], ignore_index=True)
    _, errs = _errors(t)
    assert any("Duplicate rule" in e for e in errs)


@pytest.mark.parametrize("start,end", [("25:00", "10:00"), ("9am", "10:00"), ("09:00", "9:75"), ("10:00", "09:00")])
def test_bad_times(start, end):
    t = _good()
    t["heat_slots"].loc[0, "start_time"] = start
    t["heat_slots"].loc[0, "end_time"] = end
    rep, errs = _errors(t)
    assert rep.problem is None and errs


def test_overlapping_or_unordered_slots():
    t = _good()
    t["heat_slots"].loc[1, "start_time"] = "09:30"
    _, errs = _errors(t)
    assert any("chronological" in e for e in errs)


@pytest.mark.parametrize("bad", ["abc", "", "nan", "inf", "-inf", "27,5"])
def test_malformed_or_missing_wbgt(bad):
    t = _good()
    t["heat_slots"].loc[0, "wbgt_c"] = bad
    rep, errs = _errors(t)
    assert rep.problem is None and any("wbgt_c" in e for e in errs)


@pytest.mark.parametrize("bad", ["2", "0", "1.5", "x", ""])
def test_unsupported_or_malformed_duration_rejected(bad):
    t = _good()
    t["tasks"].loc[0, "duration_slots"] = bad
    rep, errs = _errors(t)
    assert rep.problem is None and any("duration_slots" in e for e in errs)


def test_duration_one_point_zero_accepted():
    t = _good()
    t["tasks"].loc[0, "duration_slots"] = "1.0"
    assert validate_tables(t).ok


def test_unknown_references():
    t = _good()
    t["tasks"].loc[0, "baseline_slot"] = "S99"
    t["crews"].loc[0, "available_slots"] = "S1;S77"
    t["assignment_rules"].loc[0, "task_id"] = "T404"
    _, errs = _errors(t)
    joined = " ".join(errs)
    assert "S99" in joined and "S77" in joined and "T404" in joined


def test_bad_workload_boolean_and_max_tasks():
    t = _good()
    t["tasks"].loc[0, "workload"] = "Extreme"
    t["tasks"].loc[1, "movable"] = "maybe"
    t["crews"].loc[0, "max_tasks"] = "-1"
    _, errs = _errors(t)
    joined = " ".join(errs)
    assert "workload" in joined and "movable" in joined and "max_tasks" in joined


def test_deadline_before_earliest():
    t = _good()
    t["tasks"].loc[0, "earliest_slot"] = "S2"
    t["tasks"].loc[0, "deadline_slot"] = "S1"
    _, errs = _errors(t)
    assert any("deadline_slot" in e for e in errs)


def test_all_errors_collected_not_just_first():
    t = _good()
    t["heat_slots"].loc[0, "wbgt_c"] = "oops"
    t["tasks"].loc[0, "workload"] = "???"
    t["crews"].loc[0, "max_tasks"] = "many"
    _, errs = _errors(t)
    assert len(errs) >= 3


def test_semicolon_and_comma_lists_both_parse():
    for sep in (";", ","):
        t = _good()
        t["crews"].loc[0, "skills"] = f"a{sep}b"
        t["crews"].loc[0, "available_slots"] = f"S1{sep}S2"
        p = validate_tables(t).problem
        assert p.crews[0].skills == frozenset({"a", "b"}) and p.crews[0].available == frozenset({0, 1})


def test_missing_rule_rows_warn_and_mean_not_allowed():
    t = _good()
    t["assignment_rules"] = t["assignment_rules"].iloc[:-1]
    rep = validate_tables(t)
    assert rep.ok and any("NOT allowed" in str(w) for w in rep.warnings)
    assert ("T2", 1) not in rep.problem.rules


# ----------------------------------------------------------------- loader
def test_loader_never_raises(tmp_path):
    assert read_table(tmp_path / "nope.csv", "tasks")[0] is None
    empty = tmp_path / "e.csv"
    empty.write_text("")
    df, iss = read_table(empty, "tasks")
    assert df is None and iss
    bad = tmp_path / "b.csv"
    bad.write_bytes(b"\x00\x01\x02")
    df, iss = read_table(bad, "tasks")
    assert df is not None or iss  # either parsed as junk (validator will reject) or reported
    ragged = tmp_path / "r.csv"
    ragged.write_text('a,b\n1,2,3,4\n"unterminated,5\n')
    df, iss = read_table(ragged, "tasks")
    assert df is not None or iss


def test_loader_ignores_metadata_comment_lines(tmp_path):
    f = tmp_path / "x.csv"
    f.write_text("# SYNTHETIC DATA\n# note\nslot_id,start_time\nS1,09:00\n")
    df, iss = read_table(f, "heat_slots")
    assert not iss and list(df.columns) == ["slot_id", "start_time"] and len(df) == 1


# ------------------------------------------------- no personal data in fixtures
PERSONAL_COLUMNS = {"name", "employee", "employee_id", "email", "phone", "ic", "nric", "age", "gender", "address",
                    "heart_rate", "temperature", "medical", "diagnosis", "worker_id", "staff_id"}


def test_no_personal_or_biometric_data_in_bundled_csvs():
    csvs = list((ROOT / "data").rglob("*.csv"))
    assert len(csvs) == 8
    for f in csvs:
        text = f.read_text(encoding="utf-8")
        header = {c.strip().lower() for c in text.splitlines()[0].split(",")}
        assert not (header & PERSONAL_COLUMNS), f
        assert "@" not in text
        assert not re.search(r"\b\d{6}-\d{2}-\d{4}\b", text), f   # Malaysian IC pattern
    for f in (ROOT / "data").glob("crews.csv"):
        for line in f.read_text(encoding="utf-8").splitlines()[1:]:
            assert re.match(r"^CREW-[A-Z],", line)


def test_bundled_columns_match_schema():
    for name, cols in TABLE_COLUMNS.items():
        header = (ROOT / "data" / f"{name}.csv").read_text(encoding="utf-8").splitlines()[0]
        assert header.split(",") == cols
