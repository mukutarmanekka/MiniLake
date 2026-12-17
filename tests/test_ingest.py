from pathlib import Path

from minilake.catalog import Catalog
from minilake.ingest import ingest_file


def test_ingest_copies_to_bronze_and_registers_batch(settings, tmp_path: Path) -> None:
    source = tmp_path / "orders.csv"
    source.write_text(
        "order_id,customer_id,order_date,amount\n1,c1,2026-01-01,10\n", encoding="utf-8"
    )
    result = ingest_file(source, "orders", settings)
    assert Path(result.bronze_path).exists()
    assert result.row_count == 1
    assert Catalog(settings.catalog).latest_batch("orders")["batch_id"] == result.batch_id


def test_ingest_is_idempotent_for_same_content(settings, tmp_path: Path) -> None:
    source = tmp_path / "orders.csv"
    source.write_text(
        "order_id,customer_id,order_date,amount\n1,c1,2026-01-01,10\n", encoding="utf-8"
    )
    first = ingest_file(source, "orders", settings)
    second = ingest_file(source, "orders", settings)
    assert second.already_ingested is True
    assert first.batch_id == second.batch_id


def test_force_ingest_reuses_content_addressed_batch(settings, tmp_path: Path) -> None:
    source = tmp_path / "orders.csv"
    source.write_text(
        "order_id,customer_id,order_date,amount\n1,c1,2026-01-01,10\n", encoding="utf-8"
    )
    first = ingest_file(source, "orders", settings)
    second = ingest_file(source, "orders", settings, force=True)
    assert second.already_ingested is False
    assert first.batch_id == second.batch_id


def test_ingest_rejects_unsupported_extension(settings, tmp_path: Path) -> None:
    source = tmp_path / "orders.txt"
    source.write_text("unsupported", encoding="utf-8")
    try:
        ingest_file(source, "orders", settings)
    except ValueError as exc:
        assert "Unsupported source extension" in str(exc)
    else:
        raise AssertionError("Expected unsupported extension to fail")
