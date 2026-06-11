# Release Checklist

This checklist is used before publishing a SentinelMesh development release.

## Verification

Run the full test suite:

```bash
python -m pytest
```

Run coverage:

```bash
python -m pytest --cov=sentinelmesh --cov-report=term-missing
```

## Packaging checks

Before release, confirm:

- the package installs with editable install
- the CLI entrypoint starts successfully
- the README describes the current feature set
- the changelog includes the current release notes
- CI runs the test suite on Python 3.12

## Runtime behavior checks

Before release, verify:

- ingestion payloads normalize into event envelopes
- snapshots can be exported and restored
- reliability reports can be generated from snapshots
- sensitive report fields are redacted
- incident lifecycle transitions remain immutable
- all timestamps are normalized to UTC