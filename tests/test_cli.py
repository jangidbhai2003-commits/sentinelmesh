import json
from datetime import datetime, timezone

from sentinelmesh.cli import main
from sentinelmesh.ingestion.envelope import EventEnvelope, EventKind, EventSeverity
from sentinelmesh.storage.memory import InMemoryEventRepository
from sentinelmesh.storage.snapshots import export_events


def event() -> EventEnvelope:
    return EventEnvelope.create(
        source="prometheus",
        service="payments-api",
        environment="prod",
        kind=EventKind.ALERT,
        observed_at=datetime(2026, 6, 9, 10, 0, tzinfo=timezone.utc),
        severity=EventSeverity.CRITICAL,
        summary="payments alert",
    )


def write_snapshot(tmp_path):
    repo = InMemoryEventRepository([event()])
    path = tmp_path / "snapshot.json"
    path.write_text(json.dumps(export_events(repo)), encoding="utf-8")
    return path


def test_cli_version_prints_version(capsys):
    exit_code = main(["version"])

    captured = capsys.readouterr()

    assert exit_code == 0
    assert "sentinelmesh 0.1.0" in captured.out


def test_cli_supported_sources_json(capsys):
    exit_code = main(["supported-sources", "--json"])

    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert exit_code == 0
    assert payload["supported_sources"] == ["prometheus", "loki", "synthetic", "pagerduty"]


def test_cli_snapshot_info_reads_snapshot(tmp_path, capsys):
    path = write_snapshot(tmp_path)

    exit_code = main(["snapshot-info", str(path), "--json"])

    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert exit_code == 0
    assert payload["event_count"] == 1
    assert len(payload["event_ids"]) == 1


def test_cli_reliability_report_reads_snapshot(tmp_path, capsys):
    path = write_snapshot(tmp_path)

    exit_code = main(["reliability-report", str(path), "--json"])

    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert exit_code == 0
    assert payload["total_events"] == 1
    assert payload["by_service"] == {"payments-api": 1}


def test_cli_returns_error_for_missing_snapshot(capsys):
    exit_code = main(["snapshot-info", "missing-file.json"])

    captured = capsys.readouterr()

    assert exit_code == 2
    assert "snapshot file does not exist" in captured.out