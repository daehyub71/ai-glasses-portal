"""pipeline.prices 순수 함수 단위 테스트 (검색 질의 · 검색 링크 · 공식 가격 · 가격 변동)."""

from urllib.parse import quote

from pipeline.prices import official_price_range, price_changes, search_links, search_query

URL = "https://example.com/shop/1"

PRODUCT: dict[str, object] = {
    "id": "sample-glasses-a",
    "name_ko": "샘플 글래스 A × 젠틀몬스터 (기본형)",
    "prices": [
        {"model": "기본", "list_price": 999000, "sale_price": None, "currency": "KRW"},
        {"model": "프로", "list_price": 1290000, "sale_price": 1190000, "currency": "KRW"},
        {"model": "해외", "list_price": 299, "sale_price": None, "currency": "USD"},
    ],
}


def _row(
    model: str, date: str, price: int, product_id: str = "sample-glasses-a"
) -> dict[str, object]:
    """가격 변동 입력용 공식 가격 행 한 건을 만든다."""
    return {
        "product_id": product_id,
        "model": model,
        "date": date,
        "list_price": price,
        "currency": "KRW",
        "source_url": URL,
        "note": "",
    }


def test_prices_search_query_drops_cross_and_parentheses() -> None:
    assert search_query(PRODUCT, {}) == "샘플 글래스 A 젠틀몬스터"


def test_prices_search_query_uses_override_when_present() -> None:
    assert search_query(PRODUCT, {"sample-glasses-a": "샘플 A"}) == "샘플 A"


def test_prices_search_query_ignores_blank_override() -> None:
    assert search_query(PRODUCT, {"sample-glasses-a": "   "}) == "샘플 글래스 A 젠틀몬스터"


def test_prices_search_links_three_sites_in_order() -> None:
    links = search_links(PRODUCT, {})
    assert [link["site"] for link in links] == ["danawa", "enuri", "naver"]
    assert [link["label"] for link in links] == [
        "다나와에서 보기",
        "에누리에서 보기",
        "네이버 가격비교에서 보기",
    ]
    quoted = quote("샘플 글래스 A 젠틀몬스터", safe="")
    assert links[0]["url"] == f"https://search.danawa.com/dsearch.php?query={quoted}"
    assert links[1]["url"] == f"https://www.enuri.com/search.jsp?keyword={quoted}"
    assert links[2]["url"] == f"https://search.shopping.naver.com/search/all?query={quoted}"


def test_prices_search_links_quote_override_query() -> None:
    links = search_links(PRODUCT, {"sample-glasses-a": "A B/C"})
    assert links[0]["url"].endswith("query=A%20B%2FC")


def test_prices_official_price_range_uses_krw_only() -> None:
    assert official_price_range(PRODUCT) == {
        "min": 999000,
        "max": 1290000,
        "sale_min": 1190000,
        "currency": "KRW",
    }


def test_prices_official_price_range_sale_min_none_without_sale() -> None:
    product: dict[str, object] = {
        "id": "x",
        "prices": [{"model": "기본", "list_price": 500000, "sale_price": None, "currency": "KRW"}],
    }
    result = official_price_range(product)
    assert result is not None
    assert result["sale_min"] is None
    assert result["min"] == result["max"] == 500000


def test_prices_official_price_range_none_without_krw() -> None:
    product: dict[str, object] = {
        "id": "x",
        "prices": [{"model": "해외", "list_price": 299, "sale_price": None, "currency": "USD"}],
    }
    assert official_price_range(product) is None


def test_prices_price_changes_reports_up_and_down_per_model() -> None:
    history = [
        _row("프로", "2026-12-05", 1190000),
        _row("기본", "2026-12-01", 1099000),
        _row("기본", "2026-10-22", 999000),
        _row("프로", "2026-11-01", 1290000),
    ]
    changes = price_changes(history, "sample-glasses-a")
    assert changes == [
        {
            "model": "기본",
            "date": "2026-12-01",
            "from": 999000,
            "to": 1099000,
            "direction": "up",
            "source_url": URL,
        },
        {
            "model": "프로",
            "date": "2026-12-05",
            "from": 1290000,
            "to": 1190000,
            "direction": "down",
            "source_url": URL,
        },
    ]


def test_prices_price_changes_skips_same_value_and_first_row() -> None:
    history = [_row("기본", "2026-10-22", 999000), _row("기본", "2026-12-10", 999000)]
    assert price_changes(history, "sample-glasses-a") == []


def test_prices_price_changes_ignores_other_products() -> None:
    history = [
        _row("기본", "2026-10-22", 999000, product_id="other"),
        _row("기본", "2026-12-01", 1099000, product_id="other"),
    ]
    assert price_changes(history, "sample-glasses-a") == []
