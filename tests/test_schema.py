"""pipeline.schema 자료 칸 규칙 단위 테스트 (docs/SCHEMA.md 규칙 표 기준)."""

from pipeline.schema import SPEC_KEYS, check_features, check_outlook, check_products

OFFICIAL_URL = "https://example.com/shop/1"
PRESS_URL = "https://example.com/news/1"
FEATURE_IDS = {"sample-glasses-a"}


def _product() -> dict[str, object]:
    """규칙을 모두 통과하는 제품 한 건을 새로 만든다."""
    specs: dict[str, object] = {key: None for key in SPEC_KEYS}
    specs["weight_g"] = {"value": 49, "source_url": OFFICIAL_URL, "checked_at": "2026-12-11"}
    specs["battery"] = {"value": "약 4시간", "source_url": OFFICIAL_URL, "checked_at": "2026-12-11"}
    return {
        "id": "sample-glasses-a",
        "name_ko": "샘플 글래스 A",
        "name_en": "Sample Glasses A",
        "maker": "Sample Maker",
        "category": "display",
        "status": "kr_released",
        "released_kr": "2026-10-22",
        "summary": "렌즈 화면에 자막을 띄우는 샘플 안경",
        "official_url": OFFICIAL_URL,
        "specs": specs,
        "sellers": [{"name": "샘플 공식몰", "url": OFFICIAL_URL}],
        "prices": [
            {
                "model": "기본",
                "list_price": 999000,
                "sale_price": None,
                "currency": "KRW",
                "source_url": OFFICIAL_URL,
                "checked_at": "2026-12-11",
            }
        ],
        "image": None,
        "overseas": None,
        "sources": [{"url": OFFICIAL_URL, "kind": "official", "note": "가격"}],
        "checked_at": "2026-12-11",
    }


def _feature() -> dict[str, object]:
    """규칙을 모두 통과하는 기능 한 건을 새로 만든다."""
    return {
        "product_id": "sample-glasses-a",
        "feature": "live_translation",
        "status": "works",
        "note": "한국어 포함 실시간 번역 자막",
        "source_url": OFFICIAL_URL,
        "checked_at": "2026-12-11",
    }


def _outlook() -> dict[str, object]:
    """규칙을 모두 통과하는 동향 한 건을 새로 만든다."""
    return {
        "id": "sample-2027",
        "title": "샘플 2027 신제품",
        "maker": "Sample Maker",
        "expected": "2027 상반기",
        "kr_launch": "unknown",
        "label": "press",
        "summary": "2027년 상반기 출시가 보도됐다.",
        "sources": [{"url": PRESS_URL, "kind": "press", "note": ""}],
        "checked_at": "2026-12-11",
    }


def _assert_error(errors: list[str], fragment: str) -> None:
    """오류 목록 가운데 fragment 를 포함한 문자열이 있는지 확인한다."""
    assert any(fragment in error for error in errors), errors


# --- products ---


def test_schema_product_valid_passes() -> None:
    assert check_products([_product()]) == []


def test_schema_product_id_uppercase_reports_error() -> None:
    item = _product()
    item["id"] = "Sample"
    _assert_error(check_products([item]), "id")


def test_schema_product_id_duplicate_reports_error() -> None:
    errors = check_products([_product(), _product()])
    _assert_error(errors, "중복")


def test_schema_product_category_unknown_reports_error() -> None:
    item = _product()
    item["category"] = "watch"
    _assert_error(check_products([item]), "category")


def test_schema_product_status_unknown_reports_error() -> None:
    item = _product()
    item["status"] = "sold_out"
    _assert_error(check_products([item]), "status")


def test_schema_product_kr_released_without_date_is_allowed() -> None:
    item = _product()
    item["released_kr"] = None
    assert check_products([item]) == []


def test_schema_product_date_on_not_kr_released_reports_error() -> None:
    item = _product()
    item["status"] = "upcoming"
    item["sellers"] = []
    item["prices"] = []
    _assert_error(check_products([item]), "released_kr")


def test_schema_product_impossible_calendar_date_reports_error() -> None:
    item = _product()
    item["released_kr"] = "2026-02-30"
    _assert_error(check_products([item]), "released_kr")


