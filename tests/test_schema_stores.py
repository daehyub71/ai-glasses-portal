"""pipeline.schema 의 stores · store_marks · events 칸 규칙 단위 테스트 (docs/SCHEMA.md)."""

from pipeline.schema import (
    check_events,
    check_store_lists,
    check_store_marks,
    check_stores,
)
from pipeline.stores import store_id

KR = {"ray-ban-meta", "even-g2"}
URL = "https://example.com/a"


def _store() -> dict[str, object]:
    """규칙을 모두 통과하는 매장 한 건을 만든다."""
    return {
        "id": store_id("lotte-himart", "서울특별시 구로구 경인로 334"),
        "name": "롯데하이마트 개봉점",
        "chain": "lotte-himart",
        "address_road": "서울특별시 구로구 경인로 334",
        "sido": "서울특별시",
        "sgg": "구로구",
        "geo": {"lat": 37.497, "lng": 126.857, "level": "building"},
        "products": [
            {
                "product_id": "ray-ban-meta",
                "status": "checking",
                "evidence_url": None,
                "checked_at": "2026-12-11",
            }
        ],
        "hours": None,
        "origin": "chain_list",
        "source_url": URL,
        "checked_at": "2026-12-11",
    }


def _event() -> dict[str, object]:
    """규칙을 모두 통과하는 행사 한 건을 만든다."""
    return {
        "id": "sample-popup-2026-12",
        "title": "샘플 체험 행사",
        "place": "샘플 빌딩 1층",
        "address_road": None,
        "store_id": None,
        "products": ["ray-ban-meta"],
        "starts": "2026-12-10",
        "ends": "2026-12-24",
        "source_url": URL,
        "checked_at": "2026-12-11",
    }


def _mark() -> dict[str, object]:
    """규칙을 모두 통과하는 확인 표식 한 건을 만든다."""
    return {
        "store_id": store_id("lotte-himart", "서울특별시 구로구 경인로 334"),
        "product_id": "ray-ban-meta",
        "status": "trial_confirmed",
        "evidence_url": URL,
        "checked_at": "2026-12-11",
        "note": "",
    }


def _has(errors: list[str], fragment: str) -> bool:
    """오류 목록 가운데 fragment 를 포함한 것이 있는지 본다."""
    return any(fragment in e for e in errors)


# --- stores ---


def test_schema_stores_valid_passes() -> None:
    assert check_stores([_store()], KR) == []


def test_schema_stores_empty_list_passes() -> None:
    assert check_stores([], KR) == []


def test_schema_stores_duplicate_id_reports_error() -> None:
    assert _has(check_stores([_store(), _store()], KR), "id 중복")


def test_schema_stores_sido_not_metro_reports_error() -> None:
    store = _store()
    store["sido"] = "부산광역시"
    assert _has(check_stores([store], KR), "sido")


def test_schema_stores_address_not_starting_with_sido_reports_error() -> None:
    store = _store()
    store["address_road"] = "경기도 구로구 경인로 334"
    assert _has(check_stores([store], KR), "address_road")


def test_schema_stores_geo_null_passes() -> None:
    store = _store()
    store["geo"] = None
    assert check_stores([store], KR) == []


def test_schema_stores_geo_outside_range_reports_error() -> None:
    store = _store()
    store["geo"] = {"lat": 35.1, "lng": 126.857, "level": "building"}
    assert _has(check_stores([store], KR), "geo")


def test_schema_stores_geo_wrong_level_reports_error() -> None:
    store = _store()
    store["geo"] = {"lat": 37.5, "lng": 126.9, "level": "road"}
    assert _has(check_stores([store], KR), "geo")


def test_schema_stores_product_not_kr_released_reports_error() -> None:
    store = _store()
    store["products"] = [
        {
            "product_id": "meta-ray-ban-display",
            "status": "checking",
            "evidence_url": None,
            "checked_at": "2026-12-11",
        }
    ]
    assert _has(check_stores([store], KR), "kr_released")


def test_schema_stores_confirmed_without_evidence_reports_error() -> None:
    store = _store()
    store["products"] = [
        {
            "product_id": "ray-ban-meta",
            "status": "purchase_confirmed",
            "evidence_url": None,
            "checked_at": "2026-12-11",
        }
    ]
    assert _has(check_stores([store], KR), "evidence_url")


def test_schema_stores_no_products_reports_error() -> None:
    store = _store()
    store["products"] = []
    assert _has(check_stores([store], KR), "products")


def test_schema_stores_missing_source_url_reports_error() -> None:
    store = _store()
    store["source_url"] = ""
    assert _has(check_stores([store], KR), "source_url")


def test_schema_stores_bad_checked_at_reports_error() -> None:
    store = _store()
    store["checked_at"] = "2026-13-01"
    assert _has(check_stores([store], KR), "checked_at")


# --- store_marks ---


def test_schema_marks_valid_passes() -> None:
    assert check_store_marks([_mark()], [_store()]) == []


def test_schema_marks_empty_passes() -> None:
    assert check_store_marks([], [_store()]) == []


def test_schema_marks_unknown_store_reports_error() -> None:
    mark = _mark()
    mark["store_id"] = "nope-00000000"
    assert _has(check_store_marks([mark], [_store()]), "store_id")


