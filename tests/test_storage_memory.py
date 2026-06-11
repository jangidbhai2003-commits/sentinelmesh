from datetime import datetime, timezone

import pytest

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.ingestion.envelope import EventEnvelope, EventKind, EventSeverity
from sentinelmesh.storage.memory import InMemoryEventRepository
from sentinelmesh.storage.query import EventQuery, EventSort


def event(
    *,
    service: str,
    environment: str = "prod",
    source: str = "prometheus",
    kind: EventKind = EventKind.ALERT,
    severity: EventSeverity = EventSeverity.WARNING,
    minute: int,
    summary: str = "high latency",
    tags: dict[str, str] | None = None,
) -> EventEnvelope:
    return EventEnvelope.create(
        source=source,
        service=service,
        environment=environment,
        kind=kind,
        observed_at=datetime(2026, 6, 9, 10, minute, tzinfo=timezone.utc),
        severity=severity,
        summary=summary,
        tags=tags or {},
    )


def test_repository_upsert_and_get_event():
    stored_event = event(service="payments-api", minute=1)
    repo = InMemoryEventRepository()

    repo.upsert(stored_event)

    assert repo.get(str(stored_event.event_id)) == stored_event


def test_repository_upsert_replaces_existing_event_id():
    original = event(service="payments-api", minute=1, severity=EventSeverity.WARNING)
    replacement = original.with_severity(EventSeverity.CRITICAL)

    repo = InMemoryEventRepository()
    repo.upsert(original)
    repo.upsert(replacement)

    assert repo.count() == 2
    assert repo.get(str(original.event_id)) == original
    assert repo.get(str(replacement.event_id)) == replacement


def test_repository_rejects_invalid_upsert_value():
    repo = InMemoryEventRepository()

    with pytest.raises(ValidationError):
        repo.upsert("bad")  # type: ignore[arg-type]


def test_repository_filters_by_service_and_environment():
    repo = InMemoryEventRepository(
        [
            event(service="payments-api", environment="prod", minute=1),
            event(service="payments-api", environment="staging", minute=2),
            event(service="orders-api", environment="prod", minute=3),
        ]
    )

    page = repo.list(EventQuery(service="payments-api", environment="prod"))

    assert [item.service for item in page.items] == ["payments-api"]
    assert [item.environment for item in page.items] == ["prod"]


def test_repository_filters_by_kind_and_severity():
    repo = InMemoryEventRepository(
        [
            event(service="payments-api", kind=EventKind.ALERT, severity=EventSeverity.CRITICAL, minute=1),
            event(service="payments-api", kind=EventKind.LOG, severity=EventSeverity.ERROR, minute=2),
            event(service="payments-api", kind=EventKind.ALERT, severity=EventSeverity.WARNING, minute=3),
        ]
    )

    page = repo.list(
        EventQuery(
            kinds=(EventKind.ALERT,),
            severities=(EventSeverity.CRITICAL,),
        )
    )

    assert len(page.items) == 1
    assert page.items[0].severity is EventSeverity.CRITICAL


def test_repository_filters_by_time_range_with_exclusive_upper_bound():
    repo = InMemoryEventRepository(
        [
            event(service="payments-api", minute=1),
            event(service="payments-api", minute=2),
            event(service="payments-api", minute=3),
        ]
    )

    page = repo.list(
        EventQuery(
            observed_from=datetime(2026, 6, 9, 10, 2, tzinfo=timezone.utc),
            observed_until=datetime(2026, 6, 9, 10, 3, tzinfo=timezone.utc),
        )
    )

    assert [item.observed_at.minute for item in page.items] == [2]


def test_repository_filters_by_tags_and_summary_text():
    repo = InMemoryEventRepository(
        [
            event(service="payments-api", minute=1, summary="High latency detected", tags={"region": "ap-south-1"}),
            event(service="payments-api", minute=2, summary="Error budget burn", tags={"region": "us-east-1"}),
        ]
    )

    page = repo.list(EventQuery(tags={"region": "ap-south-1"}, summary_contains="latency"))

    assert len(page.items) == 1
    assert page.items[0].tags["region"] == "ap-south-1"


def test_repository_sorts_descending_when_requested():
    repo = InMemoryEventRepository(
        [
            event(service="payments-api", minute=1),
            event(service="payments-api", minute=2),
            event(service="payments-api", minute=3),
        ]
    )

    page = repo.list(EventQuery(sort=EventSort.OBSERVED_AT_DESC))

    assert [item.observed_at.minute for item in page.items] == [3, 2, 1]


def test_repository_uses_stable_cursor_pagination():
    repo = InMemoryEventRepository(
        [
            event(service="payments-api", minute=1),
            event(service="payments-api", minute=2),
            event(service="payments-api", minute=3),
        ]
    )

    first_page = repo.list(EventQuery(limit=2))
    second_page = repo.list(EventQuery(limit=2, cursor=first_page.next_cursor))

    assert [item.observed_at.minute for item in first_page.items] == [1, 2]
    assert [item.observed_at.minute for item in second_page.items] == [3]
    assert first_page.has_more()
    assert not second_page.has_more()


def test_repository_returns_empty_page_for_unknown_cursor():
    first = event(service="payments-api", minute=1)
    second = event(service="payments-api", minute=2)
    replacement = event(service="orders-api", minute=9)

    repo = InMemoryEventRepository([first, second])

    first_page = repo.list(EventQuery(limit=1))
    stale_cursor = first_page.next_cursor

    assert stale_cursor is not None

    repo.delete(str(first_page.items[0].event_id))
    repo.delete(str(second.event_id))
    repo.upsert(replacement)

    page = repo.list(EventQuery(limit=1, cursor=stale_cursor))

    assert page.items == ()


def test_repository_delete_reports_whether_event_existed():
    stored_event = event(service="payments-api", minute=1)
    repo = InMemoryEventRepository([stored_event])

    assert repo.delete(str(stored_event.event_id))
    assert not repo.delete(str(stored_event.event_id))


def test_repository_rejects_empty_get_id():
    repo = InMemoryEventRepository()

    with pytest.raises(ValidationError):
        repo.get(" ")