def test_schema_product_summary_120_chars_passes() -> None:
    item = _product()
    item["summary"] = "가" * 120
    assert check_products([item]) == []


def test_schema_product_summary_121_chars_reports_error() -> None:
    item = _product()
    item["summary"] = "가" * 121
    _assert_error(check_products([item]), "summary")


def test_schema_product_specs_missing_key_reports_error() -> None:
    item = _product()
    specs = item["specs"]
    assert isinstance(specs, dict)
    del specs["battery"]
    _assert_error(check_products([item]), "battery")


def test_schema_product_specs_extra_key_reports_error() -> None:
    item = _product()
    specs = item["specs"]
    assert isinstance(specs, dict)
    specs["price"] = None
    _assert_error(check_products([item]), "price")


def test_schema_product_weight_as_string_reports_error() -> None:
    item = _product()
    specs = item["specs"]
    assert isinstance(specs, dict)
    specs["weight_g"] = {"value": "49", "source_url": OFFICIAL_URL, "checked_at": "2026-12-11"}
    _assert_error(check_products([item]), "weight_g")


def test_schema_product_spec_source_url_not_http_reports_error() -> None:
    item = _product()
    specs = item["specs"]
    assert isinstance(specs, dict)
    specs["battery"] = {
        "value": "약 4시간",
        "source_url": "ftp://example.com",
        "checked_at": "2026-12-11",
    }
    _assert_error(check_products([item]), "battery")


def test_schema_product_kr_released_without_sellers_reports_error() -> None:
    item = _product()
    item["sellers"] = []
    _assert_error(check_products([item]), "sellers")


def test_schema_product_upcoming_without_sellers_passes() -> None:
    item = _product()
    item["status"] = "upcoming"
    item["released_kr"] = None
    item["sellers"] = []
    item["prices"] = []
    assert check_products([item]) == []


def test_schema_product_list_price_not_positive_reports_error() -> None:
    item = _product()
    prices = item["prices"]
    assert isinstance(prices, list)
    prices[0]["list_price"] = True
    _assert_error(check_products([item]), "list_price")


def test_schema_product_sale_price_above_list_reports_error() -> None:
    item = _product()
    prices = item["prices"]
    assert isinstance(prices, list)
    prices[0]["sale_price"] = 1000000
    _assert_error(check_products([item]), "sale_price")


def test_schema_product_sale_price_equal_list_passes() -> None:
    item = _product()
    prices = item["prices"]
    assert isinstance(prices, list)
    prices[0]["sale_price"] = 999000
    assert check_products([item]) == []


def test_schema_product_currency_unknown_reports_error() -> None:
    item = _product()
    prices = item["prices"]
    assert isinstance(prices, list)
    prices[0]["currency"] = "KRWX"
    _assert_error(check_products([item]), "currency")


def test_schema_product_kr_released_without_krw_price_reports_error() -> None:
    item = _product()
    prices = item["prices"]
    assert isinstance(prices, list)
    prices[0]["currency"] = "USD"
    _assert_error(check_products([item]), "KRW")


def test_schema_product_price_source_missing_from_sources_reports_error() -> None:
    item = _product()
    prices = item["prices"]
    assert isinstance(prices, list)
    prices[0]["source_url"] = "https://example.com/blog/9"
    _assert_error(check_products([item]), "source_url")


def test_schema_product_price_source_listed_in_press_sources_passes() -> None:
    item = _product()
    prices = item["prices"]
    assert isinstance(prices, list)
    prices[0]["source_url"] = PRESS_URL
    sources = item["sources"]
    assert isinstance(sources, list)
    sources.append({"url": PRESS_URL, "kind": "press", "note": "가격 보도"})
    assert check_products([item]) == []


def test_schema_product_overseas_only_without_overseas_reports_error() -> None:
    item = _product()
    item["status"] = "overseas_only"
    item["released_kr"] = None
    item["sellers"] = []
    item["prices"] = []
    _assert_error(check_products([item]), "overseas")


