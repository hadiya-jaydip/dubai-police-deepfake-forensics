"""Cryptographic chain-of-custody helpers for forensic evidence intake."""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict


@dataclass(frozen=True)
class CustodyRecord:
    """Immutable chain-of-custody intake record for an evidence file."""

    intake_id: str
    utc_timestamp: str
    filename: str
    file_path: str
    file_size_bytes: int
    sha256: str
    operator: str = "system"
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable dictionary representation."""
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        """Serialize the record to a formatted JSON string."""
        return json.dumps(self.to_dict(), indent=indent)


def sha256_file(path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute the SHA-256 hex digest of a file using streaming reads."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def create_custody_record(
    path: str | Path,
    operator: str = "system",
    notes: str = "",
) -> CustodyRecord:
    """Create a chain-of-custody intake record for the given evidence file."""
    target = Path(path).expanduser().resolve()
    if not target.is_file():
        raise FileNotFoundError(f"Evidence file not found: {target}")

    stat = target.stat()
    return CustodyRecord(
        intake_id=f"VT-{uuid.uuid4().hex[:12].upper()}",
        utc_timestamp=datetime.now(timezone.utc).isoformat(),
        filename=target.name,
        file_path=str(target),
        file_size_bytes=stat.st_size,
        sha256=sha256_file(target),
        operator=operator,
        notes=notes,
    )
