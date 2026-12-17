# Architecture

```mermaid
flowchart TD
  A[CSV / JSON source] --> B[Ingestion]
  B --> C[Bronze: immutable source batch]
  C --> D[Validation and transformation]
  D -->|Accepted| E[Silver: Parquet]
  D -->|Rejected| F[Quarantine: JSONL]
  E --> G[Gold: daily analytics]
  B --> H[(SQLite catalog)]
  D --> H
  G --> H
```

## Components

- CLI: Typer interface for initialization, ingestion, transformation and reports.
- Bronze: retained source snapshots.
- Silver: Parquet datasets produced using DuckDB.
- Quarantine: row-level validation failures with reason codes.
- Gold: pre-aggregated analytical datasets.
- Catalog: SQLite batch and transformation metadata.

## Design decisions

1. Local filesystem storage avoids cloud credentials.
2. SHA-256 fingerprints make ingestion idempotent.
3. Temporary files are atomically renamed into final paths.
4. DuckDB handles CSV and Parquet without a Spark cluster.
5. The first release demonstrates a typed orders contract.

## Limitations

This release transforms the latest Bronze batch. Cross-batch deduplication, schema migrations, concurrent writers and object-store adapters are future work.
