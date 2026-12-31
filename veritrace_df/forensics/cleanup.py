"""Ephemeral storage purge utility and CLI for VeriTrace DF.

Removes expired metadata rows from the temporary SQLite scan log and deletes
stale demux working directories/files older than ``max_age_seconds``.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
import time
from pathlib import Path
from typing import Dict, Optional, Tuple

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from veritrace_df.forensics.temp_store import temp_store
else:
    from .temp_store import temp_store

DEFAULT_DEMUX_ROOT = Path(__file__).resolve().parents[1] / "data" / "demux_tmp"


def _entry_size_bytes(path: Path) -> int:
    """Calculate total size in bytes of a file or directory tree."""
    if path.is_symlink():
        return 0
    if path.is_file():
        try:
            return path.stat().st_size
        except OSError:
            return 0
    total = 0
    if path.is_dir():
        for child in path.rglob("*"):
            if child.is_file() and not child.is_symlink():
                try:
                    total += child.stat().st_size
                except OSError:
                    continue
    return total


def _count_expired_sqlite_rows(now: float) -> int:
    """Read-only count of expired rows in temp_store for dry-run reporting."""
    db_path = temp_store.db_path
    if not db_path.is_file():
        return 0
    try:
        with sqlite3.connect(str(db_path), timeout=10) as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM temp_scans WHERE expires_at <= ?",
                (now,),
            ).fetchone()
            return int(row[0]) if row else 0
    except sqlite3.Error:
        return 0


def _purge_stale_entries(
    folder: Path,
    cutoff: float,
    only_veritrace_prefix: bool,
    dry_run: bool,
) -> Tuple[int, int]:
    """Delete (or count if dry_run) stale direct children inside ``folder``."""
    if not folder.is_dir():
        return 0, 0

    removed = 0
    bytes_freed = 0
    for entry in folder.iterdir():
        if only_veritrace_prefix and not entry.name.startswith("veritrace_"):
            continue
        try:
            mtime = entry.stat().st_mtime
        except OSError:
            continue
        if mtime > cutoff:
            continue

        size = _entry_size_bytes(entry)
        if not dry_run:
            try:
                if entry.is_dir() and not entry.is_symlink():
                    shutil.rmtree(entry)
                else:
                    entry.unlink()
            except OSError:
                continue
        removed += 1
        bytes_freed += size

    return removed, bytes_freed


def purge_ephemeral_storage(
    max_age_seconds: int = 3600,
    demux_root: Optional[Path] = None,
    dry_run: bool = False,
) -> Dict[str, int]:
    """Purge expired SQLite rows and stale demux temp directories/files."""
    max_age = max(0, int(max_age_seconds))
    now = time.time()
    cutoff = now - max_age

    if dry_run:
        expired_deleted = _count_expired_sqlite_rows(now)
    else:
        expired_deleted = temp_store.purge_expired()

    removed_total = 0
    bytes_total = 0

    default_root = DEFAULT_DEMUX_ROOT.resolve()
    removed, freed = _purge_stale_entries(
        default_root,
        cutoff=cutoff,
        only_veritrace_prefix=False,
        dry_run=dry_run,
    )
    removed_total += removed
    bytes_total += freed

    if demux_root is not None:
        custom_root = Path(demux_root).expanduser().resolve()
        if custom_root != default_root:
            removed, freed = _purge_stale_entries(
                custom_root,
                cutoff=cutoff,
                only_veritrace_prefix=True,
                dry_run=dry_run,
            )
            removed_total += removed
            bytes_total += freed

    return {
        "expired_sqlite_rows_deleted": int(expired_deleted),
        "demux_dirs_removed": int(removed_total),
        "bytes_freed": int(bytes_total),
        "max_age_seconds": max_age,
    }


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Purge expired VeriTrace DF temporary scan records and stale demux folders."
    )
    parser.add_argument(
        "--max-age-sec",
        type=int,
        default=3600,
        help="Maximum age in seconds for demux temp directories/files (default: 3600).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report what would be deleted without modifying SQLite or disk.",
    )
    args = parser.parse_args(argv)

    summary = purge_ephemeral_storage(
        max_age_seconds=args.max_age_sec,
        dry_run=args.dry_run,
    )
    summary["dry_run"] = bool(args.dry_run)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
