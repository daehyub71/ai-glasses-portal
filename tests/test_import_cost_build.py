"""직구 예상 비용 파일 빌드(pipeline.build_import_costs) 단위 테스트."""

import json
import pathlib
from typing import Any

from pipeline.build_import_costs import build_import_costs, main
from tests.test_import_cost import RULES


def _product(pid: str, status: str, prices: list[dict[str, Any]]) -> dict[str, Any]:
    """제품 레코드 최소 형태."""
    return {"id": pid, "status": status, "prices": prices}


def _price(model: str, list_price: int, sale: int | None, currency: str) -> dict[str, Any]:
    """가격 줄 하나."""
    return {
        "model": model,
        "list_price": list_price,
        "sale_price": sale,
        "currency": currency,
        "source_url": "https://example.com/p",
        "checked_at": "2026-12-11",
    }


PRODUCTS: list[dict[str, Any]] = [
    _product(
        "b-glasses",
        "overseas_only",
        [_price("기본", 299, None, "USD"), _price("유럽", 899, None, "EUR")],
    ),
    _product("a-glasses", "overseas_only", [_price("할인", 599, 399, "USD")]),
    _product("kr-glasses", "kr_released", [_price("국내", 999000, None, "KRW")]),
]


def test_build_import_costs_only_overseas_products() -> None:
    rows = build_import_costs(PRODUCTS, RULES)
    assert {row["product_id"] for row in rows} == {"a-glasses", "b-glasses"}


def test_build_import_costs_uses_sale_price_when_present() -> None:
    rows = build_import_costs(PRODUCTS, RULES)
    row = next(r for r in rows if r["product_id"] == "a-glasses")
    assert row["price"] == 399
    assert row["model"] == "할인"
    assert row["shipping_assumed"] == 0
    assert row["fx"] == {"krw": 1328.2, "as_of": "2026-12-11"}


def test_build_import_costs_estimates_have_both_scenarios() -> None:
    rows = build_import_costs(PRODUCTS, RULES)
    row = next(r for r in rows if r["product_id"] == "b-glasses")
    assert [e["scenario_id"] for e in row["estimates"]] == ["zero", "basic8"]
    zero = row["estimates"][0]
    assert zero["label"] == "관세 0%"
    assert zero["duty"] == 0
    assert zero["exempt"] is False  # 299 달러는 면세 기준(150) 초과
    assert zero["total"] > 0


def test_build_import_costs_eur_with_fx_is_estimated_not_skipped() -> None:
    rows = build_import_costs(PRODUCTS, RULES)
    eur = [r for r in rows if r["currency"] == "EUR"]
    assert len(eur) == 1
    assert "skipped" not in eur[0]
    assert len(eur[0]["estimates"]) == 2


def test_build_import_costs_skipped_line_has_empty_estimates() -> None:
    products = [_product("c-glasses", "overseas_only", [_price("엔", 30000, None, "JPY")])]
    rows = build_import_costs(products, RULES)
    assert rows[0]["estimates"] == []
    assert rows[0]["skipped"] == "환율 없음"


def test_build_import_costs_rule_ids_are_rules_used() -> None:
    rows = build_import_costs(PRODUCTS, RULES)
    for row in rows:
        assert set(row["rule_ids"]) <= {r["id"] for r in RULES["rules"]}
        assert "vat_rate" in row["rule_ids"]


def test_build_import_costs_main_is_byte_stable(tmp_path: pathlib.Path) -> None:
    (tmp_path / "products.json").write_text(
        json.dumps(PRODUCTS, ensure_ascii=False), encoding="utf-8"
    )
    (tmp_path / "import_rules.json").write_text(
        json.dumps(RULES, ensure_ascii=False), encoding="utf-8"
    )
    assert main(["--data", str(tmp_path)]) == 0
    first = (tmp_path / "import_costs.json").read_bytes()
    assert main(["--data", str(tmp_path)]) == 0
    assert (tmp_path / "import_costs.json").read_bytes() == first
    text = first.decode("utf-8")
    assert text.endswith("\n")
    assert "할인" in text  # ensure_ascii False
    assert '\n  "product_id"' in text  # indent 1


def test_build_import_costs_keeps_decimal_price_precision() -> None:
    """가격을 int() 로 버리지 않는다: 10.5 USD 는 10.5 기준으로 계산한다."""
    products = [
        {
            "id": "fake-overseas",
            "status": "overseas_only",
            "prices": [{"model": "x", "list_price": 10.5, "sale_price": None, "currency": "USD"}],
        }
    ]
    rows = build_import_costs(products, RULES)
    assert rows[0]["price"] == 10.5
    assert rows[0]["estimates"][0]["total"] != 0