def test_schema_product_overseas_only_with_overseas_passes() -> None:
    item = _product()
    item["status"] = "overseas_only"
    item["released_kr"] = None
    item["sellers"] = []
    item["prices"] = []
    item["overseas"] = {"countries": ["미국"], "note": "해외 출시"}
    assert check_products([item]) == []


def test_schema_product_sources_empty_reports_error() -> None:
    item = _product()
    item["sources"] = []
    _assert_error(check_products([item]), "sources")


def test_schema_product_sources_without_official_or_press_reports_error() -> None:
    item = _product()
    item["sources"] = [{"url": OFFICIAL_URL, "kind": "blog", "note": ""}]
    _assert_error(check_products([item]), "official")


def test_schema_product_source_kind_unknown_reports_error() -> None:
    item = _product()
    sources = item["sources"]
    assert isinstance(sources, list)
    sources.append({"url": PRESS_URL, "kind": "rumor", "note": ""})
    _assert_error(check_products([item]), "kind")


def test_schema_product_checked_at_invalid_reports_error() -> None:
    item = _product()
    item["checked_at"] = "2026/12/11"
    _assert_error(check_products([item]), "checked_at")


def test_schema_product_missing_field_reports_error_without_exception() -> None:
    item = _product()
    del item["maker"]
    _assert_error(check_products([item]), "maker")


def test_schema_product_wrong_type_reports_error_without_exception() -> None:
    item = _product()
    item["summary"] = 123
    _assert_error(check_products([item]), "summary")


def test_schema_product_non_dict_item_reports_error_without_exception() -> None:
    errors = check_products(["not-a-dict"])  # type: ignore[list-item]
    assert len(errors) == 1


# --- features ---


def test_schema_feature_valid_passes() -> None:
    assert check_features([_feature()], FEATURE_IDS) == []


def test_schema_feature_unknown_product_id_reports_error() -> None:
    item = _feature()
    item["product_id"] = "ghost"
    _assert_error(check_features([item], FEATURE_IDS), "product_id")


def test_schema_feature_duplicate_pair_reports_error() -> None:
    errors = check_features([_feature(), _feature()], FEATURE_IDS)
    _assert_error(errors, "중복")


def test_schema_feature_unknown_feature_reports_error() -> None:
    item = _feature()
    item["feature"] = "gaming"
    _assert_error(check_features([item], FEATURE_IDS), "feature")


def test_schema_feature_unknown_status_reports_error() -> None:
    item = _feature()
    item["status"] = "maybe"
    _assert_error(check_features([item], FEATURE_IDS), "status")


def test_schema_feature_works_without_source_url_reports_error() -> None:
    item = _feature()
    item["source_url"] = None
    _assert_error(check_features([item], FEATURE_IDS), "source_url")


def test_schema_feature_not_without_source_url_reports_error() -> None:
    item = _feature()
    item["status"] = "not"
    item["source_url"] = None
    _assert_error(check_features([item], FEATURE_IDS), "source_url")


def test_schema_feature_checking_without_source_url_passes() -> None:
    item = _feature()
    item["status"] = "checking"
    item["source_url"] = None
    assert check_features([item], FEATURE_IDS) == []


def test_schema_feature_note_80_chars_passes() -> None:
    item = _feature()
    item["note"] = "가" * 80
    assert check_features([item], FEATURE_IDS) == []


def test_schema_feature_note_81_chars_reports_error() -> None:
    item = _feature()
    item["note"] = "가" * 81
    _assert_error(check_features([item], FEATURE_IDS), "note")


def test_schema_feature_checked_at_invalid_reports_error() -> None:
    item = _feature()
    item["checked_at"] = "2026-13-01"
    _assert_error(check_features([item], FEATURE_IDS), "checked_at")


def test_schema_feature_missing_note_reports_error_without_exception() -> None:
    item = _feature()
    del item["note"]
    _assert_error(check_features([item], FEATURE_IDS), "note")


# --- outlook ---


def test_schema_outlook_valid_passes() -> None:
    assert check_outlook([_outlook()]) == []


def test_schema_outlook_id_invalid_reports_error() -> None:
    item = _outlook()
    item["id"] = "2027 Glasses"
    _assert_error(check_outlook([item]), "id")


