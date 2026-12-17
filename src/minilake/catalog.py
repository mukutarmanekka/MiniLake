"""SQLite catalog for batches and transformation outcomes."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from minilake.models import IngestResult, TransformResult


class Catalog:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS batches (
                    batch_id TEXT PRIMARY KEY, dataset TEXT NOT NULL, source_path TEXT NOT NULL,
                    bronze_path TEXT NOT NULL, fingerprint TEXT NOT NULL, row_count INTEGER NOT NULL,
                    ingested_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'INGESTED',
                    UNIQUE(dataset, fingerprint)
                );
                CREATE TABLE IF NOT EXISTS transformations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, batch_id TEXT NOT NULL REFERENCES batches(batch_id),
                    dataset TEXT NOT NULL, silver_path TEXT NOT NULL, quarantine_path TEXT NOT NULL,
                    accepted_rows INTEGER NOT NULL, rejected_rows INTEGER NOT NULL, gold_path TEXT,
                    transformed_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS quality_issues (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_id TEXT NOT NULL REFERENCES batches(batch_id),
                    row_number INTEGER NOT NULL,
                    field TEXT,
                    code TEXT NOT NULL,
                    message TEXT NOT NULL,
                    value_json TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_quality_batch
                    ON quality_issues(batch_id, row_number);
                CREATE INDEX IF NOT EXISTS idx_batches_dataset ON batches(dataset, ingested_at DESC);
                CREATE INDEX IF NOT EXISTS idx_transform_batch ON transformations(batch_id, transformed_at DESC);
            """)

    def find_fingerprint(self, dataset: str, fingerprint: str) -> sqlite3.Row | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM batches WHERE dataset=? AND fingerprint=?", (dataset, fingerprint)
            ).fetchone()
            return cast(sqlite3.Row | None, row)

    def register_batch(self, result: IngestResult) -> None:
        with self._connect() as connection:
            connection.execute(
                """INSERT OR IGNORE INTO batches
                (batch_id,dataset,source_path,bronze_path,fingerprint,row_count,ingested_at)
                VALUES (?,?,?,?,?,?,?)""",
                (
                    result.batch_id,
                    result.dataset,
                    result.source_path,
                    result.bronze_path,
                    result.fingerprint,
                    result.row_count,
                    datetime.now(UTC).isoformat(),
                ),
            )

    def latest_batch(self, dataset: str) -> sqlite3.Row | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM batches WHERE dataset=? ORDER BY ingested_at DESC LIMIT 1",
                (dataset,),
            ).fetchone()
            return cast(sqlite3.Row | None, row)

    def register_transform(self, result: TransformResult) -> None:
        with self._connect() as connection:
            cursor = connection.execute(
                """INSERT INTO transformations
                (batch_id,dataset,silver_path,quarantine_path,accepted_rows,rejected_rows,gold_path,transformed_at)
                VALUES (?,?,?,?,?,?,?,?)""",
                (
                    result.batch_id,
                    result.dataset,
                    result.silver_path,
                    result.quarantine_path,
                    result.accepted_rows,
                    result.rejected_rows,
                    result.gold_path,
                    datetime.now(UTC).isoformat(),
                ),
            )
            connection.executemany(
                """INSERT INTO quality_issues
                (batch_id,row_number,field,code,message,value_json) VALUES (?,?,?,?,?,?)""",
                [
                    (
                        result.batch_id,
                        issue.row_number,
                        issue.field,
                        issue.code,
                        issue.message,
                        json.dumps(issue.value, default=str),
                    )
                    for issue in result.quality_issues
                ],
            )

    def quality_issues(self, batch_id: str) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT row_number,field,code,message,value_json
                   FROM quality_issues WHERE batch_id=? ORDER BY row_number,id""",
                (batch_id,),
            ).fetchall()
        return [
            {
                "row_number": row["row_number"],
                "field": row["field"],
                "code": row["code"],
                "message": row["message"],
                "value": json.loads(row["value_json"]) if row["value_json"] else None,
            }
            for row in rows
        ]

    def summary(self, dataset: str | None = None) -> list[dict[str, Any]]:
        query = """SELECT b.dataset,b.batch_id,b.row_count,b.status,b.ingested_at,
            t.accepted_rows,t.rejected_rows,t.gold_path,t.transformed_at
            FROM batches b LEFT JOIN transformations t ON t.batch_id=b.batch_id"""
        params: tuple[str, ...] = ()
        if dataset:
            query += " WHERE b.dataset=?"
            params = (dataset,)
        query += " ORDER BY b.ingested_at DESC,t.transformed_at DESC"
        with self._connect() as connection:
            return [dict(row) for row in connection.execute(query, params).fetchall()]

    def quality_report(self, dataset: str) -> dict[str, Any]:
        with self._connect() as connection:
            row = connection.execute(
                """SELECT b.dataset,b.batch_id,b.row_count,
                t.accepted_rows,t.rejected_rows,t.transformed_at
                FROM batches b LEFT JOIN transformations t ON t.batch_id=b.batch_id
                WHERE b.dataset=? ORDER BY b.ingested_at DESC,t.transformed_at DESC LIMIT 1""",
                (dataset,),
            ).fetchone()
        return dict(row) if row else {"dataset": dataset, "status": "NO_DATA"}

    def to_json(self, dataset: str | None = None) -> str:
        return json.dumps(self.summary(dataset), indent=2, default=str)
