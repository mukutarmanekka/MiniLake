# Operations

## Initialize

```bash
minilake init
```

## Ingest

```bash
minilake ingest --source data/sample/orders.csv --dataset orders
```

MiniLake computes a SHA-256 fingerprint. Repeating identical ingestion is a no-op. Use `--force` only when intentionally creating another ingestion attempt.

## Run

```bash
minilake run --dataset orders
```

## Inspect

```bash
minilake report --dataset orders
minilake report --json
minilake quality --dataset orders
```

Bronze is the recovery point. Fix validation or transformation code and rerun the dataset. Do not mutate Bronze data in place. Silver output is batch-scoped; Gold summary is rebuilt atomically.

## Data quality issue history

The quality command includes the latest batch's row-level validation findings:

```bash
minilake quality --dataset orders
```

Each finding includes row number, field, stable reason code, message and original value. Findings are stored in the SQLite catalog and can be queried again after the pipeline process exits.
