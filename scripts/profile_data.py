"""Profile raw Excel/CSV files under data/raw/ to check grain, nulls, duplicates, and value quality."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("path", help="Path to .xls, .xlsx, or .csv file")
    args = parser.parse_args()

    p = Path(args.path)
    if p.suffix.lower() in {".xls", ".xlsx"}:
        xl = pd.ExcelFile(p)
        print(f"Sheets: {xl.sheet_names}")
        df = pd.read_excel(p, sheet_name=0, dtype=object)
    else:
        df = pd.read_csv(p, dtype=object)

    print(f"\nFile: {p} ({p.stat().st_size:,} bytes)")
    print(f"Shape: {df.shape[0]:,} rows x {df.shape[1]} columns")
    print("\nColumns:")
    for c in df.columns:
        non_null = df[c].notna().sum()
        nulls = df[c].isna().sum()
        uniq = df[c].dropna().nunique()
        sample = df[c].dropna().astype(str).head(3).tolist()
        print(f"  - {c!r}: nulls={nulls:,}, non_null={non_null:,}, distinct={uniq:,}, sample={sample}")

    # Check whitespace issues on object columns
    print("\nWhitespace / casing check:")
    for c in df.columns:
        s = df[c].dropna().astype(str)
        ws_diffs = (s != s.str.strip()).sum()
        if ws_diffs:
            print(f"  - {c!r}: {ws_diffs:,} rows have leading/trailing whitespace")
        if s.str.strip().nunique() != s.nunique():
            print(f"  - {c!r}: distinct raw={s.nunique():,} vs trimmed={s.str.strip().nunique():,}")

    # Numeric check for Arrival if present
    cols_lower = {c.strip().lower(): c for c in df.columns}
    if "arrival" in cols_lower:
        arr_col = cols_lower["arrival"]
        arr = pd.to_numeric(df[arr_col], errors="coerce")
        print(f"\nArrival stats:")
        print(f"  - non-numeric / null: {arr.isna().sum():,}")
        print(f"  - min={arr.min()}, median={arr.median()}, max={arr.max()}, sum={arr.sum():,.2f}")
        print(f"  - zero count: {(arr == 0).sum():,}, negative count: {(arr < 0).sum():,}")

    if "year" in cols_lower and "month" in cols_lower:
        y_col, m_col = cols_lower["year"], cols_lower["month"]
        print("\nYear / Month distribution:")
        print(df.groupby([df[y_col].astype(str).str.strip(), df[m_col].astype(str).str.strip()]).size().to_string())

    if "unit" in cols_lower:
        u_col = cols_lower["unit"]
        print("\nUnit distribution (trimmed):")
        print(df[u_col].astype(str).str.strip().value_counts(dropna=False).to_string())

    # Candidate grain duplicate check
    key_names = ["district name", "taluk name", "market name", "commodity", "year", "month", "unit"]
    if all(k in cols_lower for k in key_names):
        kcols = [cols_lower[k] for k in key_names]
        norm = df[kcols].apply(lambda s: s.astype(str).str.strip().str.upper())
        dups = norm.duplicated(keep=False).sum()
        print(f"\nCandidate grain (district, taluk, market, commodity, year, month, unit) duplicate rows: {dups:,}")
        if dups:
            print(df.loc[norm.duplicated(keep=False), kcols + ([cols_lower["arrival"]] if "arrival" in cols_lower else [])].head(10).to_string())

    # Shorter grain without unit
    key_no_unit = ["district name", "taluk name", "market name", "commodity", "year", "month"]
    if all(k in cols_lower for k in key_no_unit):
        kcols = [cols_lower[k] for k in key_no_unit]
        norm = df[kcols].apply(lambda s: s.astype(str).str.strip().str.upper())
        dups = norm.duplicated(keep=False).sum()
        print(f"Shorter grain (without unit) duplicate rows: {dups:,}")

    # Check if market attributes vary within the file (SCD2 signal)
    if all(k in cols_lower for k in ["district name", "taluk name", "market name", "address", "telephone"]):
        mcols = [cols_lower["district name"], cols_lower["taluk name"], cols_lower["market name"]]
        acols = [cols_lower["address"], cols_lower["telephone"]]
        tmp = df[mcols + acols].copy()
        for c in tmp.columns:
            tmp[c] = tmp[c].fillna("").astype(str).str.strip()
        n_addr = tmp.groupby(mcols)[cols_lower["address"]].nunique()
        n_tel = tmp.groupby(mcols)[cols_lower["telephone"]].nunique()
        print(f"\nMarkets with >1 distinct address: {(n_addr > 1).sum()}")
        print(f"Markets with >1 distinct telephone: {(n_tel > 1).sum()}")
        print(f"Total unique (district, taluk, market): {tmp.groupby(mcols).ngroups}")
        print(f"Unique market names alone: {tmp[cols_lower['market name']].str.upper().nunique()}")


if __name__ == "__main__":
    main()
