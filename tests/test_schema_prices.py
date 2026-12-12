"""pipeline.schema 가격 칸 규칙 단위 테스트 (price 파일 네 종)."""

from typing import Any

from pipeline.prices import search_links
from pipeline.schema import (
    check_offline_prices,
    check_price_history,
    check_price_links,
    check_price_queries,
)
from pipeline.stores import store_id

URL = "https://example.com/shop/1"
PRODUCTS: list[dict[str, object]] = [{"id": "sample-glasses-a", "status": "kr_released"}]


def _history() -> dict[str, object]:
    """규칙을 모두 통과하는 공식 가격 변동 행 한 건."""
    return {
        "product_id": "sample-glasses-a",
        "model": "기본",
        "date": "2026-12-01",
        "list_price": 1099000,
        "currency": "KRW",
        "source_url": URL,
        "note": "정가 인상 공지",
    }


STORE_ID = store_id("sample-chain", "서울특별시 마포구 포은로 93-1")
STORES: list[dict[str, Any]] = [
    {
        "id": STORE_ID,
        "products": [{"product_id": "sample-glasses-a", "status": "checking"}],
    }
]


def _offline() -> dict[str, object]:
    """규칙을 모두 통과하는 오프라인 매장 가격 행 한 건."""
    return {
        "store_id": STORE_ID,
        "product_id": "sample-glasses-a",
        "model": "기본",
        "price": 999000,
        "currency": "KRW",
        "surveyed_at": "2026-12-11",
        "method": "visit",
        "note": "",
    }


def _link_row() -> dict[str, object]:
    """price_links 행 한 건 (검색 링크는 pipeline.prices 가 만든 그대로)."""
    product: dict[str, object] = {"id": "sample-glasses-a", "name_ko": "샘플 글래스 A"}
    return {
        "product_id": "sample-glasses-a",
        "query": "샘플 글래스 A",
        "links": search_links(product, {}),
        "official": None,
    }


def test_schema_prices_history_valid_row_passes() -> None:
    assert check_price_history([_history()], PRODUCTS) == []


def test_schema_prices_history_rejects_unknown_key_and_bad_values() -> None:
    row = _history()
    row["lowest_price"] = 1
    row["list_price"] = 0
    row["currency"] = "XYZ"
    row["date"] = "2026-13-01"
    row["source_url"] = "http://example.com/a"
    errors = check_price_history([row], PRODUCTS)
    text = "\n".join(errors)
    assert "lowest_price" in text
    assert "list_price" in text
    assert "currency" in text
    assert "date" in text
    assert "source_url" in text


def test_schema_prices_history_rejects_unknown_product() -> None:
    row = _history()
    row["product_id"] = "ghost"
    errors = check_price_history([row], PRODUCTS)
    assert any("product_id" in e and "products" in e for e in errors)


def test_schema_prices_history_empty_list_passes() -> None:
    assert check_price_history([], PRODUCTS) == []


def test_schema_prices_offline_valid_row_passes() -> None:
    assert check_offline_prices([_offline()], PRODUCTS, STORES) == []


def test_schema_prices_offline_rejects_unknown_store_and_product() -> None:
    row = _offline()
    row["store_id"] = "nope"
    assert any("store_id" in e for e in check_offline_prices([row], PRODUCTS, STORES))
    row2 = _offline()
    row2["product_id"] = "other-glasses"
    assert any("product_id" in e for e in check_offline_prices([row2], PRODUCTS, STORES))


def test_schema_prices_offline_rejects_non_krw_bad_method_and_extra_key() -> None:
    row = _offline()
    row["currency"] = "USD"
    row["method"] = "web"
    row["source_url"] = URL
    text = "\n".join(check_offline_prices([row], PRODUCTS, STORES))
    assert "currency" in text
    assert "method" in text
    assert "source_url" in text


def test_schema_prices_offline_rejects_bad_price_and_date() -> None:
    row = _offline()
    row["price"] = "999000"
    row["surveyed_at"] = "2026-02-30"
    text = "\n".join(check_offline_prices([row], PRODUCTS, STORES))
    assert "price" in text
    assert "surveyed_at" in text


def test_schema_prices_queries_valid_and_empty_pass() -> None:
    assert check_price_queries({}, PRODUCTS) == []
    assert check_price_queries({"sample-glasses-a": "샘플 A"}, PRODUCTS) == []


def test_schema_prices_queries_rejects_unknown_id_blank_and_non_object() -> None:
    assert any("ghost" in e for e in check_price_queries({"ghost": "x"}, PRODUCTS))
    blank = check_price_queries({"sample-glasses-a": " "}, PRODUCTS)
    assert any("sample-glasses-a" in e for e in blank)
    assert check_price_queries([], PRODUCTS) != []


def test_schema_prices_links_valid_row_passes() -> None:
    assert check_price_links([_link_row()], PRODUCTS) == []


def test_schema_prices_links_rejects_foreign_url_and_unknown_product() -> None:
    row = _link_row()
    links: list[dict[str, str]] = [dict(x) for x in row["links"]]  # type: ignore[union-attr]
    links[0]["url"] = "https://example.com/danawa"
    row["links"] = links
    assert any("url" in e for e in check_price_links([row], PRODUCTS))
    row2 = _link_row()
    row2["product_id"] = "ghost"
    assert any("product_id" in e for e in check_price_links([row2], PRODUCTS))
