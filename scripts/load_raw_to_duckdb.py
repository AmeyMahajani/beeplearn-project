"""Extract & Load raw files from data/raw/YYYY-MM-DD/ unchanged into DuckDB.

Every column is loaded as raw VARCHAR so dbt staging owns all trimming,
cleaning, casting, and business standardization. Adds only technical lineage
columns: _source_file, _landing_date, _row_num.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
DEFAULT_DB = ROOT / "data" / "warehouse.duckdb"
DATE_DIR_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def snake_raw(col: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", col.strip().lower()).strip("_")


def read_raw_file(path: Path) -> pd.DataFrame:
    suffix = path.suffix.lower()
    if suffix in {".xls", ".xlsx"}:
        df = pd.read_excel(path, sheet_name=0, dtype=object)
    elif suffix == ".csv":
        df = pd.read_csv(path, dtype=object, keep_default_na=False)
    else:
        raise ValueError(f"Unsupported file type: {path}")

    df.columns = [snake_raw(str(c)) for c in df.columns]
    # Keep raw values faithfully as strings (no silent stripping or numeric rounding)
    for col in df.columns:
        df[col] = df[col].where(df[col].notna(), None)
        df[col] = df[col].apply(
            lambda v: None if v is None else (str(int(v)) if isinstance(v, float) and v.is_integer() else str(v))
        )
    return df


def load_raw_to_duckdb(db_path: Path, raw_dir: Path) -> None:
    dated_dirs = sorted(
        p for p in raw_dir.iterdir()
        if p.is_dir() and DATE_DIR_RE.match(p.name)
    )
    if not dated_dirs:
        raise SystemExit(f"No dated folders (YYYY-MM-DD) found in {raw_dir}")

    frames: list[pd.DataFrame] = []
    for ddir in dated_dirs:
        for f in sorted(ddir.iterdir()):
            if f.suffix.lower() not in {".xls", ".xlsx", ".csv"}:
                continue
            df = read_raw_file(f)
            df["_source_file"] = f"{ddir.name}/{f.name}"
            df["_landing_date"] = ddir.name
            df["_row_num"] = range(1, len(df) + 1)
            frames.append(df)
            print(f"[READ] {ddir.name}/{f.name}: {len(df):,} rows x {len(df.columns) - 3} source cols")

    if not frames:
        raise SystemExit(f"No data files found under {raw_dir}/YYYY-MM-DD/")

    full_df = pd.concat(frames, ignore_index=True)

    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    try:
        con.execute("CREATE SCHEMA IF NOT EXISTS raw")
        con.execute("DROP TABLE IF EXISTS raw.raw_market_arrivals")
        con.register("incoming_raw", full_df)
        con.execute("CREATE TABLE raw.raw_market_arrivals AS SELECT * FROM incoming_raw")
        row_count = con.execute("SELECT COUNT(*) FROM raw.raw_market_arrivals").fetchone()[0]
        print(f"[LOADED] raw.raw_market_arrivals -> {row_count:,} rows in {db_path}")
    finally:
        con.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Load raw dated files unchanged into DuckDB raw schema.")
    parser.add_argument("--db", default=str(DEFAULT_DB), help="Path to DuckDB database file.")
    parser.add_argument("--raw-dir", default=str(RAW_DIR), help="Path to raw landing root folder.")
    args = parser.parse_args()
    load_raw_to_duckdb(Path(args.db), Path(args.raw_dir))
