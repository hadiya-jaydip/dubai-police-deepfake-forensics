"""Ephemeral SQLite temporary scan log for Venguard Jh Security — VeriTrace DF.

Stores ONLY lightweight scan metadata (NO raw image/video/audio bytes or file
paths) temporarily for active triage sessions, and automatically purges rows
past their TTL (default: 1 hour). Uploaded media files are deleted immediately
after scanning finishes via TemporaryDirectory.
"""

from __future__ import annotations

import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Dict, List

DEFAULT_DB_PATH = Path(__file__).resolve().parents[1] / "data" / "scans_temp.db"
DEFAULT_TTL_SECONDS = int(os.environ.get("VERITRACE_TEMP_TTL_SEC", "3600"))  # 1 hour

_LOCK = threading.Lock()


class TempScanStore:
    """Thread-safe ephemeral SQLite store with automatic TTL expiration."""

    def __init__(self, db_path: Path = DEFAULT_DB_PATH, ttl_seconds: int = DEFAULT_TTL_SECONDS) -> None:
        self.db_path = Path(db_path)
        self.ttl_seconds = max(60, int(ttl_seconds))
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with _LOCK, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS temp_scans (
                    intake_id TEXT PRIMARY KEY,
                    sha256 TEXT NOT NULL,
                    verdict TEXT NOT NULL,
                    overall_risk REAL,
                    anomaly_count INTEGER NOT NULL DEFAULT 0,
                    latency_ms REAL,
                    channel TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    expires_at REAL NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_temp_scans_expires ON temp_scans (expires_at)")
            conn.commit()

    def purge_expired(self) -> int:
        """Delete expired scan records immediately and return count deleted."""
        now = time.time()
        with _LOCK, self._connect() as conn:
            cur = conn.execute("DELETE FROM temp_scans WHERE expires_at <= ?", (now,))
            conn.commit()
            return int(cur.rowcount or 0)

    def record(self, report: Dict[str, Any], channel: str = "Direct Upload") -> None:
        """Store temporary scan metadata (never raw media bytes) and purge expired rows."""
        custody = report.get("custody", {}) or {}
        summary = report.get("summary", {}) or {}
        intake_id = str(custody.get("intake_id") or "")
        if not intake_id:
            return
        now = time.time()
        expires = now + self.ttl_seconds
        with _LOCK, self._connect() as conn:
            conn.execute("DELETE FROM temp_scans WHERE expires_at <= ?", (now,))
            conn.execute(
                """
                INSERT OR REPLACE INTO temp_scans
                (intake_id, sha256, verdict, overall_risk, anomaly_count, latency_ms, channel, created_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    intake_id,
                    str(custody.get("sha256") or ""),
                    str(summary.get("verdict") or "TRIAGE_ONLY"),
                    float(summary["overall_risk"]) if isinstance(summary.get("overall_risk"), (int, float)) else None,
                    int(summary.get("anomaly_count") or 0),
                    float(summary["elapsed_ms"]) if isinstance(summary.get("elapsed_ms"), (int, float)) else None,
                    str(channel)[:40],
                    now,
                    expires,
                ),
            )
            conn.commit()

    def list_active(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Purge expired rows and return currently active temporary scan entries."""
        self.purge_expired()
        with _LOCK, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT intake_id, sha256, verdict, overall_risk, anomaly_count, latency_ms, channel, created_at, expires_at
                FROM temp_scans
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (max(1, min(200, int(limit))),),
            ).fetchall()
        return [dict(r) for r in rows]

    def clear_all(self) -> int:
        """Delete all temporary scan records immediately."""
        with _LOCK, self._connect() as conn:
            cur = conn.execute("DELETE FROM temp_scans")
            conn.commit()
            return int(cur.rowcount or 0)


temp_store = TempScanStore()
