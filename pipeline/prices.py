"""가격 검색 질의 · 검색 링크 · 공식 가격 · 가격 변동을 만드는 순수 함수 모음.

가격 비교 사이트에서 자동으로 읽은 가격은 이 모듈이 다루지 않는다 (결정 D4).
여기서 만드는 것은 검색 링크와 손으로 넣은 공식 가격에 대한 계산뿐이다.
"""

import re
from collections.abc import Mapping, Sequence
from typing import Final
from urllib.parse import quote

# (사이트 이름, 버튼 글, 검색 주소 앞부분) — 질의는 quote 로 붙인다
SEARCH_SITES: Final[tuple[tuple[str, str, str], ...]] = (
    ("danawa", "다나와에서 보기", "https://search.danawa.com/dsearch.php?query="),
    ("enuri", "에누리에서 보기", "https://www.enuri.com/search.jsp?keyword="),
    ("naver", "네이버 가격비교에서 보기", "https://search.shopping.naver.com/search/all?query="),
)

_BRACKETED: Final = re.compile(r"\([^)]*\)|（[^）]*）")
_SPACES: Final = re.compile(r"\s+")


def _as_int(value: object) -> int | None:
    """값이 정수(bool 제외)이면 그 값을, 아니면 None 을 돌려준다."""
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


def search_query(product: Mapping[str, object], overrides: Mapping[str, object]) -> str:
    """제품의 가격 검색 질의를 만든다.

    overrides 에 제품 id 의 비어 있지 않은 질의가 있으면 그것을 쓴다. 없으면 한국어 이름에서
    「×」 와 괄호 안 글을 빼고 공백을 정리한다.

    Args:
        product: products.json 의 제품 레코드 (id · name_ko 사용).
        overrides: 제품 id → 검색 질의 덮어쓰기 (data/price_queries.json).

    Returns:
        검색 질의 문자열.
    """
    override = overrides.get(str(product.get("id", "")))
    if isinstance(override, str) and override.strip():
        return _SPACES.sub(" ", override).strip()
    name = str(product.get("name_ko", "")).replace("×", " ")
    name = _BRACKETED.sub(" ", name)
    return _SPACES.sub(" ", name).strip()


def search_links(
    product: Mapping[str, object], overrides: Mapping[str, object]
) -> list[dict[str, str]]:
    """제품의 가격 비교 사이트 검색 링크 세 개를 만든다 (다나와 · 에누리 · 네이버 순).

    Args:
        product: products.json 의 제품 레코드.
        overrides: 제품 id → 검색 질의 덮어쓰기.

    Returns:
        {site, label, url} 사전 목록.
    """
    quoted = quote(search_query(product, overrides), safe="")
    return [
        {"site": site, "label": label, "url": prefix + quoted}
        for site, label, prefix in SEARCH_SITES
    ]


def official_price_range(product: Mapping[str, object]) -> dict[str, object] | None:
    """KRW 공식 가격의 범위를 돌려준다.

    Args:
        product: products.json 의 제품 레코드 (prices 사용).

    Returns:
        {min, max, sale_min, currency} 사전. sale_min 은 할인가가 없으면 None.
        KRW 가격이 하나도 없으면 None.
    """
    prices = product.get("prices")
    if not isinstance(prices, list):
        return None
    krw = [p for p in prices if isinstance(p, dict) and p.get("currency") == "KRW"]
    lists = [v for p in krw if (v := _as_int(p.get("list_price"))) is not None]
    if not lists:
        return None
    sales = [v for p in krw if (v := _as_int(p.get("sale_price"))) is not None]
    return {
        "min": min(lists),
        "max": max(lists),
        "sale_min": min(sales) if sales else None,
        "currency": "KRW",
    }


def price_changes(
    history: Sequence[Mapping[str, object]], product_id: str
) -> list[dict[str, object]]:
    """공식 가격 기록에서 같은 모델의 정가가 바뀐 지점을 찾는다.

    기록을 (model, date) 순으로 보고, 같은 model 의 앞 행과 정가가 다를 때만 낸다.

    Args:
        history: price_history.json 의 행 목록.
        product_id: 대상 제품 id.

    Returns:
        {model, date, from, to, direction(up|down), source_url} 사전 목록.
    """
    rows = sorted(
        (r for r in history if r.get("product_id") == product_id),
        key=lambda r: (str(r.get("model")), str(r.get("date"))),
    )
    last: dict[str, Mapping[str, object]] = {}
    changes: list[dict[str, object]] = []
    for row in rows:
        model = str(row.get("model"))
        previous = last.get(model)
        last[model] = row
        if previous is None:
            continue
        before = _as_int(previous.get("list_price"))
        after = _as_int(row.get("list_price"))
        if before is None or after is None or before == after:
            continue
        changes.append(
            {
                "model": model,
                "date": row.get("date"),
                "from": before,
                "to": after,
                "direction": "up" if after > before else "down",
                "source_url": row.get("source_url"),
            }
        )
    return changes
