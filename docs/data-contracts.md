# Data Contracts

SentinelMesh converts external observability payloads into a common event envelope.

## RawEvent

A raw event contains:

- `source`: external system name or supported alias
- `payload`: original source-specific payload body

Raw events are not used directly by rules, incidents, storage, or reports. They must first pass through the normalizer.

## NormalizedPayload

`NormalizedPayload` is an internal bridge between source-specific parsing and public event envelopes.

It contains:

- source
- service
- environment
- kind
- observed_at
- severity
- summary
- attributes
- tags

## EventEnvelope

The event envelope is the public event contract used by later SentinelMesh modules.

It contains:

- event_id
- source
- service
- environment
- kind
- observed_at
- severity
- summary
- attributes
- tags

## Supported source families

The ingestion layer currently supports:

- Prometheus or Alertmanager-style alert payloads
- Loki-style log event payloads
- Synthetic health-check payloads
- PagerDuty incident webhook payloads

## Normalization rules

Source-specific metadata that is not part of the public event contract is preserved inside `attributes`.

Public grouping metadata is stored inside `tags`.

Timestamps are normalized to UTC.

Severity names are normalized to one of:

- info
- warning
- error
- critical