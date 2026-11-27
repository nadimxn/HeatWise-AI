"""CSV loading. Never raises to the UI: problems come back as Issue objects.

All cells are read as stripped strings so that the validator, not pandas type
inference, decides what is a number / boolean / time.

Array fields (crews.skills, crews.available_slots) are delimited by semicolons
or commas; the bundled data uses semicolons so the CSV needs no quoting.
"""
from __future__ import annotations

import io
from pathlib import Path
from typing import Optional, Union

import pandas as pd

from .schemas import TABLE_COLUMNS, TABLE_NAMES, Issue

Source = Union[str, Path, bytes, io.IOBase]


def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def read_table(source: Source, table: str):
    """Return (DataFrame | None, [Issue]) for one CSV source."""
    issues = []
    try:
        if isinstance(source, (str, Path)):
            path = Path(source)
            if not path.exists():
                return None, [Issue("error", table, None, None, f"File not found: {path.name}. "
                                    "Provide the CSV or reset to the sample dataset.")]
            raw = path.read_bytes()
        elif isinstance(source, bytes):
            raw = source
        else:
            raw = source.read()
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
        text = _decode(raw)
    except Exception as exc:  # noqa: BLE001 - user-facing conversion
        return None, [Issue("error", table, None, None, f"Could not read the file ({type(exc).__name__}).")]

    # Metadata header lines written by HeatWise exports start with '#'.
    lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
    body = "\n".join(lines).strip()
    if not body:
        return None, [Issue("error", table, None, None, "The file is empty.")]
    try:
        df = pd.read_csv(io.StringIO(body), dtype=str, keep_default_na=False, skipinitialspace=True)
    except Exception as exc:  # noqa: BLE001
        return None, [Issue("error", table, None, None,
                            f"The file is not valid CSV ({type(exc).__name__}: {str(exc)[:120]}).")]
    df.columns = [str(c).strip() for c in df.columns]
    df = df.apply(lambda col: col.astype(str).str.strip())
    return df, issues


def load_tables(directory: Union[str, Path]):
    """Load the four CSVs from a directory. Returns (tables dict, issues)."""
    directory = Path(directory)
    tables, issues = {}, []
    for name in TABLE_NAMES:
        df, iss = read_table(directory / f"{name}.csv", name)
        issues.extend(iss)
        if df is not None:
            tables[name] = df
    return tables, issues


def empty_table(table: str) -> pd.DataFrame:
    return pd.DataFrame({c: pd.Series(dtype=str) for c in TABLE_COLUMNS[table]})


def tables_signature(tables: dict) -> str:
    """Stable content hash used to invalidate stale optimisation results."""
    import hashlib

    h = hashlib.sha256()
    for name in TABLE_NAMES:
        df: Optional[pd.DataFrame] = tables.get(name)
        h.update(name.encode())
        if df is not None:
            h.update(df.to_csv(index=False).encode())
    return h.hexdigest()
