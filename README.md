# SentinelMesh

SentinelMesh is a Python backend library for incident intelligence.

It ingests observability events, normalizes them into a shared envelope, and prepares them for rule evaluation, incident grouping, escalation, storage, and reporting.

## Development

Install development dependencies:

## Day 2 ingestion milestone

The ingestion layer now accepts raw events from Prometheus, Loki, synthetic health checks, and PagerDuty-style webhook payloads. Each source is normalized into the shared `EventEnvelope` contract.

```bash
pip install -e ".[dev]"