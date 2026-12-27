"""Demonstrate that dbt tests actually catch bad data by planting a bad row.

Steps:
1. Inserts one intentionally corrupt row into raw.raw_market_arrivals
   (negative arrival '-999' and invalid unit 'Litres').
2. Rebuilds dbt models and runs dbt test (expecting FAILURE).
3. Captures exact failure output into docs/bad_row_test_evidence.txt.
4. Restores raw data cleanly, rebuilds dbt, and verifies 100% PASS.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "warehouse.duckdb"
EVIDENCE_PATH = ROOT / "docs" / "bad_row_test_evidence.txt"
DBT = str(Path(sys.executable).parent / ("dbt.exe" if sys.platform == "win32" else "dbt"))


def run_dbt(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [DBT, *args, "--project-dir", "warehouse", "--profiles-dir", "warehouse"],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )


def main() -> None:
    print("[1/4] Planting bad row into raw.raw_market_arrivals (arrival=-999, unit='Litres')...")
    con = duckdb.connect(str(DB_PATH))
    try:
        con.execute("""
            INSERT INTO raw.raw_market_arrivals (
                district_name, taluk_name, market_name, address, telephone,
                commodity, year, month, arrival, unit,
                _source_file, _landing_date, _row_num
            ) VALUES (
                'Bagalakot', 'Badami', 'BADAMI', 'TEST PLANTED ROW', '000000',
                'PlantedBadCrop', '2012', 'Dec', '-999', 'Litres',
                'PLANTED_TEST_ROW', '2026-12-27', 999999
            )
        """)
    finally:
        con.close()

    try:
        print("[2/4] Rebuilding dbt models & running tests with planted bad row (expecting FAIL)...")
        bad_run = run_dbt("build", "--exclude", "snp_market_directory")
        output = (bad_run.stdout + "\n" + bad_run.stderr).strip()

        if bad_run.returncode == 0:
            raise RuntimeError("ERROR: dbt build unexpectedly PASSED with the planted bad row!")

        # Extract the concise failure summary lines for committed evidence
        interesting = [
            line for line in output.splitlines()
            if any(k in line for k in ("FAIL", "ERROR", "Done.", "Failure in test", "Got ", "accepted_values", "assert_no_negative_arrivals"))
        ]
        evidence = "\n".join([
            "# Planted Bad-Row Test Verification Evidence",
            "# Planted row: district='Bagalakot', market='BADAMI', commodity='PlantedBadCrop',",
            "#              year='2012', month='Dec', arrival='-999', unit='Litres'",
            f"# dbt build exit code: {bad_run.returncode} (EXPECTED non-zero failure)",
            "",
            *interesting,
        ])
        EVIDENCE_PATH.write_text(evidence + "\n", encoding="utf-8")
        print(f"[CAPTURED] Tests caught the bad row! Exit code={bad_run.returncode}. Evidence saved to {EVIDENCE_PATH}")
        for line in interesting[-12:]:
            print("  ", line)
    finally:
        print("[3/4] Removing planted bad row and restoring clean raw table...")
        con = duckdb.connect(str(DB_PATH))
        try:
            deleted = con.execute("DELETE FROM raw.raw_market_arrivals WHERE _source_file = 'PLANTED_TEST_ROW'").fetchall()
            remaining = con.execute("SELECT COUNT(*) FROM raw.raw_market_arrivals").fetchone()[0]
            print(f"[RESTORED] Clean row count in raw.raw_market_arrivals: {remaining:,}")
        finally:
            con.close()

    print("[4/4] Re-running dbt build to verify clean green state...")
    clean_run = run_dbt("build")
    if clean_run.returncode != 0:
        print(clean_run.stdout)
        print(clean_run.stderr)
        raise RuntimeError("Clean dbt build failed after removing planted bad row!")

    summary_lines = [l for l in clean_run.stdout.splitlines() if "Done." in l or "Completed" in l]
    for l in summary_lines:
        print("  ", l)
    with EVIDENCE_PATH.open("a", encoding="utf-8") as f:
        f.write("\n# After removing planted bad row and re-running dbt build:\n")
        f.write(f"# dbt build exit code: {clean_run.returncode} (PASS)\n")
        for l in summary_lines:
            f.write(l + "\n")


if __name__ == "__main__":
    main()
