# SentinelMesh Architecture

SentinelMesh is organized around a pipeline:

1. Raw observability payloads enter the ingestion layer.
2. Payloads are normalized into event envelopes.
3. Events are stored and queried by service, environment, time, tags, and severity.
4. Rules evaluate event streams and metric windows.
5. Matching rules create or update incidents.
6. Incidents move through lifecycle states.
7. Reports summarize incident and reliability behavior.

The first development milestone focuses on stable foundations: timestamps, identifiers, pagination helpers, result wrappers, and event envelopes.