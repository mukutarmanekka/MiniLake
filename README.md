# MiniLake

MiniLake is a local-first, reproducible lakehouse for learning and operating core data-engineering patterns without requiring a cloud account. It ingests CSV/JSON data, preserves immutable Bronze files, validates and normalizes records into Silver Parquet, builds analytical Gold datasets, and records every run in a small metadata catalog.

## Features

- Medallion storage: Bronze raw snapshots, Silver validated Parquet, Gold analytical outputs.
- Idempotent ingestion using SHA-256 source fingerprints.
- Data quality validation and row-level quarantine.
- SQLite metadata catalog for batches, transformations and row-level quality findings.
- Preserves source columns in Silver while applying explicit types to contracted fields.
- CLI for initialization, ingestion, transformation, reporting and quality inspection.
- Local-first execution; Docker is optional.
- Tests use temporary storage and small fixtures.

## Quickstart

Requirements: Python 3.11+.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
minilake init
minilake ingest --source data/sample/orders.csv --dataset orders
minilake run --dataset orders
minilake report --dataset orders
pytest
```

Without installing the console command, use `python -m minilake`.

## Storage layout

```text
minilake-data/
  bronze/<dataset>/<batch_id>/source.csv
  silver/<dataset>/batch_id=<batch_id>/part-00000.parquet
  gold/<dataset>/summary/summary.parquet
  quarantine/<dataset>/batch_id=<batch_id>/rejected.jsonl
  catalog/minilake.db
```

Default root is `./minilake-data`. Override with `MINILAKE_HOME` or `--home`.

## Pipeline contract

1. Ingestion copies a source file to Bronze and fingerprints its contents.
2. Re-ingesting identical content is a no-op unless `--force` is supplied.
3. Transformation validates rows and writes accepted records to Silver Parquet.
4. Rejected rows are retained in quarantine with row numbers and validation reasons.
5. Gold creates daily analytical metrics from Silver data.

The included orders data is synthetic and intentionally contains invalid examples.

## Development

```powershell
pip install -e ".[dev]"
ruff check .
ruff format --check .
mypy src
pytest -q
```

See [architecture](docs/architecture.md), [data contracts](docs/data-contracts.md), [operations](docs/operations.md) and [contributing](CONTRIBUTING.md).

## License

MIT. See [LICENSE](LICENSE).
