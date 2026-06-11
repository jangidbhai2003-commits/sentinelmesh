# SentinelMesh

SentinelMesh is a Python backend library for incident intelligence.

It ingests observability events, normalizes them into a shared envelope, and prepares them for rule evaluation, incident grouping, escalation, storage, and reporting.

## Current capabilities

SentinelMesh currently provides:

- normalized event ingestion from Prometheus, Loki, synthetic checks, and PagerDuty-style payloads
- deterministic event storage with filtering and cursor pagination
- metric windows, aggregations, and SLO burn-rate calculations
- rule policy compilation and evaluation
- incident deduplication, lifecycle transitions, and timeline history
- reliability report generation with recursive redaction
- local CLI workflows for snapshots and reports

## Local verification

```bash
python -m pytest
python -m pytest --cov=sentinelmesh --cov-report=term-missing

## Development

Install development dependencies:

## Day 2 ingestion milestone

The ingestion layer now accepts raw events from Prometheus, Loki, synthetic health checks, and PagerDuty-style webhook payloads. Each source is normalized into the shared `EventEnvelope` contract.

```bash
pip install -e ".[dev]"