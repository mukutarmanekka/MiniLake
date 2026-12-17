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
