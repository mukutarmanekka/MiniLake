"""Shared domain models."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class IngestResult(BaseModel):
    model_config = ConfigDict(frozen=True)
    dataset: str
    batch_id: str
    source_path: str
    bronze_path: str
    fingerprint: str
    row_count: int
    already_ingested: bool = False


class QualityIssue(BaseModel):
    row_number: int
    field: str | None = None
    code: str
    message: str
    value: Any = None


class TransformResult(BaseModel):
    dataset: str
    batch_id: str
    silver_path: str
    quarantine_path: str
    accepted_rows: int
    rejected_rows: int
    gold_path: str | None = None
    quality_issues: list[QualityIssue] = Field(default_factory=list)
