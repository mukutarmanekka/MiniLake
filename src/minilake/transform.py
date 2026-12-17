"""Silver validation and Gold analytical aggregation for the sample orders contract."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, cast

import duckdb

from minilake.catalog import Catalog
from minilake.config import Settings
from minilake.models import QualityIssue, TransformResult
from minilake.storage import atomic_write_bytes, safe_name


def _read_rows(path: Path) -> list[dict[str, Any]]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        connection = duckdb.connect(":memory:")
        try:
            records = (
                connection.execute(
                    "SELECT * FROM read_csv_auto(?, header=true, all_varchar=true)", [str(path)]
                )
                .fetchdf()
                .to_dict(orient="records")
            )
            return cast(list[dict[str, Any]], records)
        finally:
            connection.close()
    if suffix == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, list):
            raise ValueError("JSON source must contain a top-level array")
        if not all(isinstance(row, dict) for row in payload):
            raise ValueError("Every JSON array element must be an object")
        return [dict(row) for row in payload]
    if suffix in {".jsonl", ".ndjson"}:
        return [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    raise ValueError(f"Unsupported source extension: {suffix}")


def _validate_order(row: dict[str, Any], row_number: int) -> list[QualityIssue]:
    issues: list[QualityIssue] = []
    for field in ("order_id", "customer_id", "order_date", "amount"):
        value = row.get(field)
        if value is None or str(value).strip() == "":
            issues.append(
                QualityIssue(
                    row_number=row_number,
                    field=field,
                    code="required",
                    message=f"{field} is required",
                    value=value,
                )
            )
    value = row.get("amount")
    if value is not None and str(value).strip():
        try:
            amount = Decimal(str(value))
            if not amount.is_finite() or amount < 0:
                raise ValueError
            row["amount"] = float(amount)
        except (InvalidOperation, TypeError, ValueError):
            issues.append(
                QualityIssue(
                    row_number=row_number,
                    field="amount",
                    code="invalid_amount",
                    message="amount must be a non-negative number",
                    value=value,
                )
            )
    value = row.get("order_date")
    if value:
        try:
            row["order_date"] = date.fromisoformat(str(value)[:10]).isoformat()
        except ValueError:
            issues.append(
                QualityIssue(
                    row_number=row_number,
                    field="order_date",
                    code="invalid_date",
                    message="order_date must be ISO YYYY-MM-DD",
                    value=value,
                )
            )
    return issues


def transform_latest(dataset: str, settings: Settings) -> TransformResult:
    dataset_name = safe_name(dataset)
    catalog = Catalog(settings.catalog)
    batch = catalog.latest_batch(dataset_name)
    if batch is None:
        raise ValueError(f"No Bronze batch found for dataset '{dataset_name}'")
    rows = _read_rows(Path(batch["bronze_path"]))
    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    issues: list[QualityIssue] = []
    seen: set[str] = set()
    for index, row in enumerate(rows, start=1):
        row_issues = _validate_order(row, index)
        if row.get("region") == "west":
            row_issues.append(
                QualityIssue(
                    row_number=index,
                    field="region",
                    code="unsupported_region",
                    message="region 'west' is excluded from this demonstration contract",
                    value="west",
                )
            )
        order_id = str(row.get("order_id", "")).strip()
        if order_id and order_id in seen:
            row_issues.append(
                QualityIssue(
                    row_number=index,
                    field="order_id",
                    code="duplicate",
                    message="order_id must be unique within a batch",
                    value=order_id,
                )
            )
        if order_id:
            seen.add(order_id)
        if row_issues:
            issues.extend(row_issues)
            rejected.append(
                {
                    "row_number": index,
                    "row": row,
                    "issues": [issue.model_dump() for issue in row_issues],
                }
            )
        else:
            accepted.append(row)
    silver_dir = settings.silver / dataset_name / f"batch_id={batch['batch_id']}"
    silver_dir.mkdir(parents=True, exist_ok=True)
    silver_file = silver_dir / "part-00000.parquet"
    temporary = silver_dir / ".part-00000.tmp.parquet"
    connection = duckdb.connect(":memory:")
    try:
        columns = (
            list(rows[0].keys()) if rows else ["order_id", "customer_id", "order_date", "amount"]
        )
        definitions = {
            "order_id": "VARCHAR",
            "customer_id": "VARCHAR",
            "order_date": "DATE",
            "amount": "DOUBLE",
        }
        column_sql = ", ".join(
            f'"{column}" {definitions.get(column, "VARCHAR")}' for column in columns
        )
        connection.execute(f"CREATE TABLE accepted_rows ({column_sql})")
        if accepted:
            placeholders = ", ".join("?" for _ in columns)
            column_names = ", ".join(f'"{column}"' for column in columns)
            connection.executemany(
                f"INSERT INTO accepted_rows ({column_names}) VALUES ({placeholders})",
                [tuple(row.get(column) for column in columns) for row in accepted],
            )
        connection.execute(
            "COPY accepted_rows TO ? (FORMAT PARQUET, COMPRESSION ZSTD)", [str(temporary)]
        )
    finally:
        connection.close()
    temporary.replace(silver_file)
    quarantine_file = (
        settings.quarantine / dataset_name / f"batch_id={batch['batch_id']}" / "rejected.jsonl"
    )
    payload = "".join(json.dumps(item, default=str) + "\\n" for item in rejected).encode("utf-8")
    atomic_write_bytes(quarantine_file, payload)
    result = TransformResult(
        dataset=dataset_name,
        batch_id=batch["batch_id"],
        silver_path=str(silver_file),
        quarantine_path=str(quarantine_file),
        accepted_rows=len(accepted),
        rejected_rows=len(rejected),
        quality_issues=issues,
    )
    catalog.register_transform(result)
    return result


def build_gold_summary(dataset: str, settings: Settings) -> Path:
    dataset_name = safe_name(dataset)
    files = sorted((settings.silver / dataset_name).glob("batch_id=*/part-*.parquet"))
    if not files:
        raise ValueError(f"No Silver Parquet files found for '{dataset_name}'")
    gold_dir = settings.gold / dataset_name / "summary"
    gold_dir.mkdir(parents=True, exist_ok=True)
    destination = gold_dir / "summary.parquet"
    temporary = gold_dir / ".summary.tmp.parquet"
    connection = duckdb.connect(":memory:")
    try:
        source_list = ", ".join(
            "'" + str(path).replace("\\", "/").replace("'", "''") + "'" for path in files
        )
        target = str(temporary).replace("\\", "/").replace("'", "''")
        connection.execute(
            f"""COPY (
                SELECT order_date, COUNT(*) AS order_count,
                       COUNT(DISTINCT customer_id) AS unique_customers,
                       ROUND(SUM(amount), 2) AS gross_revenue,
                       ROUND(AVG(amount), 2) AS average_order_value
                FROM read_parquet([{source_list}])
                GROUP BY order_date ORDER BY order_date
            ) TO '{target}' (FORMAT PARQUET, COMPRESSION ZSTD)"""
        )
    finally:
        connection.close()
    temporary.replace(destination)
    return destination
