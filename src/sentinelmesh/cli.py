from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from sentinelmesh.core.errors import SentinelMeshError, ValidationError
from sentinelmesh.reports.serialization import report_to_json
from sentinelmesh.reports.summary import build_reliability_report
from sentinelmesh.storage.memory import InMemoryEventRepository
from sentinelmesh.storage.query import EventQuery
from sentinelmesh.storage.snapshots import restore_events
from sentinelmesh.ingestion.sources import supported_sources


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sentinelmesh",
        description="SentinelMesh local observability workflow tools.",
    )

    subcommands = parser.add_subparsers(dest="command", required=True)

    subcommands.add_parser("version", help="Print the SentinelMesh CLI version.")

    sources_parser = subcommands.add_parser("supported-sources", help="Print supported ingestion sources.")
    sources_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON output.")

    snapshot_parser = subcommands.add_parser("snapshot-info", help="Inspect an event snapshot file.")
    snapshot_parser.add_argument("path", help="Path to a SentinelMesh snapshot JSON file.")
    snapshot_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON output.")

    report_parser = subcommands.add_parser("reliability-report", help="Generate a reliability report from a snapshot.")
    report_parser.add_argument("path", help="Path to a SentinelMesh snapshot JSON file.")
    report_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON output.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "version":
            print("sentinelmesh 0.1.0")
            return 0

        if args.command == "supported-sources":
            return _print_supported_sources(json_output=args.json)

        if args.command == "snapshot-info":
            repo = _load_snapshot_repo(args.path)
            payload = {
                "path": str(args.path),
                "event_count": repo.count(),
                "event_ids": list(repo.all_event_ids()),
            }
            return _print_payload(payload, json_output=args.json)

        if args.command == "reliability-report":
            repo = _load_snapshot_repo(args.path)
            events = repo.list(EventQuery(limit=500)).items
            report = build_reliability_report(events=events, incidents=())
            if args.json:
                print(report_to_json(report))
            else:
                payload = report.to_dict()
                print(f"events: {payload['total_events']}")
                print(f"services: {len(payload['by_service'])}")
                print(f"open incidents: {payload['incident_report']['open_incidents']}")
            return 0

        raise ValidationError(f"unsupported command: {args.command}")
    except SentinelMeshError as exc:
        print(f"sentinelmesh: error: {exc}")
        return 2


def _load_snapshot_repo(path_value: str) -> InMemoryEventRepository:
    path = Path(path_value)

    if not path.exists():
        raise ValidationError(f"snapshot file does not exist: {path}")

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValidationError("snapshot file is not valid JSON") from exc

    return restore_events(payload)


def _print_supported_sources(*, json_output: bool) -> int:
    payload = {"supported_sources": list(supported_sources())}
    return _print_payload(payload, json_output=json_output)


def _print_payload(payload: dict[str, object], *, json_output: bool) -> int:
    if json_output:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        for key, value in payload.items():
            print(f"{key}: {value}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())