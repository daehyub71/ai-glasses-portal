"""pipeline.stores (매장 변환 · 주소 분해 · 병합 · 표식) 단위 테스트."""

import datetime

from pipeline.stores import (
    Geo,
    ProductStatus,
    Store,
    apply_lists,
    apply_marks,
    merge_stores,
    split_road_address,
    store_id,
)

TODAY = datetime.date(2026, 12, 11)
KR = frozenset({"ray-ban-meta", "oakley-meta-hstn"})


def _store(
    chain: str = "fake-mart",
    address: str = "서울특별시 테스트구 가짜로 1",
    name: str = "가짜마트 테스트점",
) -> Store:
    """테스트용 매장 한 건을 만든다."""
    return Store(
        id=store_id(chain, address),
        name=name,
        chain=chain,
        address_road=address,
        sido="서울특별시",
        sgg="테스트구",
        geo=None,
        products=(ProductStatus("ray-ban-meta", "checking", None, "2026-12-11"),),
        hours=None,
        origin="chain_list",
        source_url="https://www.meta.com/kr/ai-glasses/",
        checked_at="2026-12-11",
    )


# --- store_id ---


def test_stores_store_id_is_stable_and_chain_prefixed() -> None:
    first = store_id("fake-mart", "서울특별시 테스트구 가짜로 1")
    second = store_id("fake-mart", "서울특별시 테스트구 가짜로 1")
    assert first == second
    assert first.startswith("fake-mart-")
    assert len(first) == len("fake-mart-") + 8


def test_stores_store_id_differs_by_address() -> None:
    assert store_id("fake-mart", "서울특별시 테스트구 가짜로 1") != store_id(
        "fake-mart", "서울특별시 테스트구 경인로 335"
    )


# --- merge_stores ---


def test_stores_merge_joins_same_chain_and_address() -> None:
    a = _store(name="가짜마트 테스트점")
    b = _store(name="가짜 테스트점")
    merged = merge_stores([b, a])
    assert len(merged) == 1
    assert merged[0].id == a.id


def test_stores_merge_is_order_independent_and_sorted() -> None:
    s1 = _store(address="서울특별시 테스트구 가짜로 1")
    s2 = _store(address="서울특별시 테스트구 가짜길 2", name="가짜마트 테스트2점")
    assert merge_stores([s1, s2]) == merge_stores([s2, s1])
    assert [s.address_road for s in merge_stores([s1, s2])] == sorted(
        [s1.address_road, s2.address_road]
    )


def test_stores_merge_keeps_different_chains_at_same_address() -> None:
    a = _store(chain="fake-mart")
    b = _store(chain="fake-two")
    assert len(merge_stores([a, b])) == 2


# --- apply_marks ---


def test_stores_apply_marks_updates_matching_product() -> None:
    store = _store()
    mark = {
        "store_id": store.id,
        "product_id": "ray-ban-meta",
        "status": "trial_confirmed",
        "evidence_url": "https://example.com/proof",
        "checked_at": "2026-12-12",
        "note": "",
    }
    stores, errors = apply_marks([store], [mark])
    assert errors == []
    product = stores[0].products[0]
    assert product.status == "trial_confirmed"
    assert product.evidence_url == "https://example.com/proof"
    assert product.checked_at == "2026-12-12"


def test_stores_apply_marks_reports_unknown_store_and_product() -> None:
    store = _store()
    marks = [
        {
            "store_id": "nope-00000000",
            "product_id": "ray-ban-meta",
            "status": "checking",
            "evidence_url": None,
            "checked_at": "2026-12-12",
            "note": "",
        },
        {
            "store_id": store.id,
            "product_id": "even-g2",
            "status": "checking",
            "evidence_url": None,
            "checked_at": "2026-12-12",
            "note": "",
        },
    ]
    stores, errors = apply_marks([store], marks)
    assert len(errors) == 2
    assert stores[0].products == store.products


def test_stores_geo_dataclass_holds_level() -> None:
    geo = Geo(lat=37.5, lng=126.8, level="building")
    assert geo.level == "building"


# --- 읍 · 면 · 이름 규칙 ---


def test_stores_split_road_address_keeps_eup_in_address_and_sgg_without_it() -> None:
    addr = split_road_address("경기도 화성시 남양읍 ○○로 12 가짜점")
    assert addr is not None
    assert addr.sgg == "화성시"
    assert addr.address_road == "경기도 화성시 남양읍 ○○로 12"


def test_stores_split_road_address_keeps_myeon() -> None:
    addr = split_road_address("경기도 가평군 가평면 ○○로 1")
    assert addr is not None
    assert addr.sgg == "가평군"
    assert addr.address_road == "경기도 가평군 가평면 ○○로 1"


def test_stores_merge_prefers_chain_prefixed_then_short_name() -> None:
    a = _store(name="하우스 노웨어")
    b = _store(name="가짜마트 긴 이름 테스트점")
    c = _store(name="가짜마트 점")
    merged = merge_stores([a, b, c], chain_names={"lotte-himart": "가짜마트"})
    assert len(merged) == 1
    assert merged[0].name == "가짜마트 점"


