"""목표가 알림 판정 · 문구 · 설정 읽기."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from watch.select import Pick

RuleKind = Literal["official", "overseas", "any"]
KIND_LABELS: dict[str, str] = {
    "official": "정식 판매",
    "overseas": "해외구매",
    "unlabeled": "구분 없음",
}


@dataclass(frozen=True)
class AlertRule:
    """목표가 설정 한 건.

    Attributes:
        product_id: 제품 id.
        kind: official · overseas · any(셋 중 가장 싼 쪽).
        target_price: 목표가(원, 이하면 알림).
    """

    product_id: str
    kind: RuleKind
    target_price: int


@dataclass(frozen=True)
class Alert:
    """보낼 알림 한 건.

    Attributes:
        product_id: 제품 id.
        kind: 실제 잡힌 kind(official · overseas).
        rule_kind: 설정의 kind(any 포함). 기록 키에 쓴다.
        target_price: 목표가.
        price: 현재 최저가.
        name: 상품 이름.
        option: 옵션.
        malls: 몰 수.
    """

    product_id: str
    kind: str
    rule_kind: str
    target_price: int
    price: int
    name: str
    option: str
    malls: int


def _parse_rule(number: int, entry: object) -> AlertRule:
    """alerts.json 의 한 줄을 AlertRule 로 바꾼다. 잘못되면 줄 번호와 함께 ValueError.

    Args:
        number: 줄 번호(1부터).
        entry: JSON 에서 읽은 값.

    Returns:
        AlertRule.

    Raises:
        ValueError: 객체가 아니거나 필드가 틀린 경우.
    """
    prefix = f"alerts.json {number}번째 줄"
    if not isinstance(entry, dict):
        raise ValueError(f"{prefix}: 객체여야 합니다")
    product_id = entry.get("product_id")
    if not isinstance(product_id, str) or not product_id:
        raise ValueError(f"{prefix}: product_id 는 비어 있지 않은 문자열이어야 합니다")
    kind = entry.get("kind")
    if kind not in ("official", "overseas", "any"):
        raise ValueError(f"{prefix}: kind 는 official · overseas · any 중 하나여야 합니다")
    target = entry.get("target_price")
    if target is None:
        raise ValueError(f"{prefix}: target_price 가 없습니다")
    if isinstance(target, bool) or not isinstance(target, int):
        raise ValueError(f"{prefix}: target_price 는 정수(원)여야 합니다")
    if target < 0:
        raise ValueError(f"{prefix}: target_price 는 음수일 수 없습니다")
    return AlertRule(product_id=product_id, kind=kind, target_price=target)


def load_settings(path: Path) -> list[AlertRule]:
    """alerts.json 을 읽는다. 파일이 없으면 빈 목록(알림 없음).

    Args:
        path: 개인 폴더의 alerts.json.

    Returns:
        목표가 설정 목록.

    Raises:
        ValueError: 형식이 잘못된 경우(잘못된 줄의 번호를 메시지에 넣는다).
    """
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("alerts.json 은 목록이어야 합니다")
    return [_parse_rule(number, entry) for number, entry in enumerate(data, start=1)]


def due_alerts(
    lowest: dict[str, dict[str, Pick]],
    settings: list[AlertRule],
    sent: dict[str, int],
) -> list[Alert]:
    """이번에 알려야 할 목표가 도달 항목을 고른다.

    목표가 이하이고, 같은 제품 · 설정 kind 로 이미 알린 가격보다 더 낮을 때만 알린다.

    Args:
        lowest: lowest_by_product 결과.
        settings: 목표가 설정.
        sent: alerts_sent.json 내용(키 `product_id|kind` → 알린 가격).

    Returns:
        보낼 Alert 목록.
    """
    alerts: list[Alert] = []
    for rule in settings:
        picks = lowest.get(rule.product_id, {})
        kinds = ("official", "overseas", "unlabeled") if rule.kind == "any" else (rule.kind,)
        candidates = [(kind, picks[kind]) for kind in kinds if kind in picks]
        if not candidates:
            continue
        kind, pick = min(candidates, key=lambda item: (item[1].price, -item[1].malls))
        if pick.price > rule.target_price:
            continue
        last = sent.get(f"{rule.product_id}|{rule.kind}")
        if last is not None and pick.price >= last:
            continue
        alerts.append(
            Alert(
                product_id=rule.product_id,
                kind=kind,
                rule_kind=rule.kind,
                target_price=rule.target_price,
                price=pick.price,
                name=pick.name,
                option=pick.option,
                malls=pick.malls,
            )
        )
    return alerts


def mark_sent(sent: dict[str, int], alerts: list[Alert]) -> dict[str, int]:
    """보낸 알림의 가격을 기록에 반영한 새 사본을 돌려준다.

    Args:
        sent: 기존 기록.
        alerts: 방금 보낸 알림.

    Returns:
        갱신된 기록.
    """
    updated = dict(sent)
    for alert in alerts:
        updated[f"{alert.product_id}|{alert.rule_kind}"] = alert.price
    return updated


def format_message(alerts: list[Alert]) -> tuple[str, str]:
    """알림 제목 · 본문을 만든다.

    Args:
        alerts: 보낼 알림 목록.

    Returns:
        (제목, 본문).
    """
    title = f"목표가 도달 {len(alerts)}건"
    lines: list[str] = []
    for alert in alerts:
        label = KIND_LABELS.get(alert.kind, alert.kind)
        option = f" ({alert.option})" if alert.option else ""
        lines.append(
            f"[{label}] {alert.name}{option}: {alert.price:,}원 "
            f"(목표 {alert.target_price:,}원 이하, {alert.malls}몰)"
        )
    lines.append("가격 비교 사이트에서 직접 확인하세요.")
    return title, "\n".join(lines)
