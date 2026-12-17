"""Atomic local filesystem writes and dataset naming."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path


def safe_name(value: str) -> str:
    cleaned = "".join(ch.lower() if ch.isalnum() or ch in "-_" else "-" for ch in value).strip("-_")
    if not cleaned:
        raise ValueError("Dataset name must contain an alphanumeric character")
    return cleaned


def atomic_write_bytes(destination: Path, payload: bytes) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=".tmp-", dir=destination.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_name, destination)
    except Exception:
        Path(temporary_name).unlink(missing_ok=True)
        raise
