from pathlib import Path

import duckdb
import pytest

from minilake.ingest import ingest_file
from minilake.transform import build_gold_summary, transform_latest


def test_transform_splits_valid_and_invalid_rows(settings) -> None:
    source = Path(__file__).parents[1] / "data" / "sample" / "orders.csv"
    ingest_file(source, "orders", settings)
    result = transform_latest("orders", settings)
    assert result.accepted_rows == 3
    assert result.rejected_rows == 5
    assert Path(result.silver_path).exists()
    assert Path(result.quarantine_path).exists()


def test_gold_summary_contains_daily_metrics(settings, tmp_path: Path) -> None:
    source = tmp_path / "orders.csv"
    source.write_text(
        "order_id,customer_id,order_date,amount\n1,c1,2026-01-01,10\n2,c2,2026-01-01,20\n",
        encoding="utf-8",
    )
    ingest_file(source, "orders", settings)
    transform_latest("orders", settings)
    gold = build_gold_summary("orders", settings)
    rows = (
        duckdb.connect(":memory:")
        .execute(
            "SELECT order_count, unique_customers, gross_revenue FROM read_parquet(?)", [str(gold)]
        )
        .fetchall()
    )
    assert rows == [(2, 2, 30.0)]


def test_transform_requires_a_batch(settings) -> None:
    with pytest.raises(ValueError, match="No Bronze batch"):
        transform_latest("missing", settings)


def test_transform_rejects_json_arrays_with_non_object_values(settings, tmp_path: Path) -> None:
    source = tmp_path / "orders.json"
    source.write_text('[{"order_id":"1"}, 4]', encoding="utf-8")
    ingest_file(source, "orders", settings)
    with pytest.raises(ValueError, match="Every JSON array element must be an object"):
        transform_latest("orders", settings)