def test_schema_outlook_id_duplicate_reports_error() -> None:
    _assert_error(check_outlook([_outlook(), _outlook()]), "중복")


def test_schema_outlook_kr_launch_unknown_reports_error() -> None:
    item = _outlook()
    item["kr_launch"] = "maybe"
    _assert_error(check_outlook([item]), "kr_launch")


def test_schema_outlook_label_unknown_reports_error() -> None:
    item = _outlook()
    item["label"] = "gossip"
    _assert_error(check_outlook([item]), "label")


def test_schema_outlook_official_label_with_only_press_source_reports_error() -> None:
    item = _outlook()
    item["label"] = "official"
    _assert_error(check_outlook([item]), "official")


def test_schema_outlook_official_label_with_official_source_passes() -> None:
    item = _outlook()
    item["label"] = "official"
    item["sources"] = [{"url": OFFICIAL_URL, "kind": "official", "note": ""}]
    assert check_outlook([item]) == []


def test_schema_outlook_press_label_with_only_blog_source_reports_error() -> None:
    item = _outlook()
    item["sources"] = [{"url": PRESS_URL, "kind": "blog", "note": ""}]
    _assert_error(check_outlook([item]), "press")


def test_schema_outlook_press_label_with_press_source_passes() -> None:
    assert check_outlook([_outlook()]) == []


def test_schema_outlook_rumor_label_with_blog_source_passes() -> None:
    item = _outlook()
    item["label"] = "rumor"
    item["sources"] = [{"url": PRESS_URL, "kind": "blog", "note": ""}]
    assert check_outlook([item]) == []


def test_schema_outlook_summary_200_chars_passes() -> None:
    item = _outlook()
    item["summary"] = "가" * 200
    assert check_outlook([item]) == []


def test_schema_outlook_summary_201_chars_reports_error() -> None:
    item = _outlook()
    item["summary"] = "가" * 201
    _assert_error(check_outlook([item]), "summary")


def test_schema_outlook_sources_empty_reports_error() -> None:
    item = _outlook()
    item["sources"] = []
    _assert_error(check_outlook([item]), "sources")


def test_schema_outlook_checked_at_invalid_reports_error() -> None:
    item = _outlook()
    item["checked_at"] = "2026-02-29"
    _assert_error(check_outlook([item]), "checked_at")


def test_schema_outlook_missing_field_reports_error_without_exception() -> None:
    item = _outlook()
    del item["expected"]
    _assert_error(check_outlook([item]), "expected")


# --- products.image (공식 사진 주소 칸 — DS4: 사진은 저장하지 않고 불러온다) ---


def _image() -> dict[str, object]:
    """규칙을 모두 통과하는 사진 칸 값 한 건을 새로 만든다."""
    return {
        "url": "https://kr.rokid.com/media/glasses.png",
        "source_url": OFFICIAL_URL,
        "checked_at": "2026-12-11",
    }


def test_schema_product_image_valid_passes() -> None:
    item = _product()
    item["image"] = _image()
    assert check_products([item]) == []


def test_schema_product_image_http_url_reports_error() -> None:
    item = _product()
    image = _image()
    image["url"] = "http://kr.rokid.com/media/glasses.png"
    item["image"] = image
    _assert_error(check_products([item]), "image")


def test_schema_product_image_missing_key_reports_error() -> None:
    item = _product()
    image = _image()
    del image["checked_at"]
    item["image"] = image
    _assert_error(check_products([item]), "checked_at")


def test_schema_product_image_extra_key_reports_error() -> None:
    item = _product()
    image = _image()
    image["width"] = 800
    item["image"] = image
    _assert_error(check_products([item]), "width")


def test_schema_product_image_zoom_valid_passes() -> None:
    item = _product()
    image = _image()
    image["zoom"] = 2.2
    item["image"] = image
    assert check_products([item]) == []


def test_schema_product_image_zoom_out_of_range_reports_error() -> None:
    item = _product()
    image = _image()
    image["zoom"] = 9
    item["image"] = image
    _assert_error(check_products([item]), "zoom")
