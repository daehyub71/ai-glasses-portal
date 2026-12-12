"""해외 직구 예상 비용 계산 (F21) — 순수 함수.

현지 가격을 원화로 바꾸고 관세 · 부가세를 더한 **예상** 비용을 낸다.
관세율은 품목분류를 확인하지 못해 `duty_scenarios` 의 경우마다 따로 계산한다.
규칙 값은 data/import_rules.json 에서 읽은 객체를 그대로 받는다.
금액은 정수 원이며, 중간 계산은 Decimal 로 하고 원 미만은 버린다.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import ROUND_FLOOR, Decimal
from typing import Any


@dataclass(frozen=True)
class Estimate:
    """직구 예상 비용 한 경우(관세율 시나리오 하나)의 결과.

    Attributes:
        goods_krw: 물품가격의 원화 금액.
        shipping_krw: 운임의 원화 금액.
        customs_value: 과세가격(물품가 + 운임)의 원화 금액.
        duty: 관세.
        vat: 부가가치세.
        total: 물품 + 운임 + 관세 + 부가세.
        exempt: 소액 면세(미화 150달러 이하, USD 만) 적용 여부.
        scenario_id: 적용한 관세율 시나리오 id.
    """

    goods_krw: int
    shipping_krw: int
    customs_value: int
    duty: int
    vat: int
    total: int
    exempt: bool
    scenario_id: str


def _floor(value: Decimal) -> int:
    """Decimal 을 원 미만 버림한 정수로 바꾼다.

    Args:
        value: 바꿀 금액.

    Returns:
        버림한 정수.
    """
    return int(value.to_integral_value(rounding=ROUND_FLOOR))


def _fx_krw(rules: Mapping[str, Any], currency: str) -> Decimal:
    """통화의 원화 환율을 규칙 객체의 fx 목록에서 찾는다.

    Args:
        rules: import_rules.json 객체.
        currency: 통화 코드 (예: USD).

    Returns:
        1 단위당 원화 환율.

    Raises:
        ValueError: 그 통화의 환율이 없을 때.
    """
    for row in rules.get("fx", []):
        if row.get("currency") == currency:
            return Decimal(str(row["krw"]))
    raise ValueError(f"환율 없음: {currency}")


def _rule_value(rules: Mapping[str, Any], rule_id: str) -> Decimal:
    """rules 목록에서 id 가 같은 규칙의 value 를 Decimal 로 돌려준다.

    Args:
        rules: import_rules.json 객체.
        rule_id: 규칙 id.

    Returns:
        규칙 값.

    Raises:
        ValueError: 규칙이 없거나 값이 없을 때.
    """
    for rule in rules.get("rules", []):
        if rule.get("id") == rule_id:
            value = rule.get("value")
            if value is None:
                raise ValueError(f"규칙 값 없음: {rule_id}")
            return Decimal(str(value))
    raise ValueError(f"규칙 없음: {rule_id}")


def estimate(
    goods: Decimal,
    shipping: Decimal,
    currency: str,
    rules: Mapping[str, Any],
    scenario: Mapping[str, Any],
) -> Estimate:
    """현지 가격 한 줄과 관세율 시나리오 하나로 직구 예상 비용을 계산한다.

    면세는 currency 가 USD 이고 물품가(운임 제외)가 duty_free_small 값 이하일 때만 적용한다.
    그 밖의 통화는 면세 판단을 하지 않는다.

    Args:
        goods: 현지 물품 가격 (통화 단위).
        shipping: 운임 (통화 단위). 없으면 0.
        currency: 통화 코드.
        rules: import_rules.json 객체 (fx · rules 를 쓴다).
        scenario: duty_scenarios 의 한 항목 (id · rate 를 쓴다).

    Returns:
        예상 비용 결과.

    Raises:
        ValueError: 환율이나 필요한 규칙이 없을 때, 물품가가 0 이하일 때,
            운임이 음수일 때, 관세율이 0~1 밖일 때.
    """
    if goods <= 0:
        raise ValueError("물품가는 0보다 커야 합니다")
    if shipping < 0:
        raise ValueError("운임은 음수일 수 없습니다")
    rate = Decimal(str(scenario["rate"]))
    if not Decimal(0) <= rate <= Decimal(1):
        raise ValueError(f"관세율은 0~1 사이여야 합니다: {scenario['id']}")
    fx = _fx_krw(rules, currency)
    goods_krw = _floor(goods * fx)
    shipping_krw = _floor(shipping * fx)
    customs_value = _floor((goods + shipping) * fx)

    exempt = currency == "USD" and goods <= _rule_value(rules, "duty_free_small")
    if exempt:
        duty = 0
        vat = 0
    else:
        duty = _floor(Decimal(customs_value) * rate)
        vat = _floor(Decimal(customs_value + duty) * _rule_value(rules, "vat_rate"))

    return Estimate(
        goods_krw=goods_krw,
        shipping_krw=shipping_krw,
        customs_value=customs_value,
        duty=duty,
        vat=vat,
        total=goods_krw + shipping_krw + duty + vat,
        exempt=exempt,
        scenario_id=str(scenario["id"]),
    )
