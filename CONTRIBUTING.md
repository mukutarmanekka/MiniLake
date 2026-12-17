# Contributing

1. Open an issue describing the problem or proposed change.
2. Create a focused branch from main.
3. Install development dependencies: `pip install -e ".[dev]"`.
4. Add or update tests for changed behavior.
5. Run `ruff check .`, `ruff format --check .`, `mypy src` and `pytest -q`.
6. Submit a pull request describing behavior, design trade-offs and test evidence.

Do not commit generated lakehouse data, local databases, credentials or large source datasets.