def test_stores_merge_without_chain_names_keeps_order_by_name() -> None:
    merged = merge_stores([_store(name="나"), _store(name="가")])
    assert merged[0].name == "가"


def _line(**overrides: object) -> dict[str, object]:
    """store_lists.json 한 줄을 만든다."""
    base: dict[str, object] = {
        "chain": "kyobo",
        "name": "교보문고 광화문점",
        "address": "서울특별시 종로구 종로 1 교보생명빌딩 B1",
        "product_id": "even-g2",
        "status": "purchase_confirmed",
        "evidence_url": "https://example.com/list",
        "checked_at": "2026-12-11",
    }
    base.update(overrides)
    return base


def _no_geo(_address: str) -> Geo | None:
    """좌표를 못 찾는 주소 조회 함수."""
    return None


def _geo_at(_address: str) -> Geo | None:
    """어떤 주소든 같은 좌표를 돌려주는 조회 함수."""
    return Geo(lat=37.57, lng=126.98, level="building")


def test_apply_lists_creates_new_store_from_line() -> None:
    stores, errors = apply_lists([], [_line()], _geo_at)
    assert errors == []
    assert len(stores) == 1
    store = stores[0]
    assert store.name == "교보문고 광화문점"
    assert store.chain == "kyobo"
    assert store.address_road == "서울특별시 종로구 종로 1"
    assert store.sido == "서울특별시"
    assert store.sgg == "종로구"
    assert store.origin == "official_list"
    assert store.source_url == "https://example.com/list"
    assert store.hours is None
    assert store.id == store_id("kyobo", "서울특별시 종로구 종로 1")
    assert store.products == (
        ProductStatus("even-g2", "purchase_confirmed", "https://example.com/list", "2026-12-11"),
    )
    assert store.geo is not None
    assert store.geo.level == "building"


def test_apply_lists_new_store_without_geo_keeps_none() -> None:
    stores, errors = apply_lists([], [_line()], _no_geo)
    assert errors == []
    assert stores[0].geo is None


def test_apply_lists_same_store_two_products_adds_second_cell() -> None:
    lines = [_line(), _line(product_id="oakley-meta-hstn", status="trial_confirmed")]
    stores, errors = apply_lists([], lines, _geo_at)
    assert errors == []
    assert len(stores) == 1
    assert [p.product_id for p in stores[0].products] == ["even-g2", "oakley-meta-hstn"]


def test_apply_lists_overwrites_existing_product_cell_keeps_name_and_origin() -> None:
    addr = "서울특별시 종로구 종로 1"
    existing = Store(
        id=store_id("kyobo", addr),
        name="교보문고 기존 이름",
        chain="kyobo",
        address_road=addr,
        sido="서울특별시",
        sgg="종로구",
        geo=Geo(lat=37.5, lng=127.0, level="building"),
        products=(ProductStatus("even-g2", "checking", None, "2026-12-01"),),
        hours="09:00-22:00",
        origin="chain_list",
        source_url="https://example.com/naver",
        checked_at="2026-12-01",
    )
    stores, errors = apply_lists([existing], [_line()], _no_geo)
    assert errors == []
    assert len(stores) == 1
    store = stores[0]
    assert store.name == "교보문고 기존 이름"
    assert store.origin == "chain_list"
    assert store.geo == existing.geo
    assert store.hours == "09:00-22:00"
    assert store.products == (
        ProductStatus("even-g2", "purchase_confirmed", "https://example.com/list", "2026-12-11"),
    )


def test_apply_lists_adds_missing_product_to_existing_store() -> None:
    addr = "서울특별시 종로구 종로 1"
    existing = Store(
        id=store_id("kyobo", addr),
        name="교보문고 광화문점",
        chain="kyobo",
        address_road=addr,
        sido="서울특별시",
        sgg="종로구",
        geo=None,
        products=(ProductStatus("ray-ban-meta", "checking", None, "2026-12-01"),),
        hours=None,
        origin="chain_list",
        source_url="https://example.com/naver",
        checked_at="2026-12-01",
    )
    stores, errors = apply_lists([existing], [_line()], _no_geo)
    assert errors == []
    assert [p.product_id for p in stores[0].products] == ["ray-ban-meta", "even-g2"]


def test_apply_lists_address_failure_reports_and_skips() -> None:
    stores, errors = apply_lists([], [_line(address="부산광역시 해운대구 해운대로 1")], _geo_at)
    assert stores == []
    assert len(errors) == 1
    assert "교보문고 광화문점" in errors[0]


def test_apply_lists_duplicate_chain_address_product_reports_error() -> None:
    stores, errors = apply_lists([], [_line(), _line()], _geo_at)
    assert len(stores) == 1
    assert len(errors) == 1
    assert "중복" in errors[0]


def test_apply_lists_output_is_sorted_by_chain_then_address() -> None:
    lines = [
        _line(chain="kyobo", address="서울특별시 종로구 종로 1 교보생명빌딩 B1"),
        _line(chain="blink", name="블링크", address="서울특별시 중구 세종대로 1"),
    ]
    stores, _ = apply_lists([], lines, _geo_at)
    assert [s.chain for s in stores] == ["blink", "kyobo"]
