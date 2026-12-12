"""직구 예상 비용 계산(pipeline.import_cost.estimate) 단위 테스트.

손 계산 표본은 fx 1328.2 · 운임 0 기준으로 고정한다.
"""

from decimal import Decimal
from typing import Any

import pytest

from pipeline.import_cost import Estimate, estimate

RULES: dict[str, Any] = {
    "fx": [
        {"currency": "USD", "krw": 1328.2, "as_of": "2026-12-11"},
        {"currency": "EUR", "krw": 1450.0, "as_of": "2026-12-11"},
    ],
    "rules": [
        {"id": "duty_free_small", "value": 150, "unit": "USD"},
        {"id": "vat_rate", "value": 0.1, "unit": "rate"},
        {"id": "customs_value", "value": None, "unit": None},
        {"id": "customs_fx", "value": None, "unit": None},
        {"id": "vat_base_import", "value": None, "unit": None},
    ],
    "duty_scenarios": [
        {"id": "zero", "label": "관세 0%", "rate": 0.0},
        {"id": "basic8", "label": "관세 8%", "rate": 0.08},
    ],
}
ZERO: dict[str, Any] = RULES["duty_scenarios"][0]
BASIC8: dict[str, Any] = RULES["duty_scenarios"][1]


def test_import_cost_usd_399_at_8_percent() -> None:
    result = estimate(Decimal("399"), Decimal("0"), "USD", RULES, BASIC8)
    assert result == Estimate(
        goods_krw=529951,
        shipping_krw=0,
        customs_value=529951,
        duty=42396,
        vat=57234,
        total=629581,
        exempt=False,
        scenario_id="basic8",
    )


def test_import_cost_usd_399_at_0_percent() -> None:
    result = estimate(Decimal("399"), Decimal("0"), "USD", RULES, ZERO)
    assert result.duty == 0
    assert result.vat == 52995
    assert result.total == 582946
    assert result.exempt is False


def test_import_cost_usd_150_00_is_exempt() -> None:
    result = estimate(Decimal("150.00"), Decimal("0"), "USD", RULES, BASIC8)
    assert result.exempt is True
    assert result.duty == 0
    assert result.vat == 0
    assert result.goods_krw == 199230
    assert result.total == 199230


def test_import_cost_usd_150_01_is_taxed() -> None:
    result = estimate(Decimal("150.01"), Decimal("0"), "USD", RULES, ZERO)
    assert result.exempt is False
    assert result.goods_krw == 199243
    assert result.duty == 0
    assert result.vat == 19924
    assert result.total == 219167


def test_import_cost_shipping_is_added_to_customs_value() -> None:
    result = estimate(Decimal("200"), Decimal("30"), "USD", RULES, BASIC8)
    assert result.goods_krw == 265640
    assert result.shipping_krw == 39846
    assert result.customs_value == 305486
    assert result.duty == 24438
    assert result.vat == 32992
    assert result.total == 362916


def test_import_cost_exemption_uses_goods_price_without_shipping() -> None:
    # 물품가 100 + 운임 20 = 120 이지만 면세 기준은 물품가 100 으로 본다
    result = estimate(Decimal("100"), Decimal("20"), "USD", RULES, BASIC8)
    assert result.exempt is True
    assert result.total == 132820 + 26564


def test_import_cost_non_usd_is_never_exempt() -> None:
    result = estimate(Decimal("100"), Decimal("0"), "EUR", RULES, ZERO)
    assert result.exempt is False
    assert result.goods_krw == 145000
    assert result.vat == 14500
    assert result.total == 159500


def test_import_cost_missing_currency_raises() -> None:
    with pytest.raises(ValueError):
        estimate(Decimal("100"), Decimal("0"), "JPY", RULES, ZERO)


def test_import_cost_missing_duty_free_rule_raises() -> None:
    rules = {**RULES, "rules": [r for r in RULES["rules"] if r["id"] != "duty_free_small"]}
    with pytest.raises(ValueError):
        estimate(Decimal("100"), Decimal("0"), "USD", rules, ZERO)


def test_import_cost_rejects_non_positive_goods() -> None:
    """물품가가 0 이하이면 계산하지 않는다."""
    with pytest.raises(ValueError):
        estimate(Decimal("0"), Decimal("0"), "USD", RULES, BASIC8)
    with pytest.raises(ValueError):
        estimate(Decimal("-5"), Decimal("0"), "USD", RULES, BASIC8)


def test_import_cost_rejects_negative_shipping() -> None:
    """운임이 음수이면 계산하지 않는다."""
    with pytest.raises(ValueError):
        estimate(Decimal("100"), Decimal("-1"), "USD", RULES, BASIC8)


@pytest.mark.parametrize("rate", ["1.5", "-0.1"])
def test_import_cost_rejects_rate_outside_unit_interval(rate: str) -> None:
    """관세율이 0~1 밖이면 계산하지 않는다."""
    scenario = {"id": "bad", "label": "잘못된 경우", "rate": rate}
    with pytest.raises(ValueError):
        estimate(Decimal("200"), Decimal("0"), "EUR", RULES, scenario)
