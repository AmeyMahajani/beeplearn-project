"""Land raw dataset files unchanged into dated folders under data/raw/YYYY-MM-DD/.

Also records a SHA-256 manifest (`manifest.json`) so raw landings are auditable
and idempotent. Never modifies the source bytes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INCOMING_DIR = ROOT / "data" / "incoming"
RAW_DIR = ROOT / "data" / "raw"
ALLOWED_EXTS = {".csv", ".xls", ".xlsx", ".json", ".parquet"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def land_files(landing_date: str) -> Path:
    dest_dir = RAW_DIR / landing_date
    dest_dir.mkdir(parents=True, exist_ok=True)

    candidates = sorted(
        p for p in INCOMING_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in ALLOWED_EXTS
    )
    if not candidates:
        raise SystemExit(f"No data files found in {INCOMING_DIR}")

    manifest_path = dest_dir / "manifest.json"
    entries = []
    if manifest_path.exists():
        entries = json.loads(manifest_path.read_text(encoding="utf-8")).get("files", [])
    existing_hashes = {e["filename"]: e["sha256"] for e in entries}

    for src in candidates:
        digest = sha256_file(src)
        dest = dest_dir / src.name
        if dest.exists() and existing_hashes.get(src.name) == digest:
            print(f"[SKIP] {src.name} already landed unchanged in {dest_dir}")
            continue
        shutil.copy2(src, dest)
        record = {
            "filename": src.name,
            "size_bytes": dest.stat().st_size,
            "sha256": digest,
            "source": "data.gov.in (manual drop to data/incoming)",
            "landed_at_utc": datetime.now(timezone.utc).isoformat(),
            "landing_date": landing_date,
        }
        entries = [e for e in entries if e["filename"] != src.name] + [record]
        print(f"[LANDED] {src.name} -> {dest} ({record['size_bytes']:,} bytes, sha256={digest[:12]}...)")

    manifest_path.write_text(
        json.dumps({"landing_date": landing_date, "files": entries}, indent=2),
        encoding="utf-8",
    )
    print(f"[MANIFEST] Updated {manifest_path}")
    return dest_dir


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Land incoming files unchanged into data/raw/YYYY-MM-DD/.")
    parser.add_argument(
        "--date",
        default=date.today().isoformat(),
        help="Landing date folder name (YYYY-MM-DD). Defaults to today.",
    )
    args = parser.parse_args()
    land_files(args.date)
