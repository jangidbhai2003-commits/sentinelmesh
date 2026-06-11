# Silver Readiness Notes

This repository is intended to remain private while it is prepared for Project Silver review.

## Repository shape

- Python package source lives under `src/sentinelmesh`.
- Tests live under the plural `tests/` directory.
- The repository includes a Dockerfile for repeatable execution.
- The repository includes a GitHub Actions workflow for tests and coverage.
- The repository keeps documentation under `docs/`.

## Functional areas

SentinelMesh currently includes:

- Core timestamp and identifier utilities.
- Ingestion contracts and source-specific normalization.
- Event storage, querying, pagination, and snapshots.
- Metric windows, aggregation, and burn-rate helpers.
- Rule policy compilation and evaluation.
- Incident deduplication, lifecycle, and timeline records.
- Reliability reports and redacted JSON serialization.
- Local CLI workflows.

## Local verification

Run:

```bash
python -m pytest
python -m pytest --cov=sentinelmesh --cov-report=term-missing
git status
git log --oneline