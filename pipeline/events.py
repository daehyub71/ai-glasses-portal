"""행사(events.json) 목록에서 화면에 보일 것만 고른다 (docs/SCHEMA.md 의 events 절)."""

import datetime


def active_events(events: list[dict[str, object]], today: datetime.date) -> list[dict[str, object]]:
    """종료일이 지나지 않은 행사만 남긴다. 종료일이 None 인 상시 행사는 남긴다.

    Args:
        events: events.json 레코드 목록. ends 는 YYYY-MM-DD 문자열 또는 None.
        today: 기준 날짜.

    Returns:
        원래 순서를 지킨 활성 행사 목록.
    """
    kept: list[dict[str, object]] = []
    for event in events:
        ends = event.get("ends")
        if isinstance(ends, str) and datetime.date.fromisoformat(ends) < today:
            continue
        kept.append(event)
    return kept
