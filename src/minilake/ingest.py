"""Bronze ingestion with content-addressed idempotency."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

from minilake.catalog import Catalog
from minilake.config import Settings
from minilake.models import IngestResult
from minilake.storage import atomic_write_bytes, safe_name


def fingerprint_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def count_rows(path: Path) -> int:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as source:
            return sum(1 for _ in csv.DictReader(source))
    if suffix in {".jsonl", ".ndjson"}:
        return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())
    if suffix == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            return len(payload)
        raise ValueError("JSON source must contain a top-level array")
    raise ValueError(f"Unsupported source extension: {suffix}")


def ingest_file(
    source: Path, dataset: str, settings: Settings, force: bool = False
) -> IngestResult:
    if not source.is_file():
        raise FileNotFoundError(source)
    dataset_name = safe_name(dataset)
    fingerprint = fingerprint_file(source)
    catalog = Catalog(settings.catalog)
    existing = catalog.find_fingerprint(dataset_name, fingerprint)
    if existing and not force:
        return IngestResult(
            dataset=dataset_name,
            batch_id=existing["batch_id"],
            source_path=str(source.resolve()),
            bronze_path=existing["bronze_path"],
            fingerprint=fingerprint,
            row_count=existing["row_count"],
            already_ingested=True,
        )
    batch_id = fingerprint[:16]
    destination = settings.bronze / dataset_name / batch_id / f"source{source.suffix.lower()}"
    atomic_write_bytes(destination, source.read_bytes())
    result = IngestResult(
        dataset=dataset_name,
        batch_id=batch_id,
        source_path=str(source.resolve()),
        bronze_path=str(destination),
        fingerprint=fingerprint,
        row_count=count_rows(source),
    )
    catalog.register_batch(result)
    return result
