"""pipeline.events (행사 활성 여부) 단위 테스트."""

import datetime

from pipeline.events import active_events

TODAY = datetime.date(2026, 12, 11)


def _event(event_id: str, ends: str | None) -> dict[str, object]:
    """종료일만 다른 행사 레코드를 만든다."""
    return {"id": event_id, "ends": ends}


def test_events_drops_ended_and_keeps_running() -> None:
    events = [
        _event("old", "2026-12-10"),
        _event("now", "2026-12-11"),
        _event("later", "2026-12-24"),
    ]
    assert [e["id"] for e in active_events(events, TODAY)] == ["now", "later"]


def test_events_keeps_open_ended_events() -> None:
    assert [e["id"] for e in active_events([_event("always", None)], TODAY)] == ["always"]


def test_events_empty_list_returns_empty() -> None:
    assert active_events([], TODAY) == []
