"""watch.alerts (목표가 알림 판정 · 문구) 단위 테스트."""

from pathlib import Path

import pytest

from watch.alerts import (
    Alert,
    AlertRule,
    due_alerts,
    format_message,
    load_settings,
    mark_sent,
)
from watch.select import Pick


def _pick(price: int, malls: int = 2) -> Pick:
    """테스트용 Pick 을 만든다."""
    return Pick(price=price, name="알파 A", option="", malls=malls)


def _lowest(official: int | None = None, overseas: int | None = None) -> dict[str, dict[str, Pick]]:
    """테스트용 최저가 표를 만든다."""
    result: dict[str, dict[str, Pick]] = {"p1": {}}
    if official is not None:
        result["p1"]["official"] = _pick(official)
    if overseas is not None:
        result["p1"]["overseas"] = _pick(overseas)
    return result


def test_alert_fires_when_at_or_below_target() -> None:
    """가격이 목표가 이하이면 알린다."""
    rules = [AlertRule(product_id="p1", kind="official", target_price=500)]
    alerts = due_alerts(_lowest(official=500), rules, {})
    assert [a.price for a in alerts] == [500]
    assert alerts[0].kind == "official"


def test_alert_not_fired_above_target() -> None:
    """목표가보다 비싸면 알리지 않는다."""
    rules = [AlertRule(product_id="p1", kind="official", target_price=500)]
    assert due_alerts(_lowest(official=501), rules, {}) == []


def test_alert_only_when_lower_than_last_sent() -> None:
    """이미 알린 가격보다 더 낮아졌을 때만 다시 알린다."""
    rules = [AlertRule(product_id="p1", kind="official", target_price=500)]
    sent = {"p1|official": 450}
    assert due_alerts(_lowest(official=450), rules, sent) == []
    assert due_alerts(_lowest(official=460), rules, sent) == []
    assert [a.price for a in due_alerts(_lowest(official=440), rules, sent)] == [440]


def test_alert_kind_any_uses_cheapest_of_official_and_overseas() -> None:
    """kind any 는 정식 · 해외 중 가장 싼 값을 본다."""
    rules = [AlertRule(product_id="p1", kind="any", target_price=300)]
    alerts = due_alerts(_lowest(official=400, overseas=290), rules, {})
    assert len(alerts) == 1
    assert alerts[0].kind == "overseas"
    assert alerts[0].price == 290


def test_alert_missing_product_or_kind_is_silent() -> None:
    """해당 제품 · 종류 가격이 없으면 조용히 넘어간다."""
    rules = [
        AlertRule(product_id="p1", kind="overseas", target_price=999999),
        AlertRule(product_id="zzz", kind="official", target_price=999999),
    ]
    assert due_alerts(_lowest(official=100), rules, {}) == []


def test_mark_sent_records_price_per_rule_key() -> None:
    """보낸 알림은 product|kind 키로 가격을 기록한다."""
    alert = Alert(
        product_id="p1",
        kind="official",
        rule_kind="official",
        target_price=500,
        price=450,
        name="알파 A",
        option="",
        malls=2,
    )
    assert mark_sent({}, [alert]) == {"p1|official": 450}


def test_format_message_has_labels_name_and_hint() -> None:
    """제목 · 본문에 구분 · 가격 · 상품 이름 · 확인 문구가 들어간다."""
    alerts = [
        Alert("p1", "official", "official", 500, 450, "알파 A", "", 2),
        Alert("p1", "overseas", "any", 500, 300, "알파 A", "라지", 1),
    ]
    title, body = format_message(alerts)
    assert title
    assert "정식 판매" in body
    assert "해외구매" in body
    assert "알파 A" in body
    assert "450" in body
    assert "가격 비교 사이트에서 직접 확인" in body


@pytest.mark.parametrize(
    ("entry", "bad"),
    [
        ('{"product_id": "p1", "kind": "official"}', "target_price"),
        ('{"product_id": "p1", "kind": "official", "target_price": "500"}', "target_price"),
        ('{"product_id": "p1", "kind": "official", "target_price": -1}', "target_price"),
        ('{"product_id": "p1", "kind": "official", "target_price": true}', "target_price"),
        ('"p1"', "객체"),
    ],
)
def test_load_settings_bad_line_names_its_number(tmp_path: Path, entry: str, bad: str) -> None:
    """잘못된 줄은 번호와 함께 ValueError 로 올린다."""
    path = tmp_path / "alerts.json"
    ok = '{"product_id": "ok", "kind": "any", "target_price": 1}'
    path.write_text("[" + ok + ", " + entry + "]", encoding="utf-8")
    with pytest.raises(ValueError, match=r"alerts\.json 2번째 줄") as info:
        load_settings(path)
    assert bad in str(info.value)


def test_due_alerts_any_includes_unlabeled() -> None:
    """kind any 는 official · overseas · unlabeled 중 가장 싼 것이다."""
    lowest = {"p1": {"unlabeled": _pick(100)}}
    alerts = due_alerts(lowest, [AlertRule(product_id="p1", kind="any", target_price=200)], {})
    assert [(a.kind, a.price) for a in alerts] == [("unlabeled", 100)]