def test_schema_marks_product_not_in_store_reports_error() -> None:
    mark = _mark()
    mark["product_id"] = "even-g2"
    assert _has(check_store_marks([mark], [_store()]), "product_id")


def test_schema_marks_unknown_status_reports_error() -> None:
    mark = _mark()
    mark["status"] = "maybe"
    assert _has(check_store_marks([mark], [_store()]), "status")


def test_schema_marks_confirmed_without_evidence_reports_error() -> None:
    mark = _mark()
    mark["evidence_url"] = None
    assert _has(check_store_marks([mark], [_store()]), "evidence_url")


# --- events ---


def test_schema_events_valid_passes() -> None:
    assert check_events([_event()], {"ray-ban-meta"}, set()) == []


def test_schema_events_null_ends_passes() -> None:
    event = _event()
    event["ends"] = None
    assert check_events([event], {"ray-ban-meta"}, set()) == []


def test_schema_events_starts_after_ends_reports_error() -> None:
    event = _event()
    event["starts"] = "2026-12-30"
    assert _has(check_events([event], {"ray-ban-meta"}, set()), "starts")


def test_schema_events_unknown_product_reports_error() -> None:
    event = _event()
    event["products"] = ["even-g2-x"]
    assert _has(check_events([event], {"ray-ban-meta"}, set()), "products")


def test_schema_events_unknown_store_reports_error() -> None:
    event = _event()
    event["store_id"] = "ghost-00000000"
    assert _has(check_events([event], {"ray-ban-meta"}, set()), "store_id")


def test_schema_events_duplicate_id_reports_error() -> None:
    assert _has(check_events([_event(), _event()], {"ray-ban-meta"}, set()), "id 중복")


# --- 계약 추가 규칙 (N8 · 칸 목록 · id 는 store_id · 체인 목록) ---


def test_schema_stores_extra_key_mapx_reports_error() -> None:
    store = _store()
    store["mapx"] = "1270000000"
    assert _has(check_stores([store], KR), "mapx")


def test_schema_stores_id_not_from_store_id_reports_error() -> None:
    store = _store()
    store["id"] = "lotte-himart-00000000"
    assert _has(check_stores([store], KR), "store_id")


def test_schema_stores_name_with_angle_bracket_reports_error() -> None:
    store = _store()
    store["name"] = "<b>롯데하이마트</b>"
    assert _has(check_stores([store], KR), "name")


def test_schema_stores_address_without_number_reports_error() -> None:
    store = _store()
    store["address_road"] = "서울특별시 구로구 경인로"
    store["id"] = store_id("lotte-himart", store["address_road"])  # type: ignore[arg-type]
    assert _has(check_stores([store], KR), "address_road")


def test_schema_stores_sgg_not_in_address_reports_error() -> None:
    store = _store()
    store["sgg"] = "강남구"
    assert _has(check_stores([store], KR), "sgg")


def test_schema_stores_geo_extra_key_reports_error() -> None:
    store = _store()
    store["geo"] = {"lat": 37.5, "lng": 126.9, "level": "building", "x": 1}
    assert _has(check_stores([store], KR), "geo")


def test_schema_stores_chain_not_in_sources_reports_error() -> None:
    assert _has(check_stores([_store()], KR, chains={"gentle-monster"}), "chain")


def test_schema_stores_chain_report_allowed_with_sources() -> None:
    store = _store()
    store["chain"] = "report"
    store["id"] = store_id("report", "서울특별시 구로구 경인로 334")
    assert check_stores([store], KR, chains={"gentle-monster"}) == []


def _list_line() -> dict[str, object]:
    """규칙을 모두 통과하는 공식 매장 목록 한 줄을 만든다."""
    return {
        "chain": "kyobo",
        "name": "교보문고 광화문점",
        "address": "서울특별시 종로구 종로 1 교보생명빌딩 B1",
        "product_id": "even-g2",
        "status": "purchase_confirmed",
        "evidence_url": "https://example.com/list",
        "checked_at": "2026-12-11",
    }


def test_check_stores_accepts_official_list_origin() -> None:
    store = _store()
    store["origin"] = "official_list"
    assert check_stores([store], {"ray-ban-meta"}, {"lotte-himart"}) == []


def test_check_store_lists_valid_line_passes() -> None:
    errors = check_store_lists([_list_line()], KR, {"kyobo"})
    assert errors == []


def test_check_store_lists_rejects_extra_or_missing_key() -> None:
    line = _list_line()
    line["phone"] = "02-000-0000"
    del line["checked_at"]
    errors = check_store_lists([line], KR, {"kyobo"})
    assert any("phone" in e for e in errors)
    assert any("checked_at" in e for e in errors)


def test_check_store_lists_rejects_unknown_chain_and_product() -> None:
    line = _list_line()
    line["product_id"] = "no-such-product"
    errors = check_store_lists([line], KR, {"blink"})
    assert any("kyobo" in e for e in errors)
    assert any("no-such-product" in e for e in errors)


def test_check_store_lists_rejects_bad_status_url_date_and_address() -> None:
    line = _list_line()
    line["status"] = "checking"
    line["evidence_url"] = "http://example.com/list"
    line["checked_at"] = "2026-13-01"
    line["address"] = "부산광역시 해운대구 해운대로 1"
    errors = check_store_lists([line], KR, {"kyobo"})
    assert len(errors) == 4
