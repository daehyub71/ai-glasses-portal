"""자료 파일의 칸 규칙 검사 (docs/SCHEMA.md 규칙 표 그대로).

세 검사 함수는 예외를 던지지 않는다. 칸이 없거나 자료형이 틀려도 위반 하나로
기록하고, 위반마다 「{id}: {무엇이 왜}」 형식의 한국어 문자열을 돌려준다.
"""

import datetime
import re
from collections.abc import Callable, Mapping
from decimal import Decimal
from typing import Any, Final

from pipeline.import_cost import estimate
from pipeline.prices import SEARCH_SITES
from pipeline.stores import store_id as store_id_of

CATEGORIES: Final[frozenset[str]] = frozenset({"voice_camera", "display", "reference_xr"})
STATUSES: Final[frozenset[str]] = frozenset({"kr_released", "upcoming", "overseas_only"})
SPEC_KEYS: Final[tuple[str, ...]] = (
    "weight_g",
    "battery",
    "camera",
    "display",
    "assistant",
    "korean_support",
    "prescription",
    "companion",
)
CURRENCIES: Final[frozenset[str]] = frozenset({"KRW", "USD", "CNY", "EUR", "JPY"})
SOURCE_KINDS: Final[frozenset[str]] = frozenset({"official", "press", "blog"})
FEATURES: Final[frozenset[str]] = frozenset(
    {
        "korean_voice_assistant",
        "live_translation",
        "navigation",
        "photo_video",
        "calls_messages",
        "music",
        "companion_app_kr",
    }
)
FEATURE_STATUSES: Final[frozenset[str]] = frozenset({"works", "not", "checking"})
KR_LAUNCH: Final[frozenset[str]] = frozenset({"yes", "no", "unknown"})
OUTLOOK_LABELS: Final[frozenset[str]] = frozenset({"official", "press", "rumor"})
METRO_SIDOS: Final[frozenset[str]] = frozenset({"서울특별시", "경기도", "인천광역시"})

PRODUCT_SUMMARY_MAX: Final = 120
FEATURE_NOTE_MAX: Final = 80
OUTLOOK_SUMMARY_MAX: Final = 200

_ID_PATTERN: Final = re.compile(r"^[a-z0-9-]+$")
_DATE_PATTERN: Final = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_URL_PATTERN: Final = re.compile(r"^https?://\S+")
_MISSING: Final = object()


def is_http_url(value: object) -> bool:
    """값이 http 또는 https 로 시작하는 주소 문자열인지 본다.

    Args:
        value: 검사할 값.

    Returns:
        주소 형식이면 True.
    """
    return isinstance(value, str) and _URL_PATTERN.match(value) is not None


def is_date(value: object) -> bool:
    """값이 실제 달력에 있는 YYYY-MM-DD 날짜 문자열인지 본다.

    Args:
        value: 검사할 값.

    Returns:
        날짜이면 True.
    """
    if not isinstance(value, str) or not _DATE_PATTERN.match(value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _is_id(value: object) -> bool:
    """값이 ASCII 소문자 · 숫자 · 하이픈으로 된 id 문자열인지 본다."""
    return isinstance(value, str) and _ID_PATTERN.match(value) is not None


def _is_nonempty_str(value: object) -> bool:
    """값이 비어 있지 않은 문자열인지 본다."""
    return isinstance(value, str) and value.strip() != ""


def _positive_int(value: object) -> int | None:
    """값이 양의 정수(bool 제외)이면 그 값을, 아니면 None 을 돌려준다."""
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    return None


def _is_number(value: object) -> bool:
    """값이 정수 또는 실수인지 본다 (bool 제외)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _one_of(allowed: frozenset[str]) -> Callable[[object], bool]:
    """허용 값 집합에 든 문자열인지 보는 검사 함수를 만든다.

    unhashable 값(list · dict)도 예외 없이 거른다.
    """

    def check(value: object) -> bool:
        return isinstance(value, str) and value in allowed

    return check


def _nullable(check: Callable[[object], bool]) -> Callable[[object], bool]:
    """None 을 허용하는 검사 함수를 만든다."""

    def wrapped(value: object) -> bool:
        return value is None or check(value)

    return wrapped


def _label(item: object, index: int) -> str:
    """오류 앞에 붙일 레코드 이름을 만든다 (id 가 문자열이면 id, 아니면 순번)."""
    if isinstance(item, dict):
        value = item.get("id")
        if isinstance(value, str) and value:
            return value
    return f"#{index}"


def _take(
    item: dict[str, object],
    key: str,
    label: str,
    errors: list[str],
    check: Callable[[object], bool] | None = None,
    why: str = "형식 오류",
) -> object:
    """칸 값을 꺼내며 칸 유무와 자료형을 검사한다.

    Args:
        item: 레코드.
        key: 칸 이름.
        label: 오류 앞에 붙일 레코드 이름.
        errors: 오류를 쌓을 목록.
        check: 값 검사 함수. None 이면 형식은 보지 않는다.
        why: 검사 실패 시 이유 문구.

    Returns:
        칸 값. 칸이 없으면 None (이때 오류는 이미 기록됐다).
    """
    if key not in item:
        errors.append(f"{label}: {key} 칸이 없다")
        return None
    value = item[key]
    if check is not None and not check(value):
        errors.append(f"{label}: {key} {why}")
    return value


def _source_pairs(value: object, label: str, errors: list[str]) -> list[tuple[str, str]]:
    """sources 목록을 검사하고 (url, kind) 쌍 목록을 돌려준다.

    Args:
        value: sources 칸 값.
        label: 레코드 이름.
        errors: 오류를 쌓을 목록.

    Returns:
        형식이 맞는 출처의 (url, kind) 목록.
    """
    if not isinstance(value, list) or not value:
        errors.append(f"{label}: sources 는 1개 이상인 목록이어야 한다")
        return []
    pairs: list[tuple[str, str]] = []
    for position, source in enumerate(value):
        if not isinstance(source, dict):
            errors.append(f"{label}: sources[{position}] 는 객체여야 한다")
            continue
        url = source.get("url")
        kind = source.get("kind")
        ok = True
        if not is_http_url(url):
            errors.append(f"{label}: sources[{position}].url 형식 오류 (http/https 아님)")
            ok = False
        if not (isinstance(kind, str) and kind in SOURCE_KINDS):
            errors.append(f"{label}: sources[{position}].kind 는 official · press · blog 중 하나")
            ok = False
        if not isinstance(source.get("note"), str):
            errors.append(f"{label}: sources[{position}].note 는 문자열이어야 한다")
        if ok and isinstance(url, str) and isinstance(kind, str):
            pairs.append((url, kind))
    return pairs


def _check_spec_entry(value: object, key: str, label: str, errors: list[str]) -> None:
    """specs 의 한 칸(null 또는 {value, source_url, checked_at})을 검사한다."""
    if value is None:
        return
    if not isinstance(value, dict):
        errors.append(f"{label}: specs.{key} 는 null 또는 객체여야 한다")
        return
    for field in ("value", "source_url", "checked_at"):
        if field not in value:
            errors.append(f"{label}: specs.{key}.{field} 칸이 없다")
    if "value" in value:
        spec_value = value["value"]
        if key == "weight_g":
            if not _is_number(spec_value):
                errors.append(f"{label}: specs.weight_g.value 는 숫자여야 한다")
        elif not (isinstance(spec_value, str) or _is_number(spec_value)):
            errors.append(f"{label}: specs.{key}.value 는 문자열 또는 숫자여야 한다")
    if "source_url" in value and not is_http_url(value["source_url"]):
        errors.append(f"{label}: specs.{key}.source_url 형식 오류 (http/https 아님)")
    if "checked_at" in value and not is_date(value["checked_at"]):
        errors.append(f"{label}: specs.{key}.checked_at 형식 오류 (YYYY-MM-DD 아님)")


def _check_specs(specs: object, label: str, errors: list[str]) -> None:
    """specs 칸이 여덟 칸 고정인지와 각 칸을 검사한다."""
    if not isinstance(specs, dict):
        errors.append(f"{label}: specs 는 객체여야 한다")
        return
    missing = [key for key in SPEC_KEYS if key not in specs]
    if missing:
        errors.append(f"{label}: specs 칸 빠짐 ({', '.join(missing)})")
    extra = [str(key) for key in specs if key not in SPEC_KEYS]
    if extra:
        errors.append(f"{label}: specs 칸 추가됨 ({', '.join(extra)})")
    for key in SPEC_KEYS:
        if key in specs:
            _check_spec_entry(specs[key], key, label, errors)


def _check_prices(
    prices: object,
    status: object,
    official_url: object,
    source_urls: set[str],
    label: str,
    errors: list[str],
) -> None:
    """prices 목록을 검사한다 (가격 · 통화 · 출처 · kr_released 의 KRW 가격)."""
    if not isinstance(prices, list):
        errors.append(f"{label}: prices 는 목록이어야 한다")
        return
    has_krw = False
    for position, price in enumerate(prices):
        where = f"{label}: prices[{position}]"
        if not isinstance(price, dict):
            errors.append(f"{where} 는 객체여야 한다")
            continue
        if not _is_nonempty_str(price.get("model")):
            errors.append(f"{where}.model 은 비어 있지 않은 문자열이어야 한다")
        list_price = _positive_int(price.get("list_price"))
        if list_price is None:
            errors.append(f"{where}.list_price 는 양의 정수여야 한다")
        sale_raw = price.get("sale_price")
        if sale_raw is not None:
            sale_price = _positive_int(sale_raw)
            if sale_price is None:
                errors.append(f"{where}.sale_price 는 null 또는 양의 정수여야 한다")
            elif list_price is not None and sale_price > list_price:
                errors.append(f"{where}.sale_price 가 list_price 보다 크다")
        currency = price.get("currency")
        if not (isinstance(currency, str) and currency in CURRENCIES):
            errors.append(f"{where}.currency 는 허용 통화 중 하나여야 한다")
        elif currency == "KRW":
            has_krw = True
        source_url = price.get("source_url")
        if not is_http_url(source_url):
            errors.append(f"{where}.source_url 형식 오류 (http/https 아님)")
        elif source_url not in source_urls and source_url != official_url:
            errors.append(
                f"{where}.source_url 이 sources 에 없다 (비공식 출처는 sources 에 실어야 함)"
            )
        if not is_date(price.get("checked_at")):
            errors.append(f"{where}.checked_at 형식 오류 (YYYY-MM-DD 아님)")
    if status == "kr_released" and not has_krw:
        errors.append(f"{label}: kr_released 인데 KRW 가격이 없다")


_IMAGE_KEYS: Final[frozenset[str]] = frozenset({"url", "source_url", "checked_at"})


def _check_image(value: object, label: str, errors: list[str]) -> None:
    """제품 사진 칸(null 또는 {url, source_url, checked_at})을 검사한다.

    url · source_url 은 https 주소, checked_at 은 날짜, 그 밖의 칸은 금지.
    zoom(선택)은 여백이 큰 사진을 화면에서 키워 보이는 배율이다.
    """
    if value is None:
        return
    if not isinstance(value, dict):
        errors.append(f"{label}: image 는 null 또는 객체여야 한다")
        return
    for key in sorted(_IMAGE_KEYS - set(value)):
        errors.append(f"{label}: image.{key} 칸이 없다")
    zoom = value.get("zoom")
    if "zoom" in value and not (
        isinstance(zoom, (int, float)) and not isinstance(zoom, bool) and 1 < zoom <= 4
    ):
        errors.append(f"{label}: image.zoom 은 1 초과 4 이하의 수여야 한다")
    for key in sorted(str(k) for k in set(value) - _IMAGE_KEYS - {"zoom"}):
        errors.append(f"{label}: image 에 허용되지 않은 칸 {key}")
    for key in ("url", "source_url"):
        if key in value and not _is_https(value[key]):
            errors.append(f"{label}: image.{key} 형식 오류 (https 아님)")
    if "checked_at" in value and not is_date(value["checked_at"]):
        errors.append(f"{label}: image.checked_at 형식 오류 (YYYY-MM-DD 아님)")


def _product_errors(item: dict[str, object], label: str) -> list[str]:
    """제품 한 건의 칸 규칙을 검사한다 (id 중복 검사는 호출한 쪽이 한다)."""
    errors: list[str] = []
    for key in ("name_ko", "name_en", "maker"):
        _take(item, key, label, errors, _is_nonempty_str, "는 비어 있지 않은 문자열")
    _take(
        item, "official_url", label, errors, _nullable(is_http_url), "는 http/https 주소 또는 null"
    )
    _take(item, "category", label, errors, _one_of(CATEGORIES), "는 허용 값 중 하나")
    status = _take(item, "status", label, errors, _one_of(STATUSES), "는 허용 값 중 하나")
    released = _take(item, "released_kr", label, errors, _nullable(is_date), "는 날짜 또는 null")
    # 출시일을 공식 출처로 확인하지 못한 국내 출시 제품은 null 로 둔다(SCHEMA.md)
    if status != "kr_released" and released is not None:
        errors.append(f"{label}: kr_released 가 아니면 released_kr 은 null 이어야 한다")
    _take(
        item,
        "summary",
        label,
        errors,
        lambda v: isinstance(v, str) and len(v) <= PRODUCT_SUMMARY_MAX,
        f"는 {PRODUCT_SUMMARY_MAX}자 이내 문자열",
    )
    if "specs" in item:
        _check_specs(item["specs"], label, errors)
    else:
        errors.append(f"{label}: specs 칸이 없다")

    sellers = _take(item, "sellers", label, errors, lambda v: isinstance(v, list), "는 목록")
    if isinstance(sellers, list):
        for position, seller in enumerate(sellers):
            if not (
                isinstance(seller, dict)
                and _is_nonempty_str(seller.get("name"))
                and is_http_url(seller.get("url"))
            ):
                errors.append(f"{label}: sellers[{position}] 은 {{name, url}} 형식이어야 한다")
        if status == "kr_released" and not sellers:
            errors.append(f"{label}: kr_released 인데 sellers 가 없다")

    pairs = _source_pairs(item.get("sources"), label, errors)
    if "sources" not in item:
        errors.append(f"{label}: sources 칸이 없다")
    if pairs and not any(kind in ("official", "press") for _, kind in pairs):
        errors.append(f"{label}: sources 에 official 또는 press 출처가 1개 이상 필요하다")
    source_urls = {url for url, _ in pairs}

    _check_prices(
        item.get("prices", []), status, item.get("official_url"), source_urls, label, errors
    )
    if "prices" not in item:
        errors.append(f"{label}: prices 칸이 없다")

    _check_image(_take(item, "image", label, errors, None), label, errors)
    overseas = _take(item, "overseas", label, errors, None)
    if status == "overseas_only" and overseas is None:
        errors.append(f"{label}: overseas_only 인데 overseas 가 없다")
    if isinstance(overseas, dict):
        countries = overseas.get("countries")
        if not (
            isinstance(countries, list)
            and countries
            and all(_is_nonempty_str(c) for c in countries)
        ):
            errors.append(f"{label}: overseas.countries 는 문자열 1개 이상의 목록이어야 한다")
        if not isinstance(overseas.get("note"), str):
            errors.append(f"{label}: overseas.note 는 문자열이어야 한다")
    elif overseas is not None:
        errors.append(f"{label}: overseas 는 null 또는 객체여야 한다")

    _take(item, "checked_at", label, errors, is_date, "형식 오류 (YYYY-MM-DD 아님)")
    return errors


def check_products(items: list[dict[str, object]]) -> list[str]:
    """products.json 레코드들이 SCHEMA.md 규칙을 지키는지 검사한다.

    Args:
        items: 제품 레코드 목록.

    Returns:
        「{id}: {무엇이 왜}」 형식의 오류 목록. 위반이 없으면 빈 목록.
    """
    errors: list[str] = []
    seen: set[str] = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f"#{index}: 객체(dict)가 아니다")
            continue
        label = _label(item, index)
        product_id = item.get("id")
        if not _is_id(product_id):
            errors.append(f"{label}: id 형식 오류 (ASCII 소문자 · 숫자 · 하이픈)")
        elif isinstance(product_id, str):
            if product_id in seen:
                errors.append(f"{label}: id 중복")
            seen.add(product_id)
        errors.extend(_product_errors(item, label))
    return errors


def check_features(items: list[dict[str, object]], product_ids: set[str]) -> list[str]:
    """features_kr.json 레코드들이 SCHEMA.md 규칙을 지키는지 검사한다.

    Args:
        items: 기능 레코드 목록.
        product_ids: products.json 에 있는 제품 id 집합.

    Returns:
        「{id}: {무엇이 왜}」 형식의 오류 목록. 위반이 없으면 빈 목록.
    """
    errors: list[str] = []
    seen: set[tuple[str, str]] = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f"#{index}: 객체(dict)가 아니다")
            continue
        product_id = item.get("product_id")
        feature = item.get("feature")
        label = (
            f"{product_id}/{feature}"
            if isinstance(product_id, str) and isinstance(feature, str)
            else f"#{index}"
        )
        if not (isinstance(product_id, str) and product_id in product_ids):
            errors.append(f"{label}: product_id 가 products 에 없다")
        _take(item, "feature", label, errors, _one_of(FEATURES), "는 허용 값 중 하나")
        if isinstance(product_id, str) and isinstance(feature, str):
            if (product_id, feature) in seen:
                errors.append(f"{label}: (product_id, feature) 중복")
            seen.add((product_id, feature))
        status = _take(
            item, "status", label, errors, _one_of(FEATURE_STATUSES), "는 허용 값 중 하나"
        )
        _take(
            item,
            "note",
            label,
            errors,
            lambda v: isinstance(v, str) and len(v) <= FEATURE_NOTE_MAX,
            f"는 {FEATURE_NOTE_MAX}자 이내 문자열",
        )
        source_url = _take(item, "source_url", label, errors, None)
        if status == "checking":
            if source_url is not None and not is_http_url(source_url):
                errors.append(f"{label}: source_url 형식 오류 (http/https 아님)")
        elif not is_http_url(source_url):
            errors.append(f"{label}: status 가 works/not 이면 source_url(http/https)이 필수")
        _take(item, "checked_at", label, errors, is_date, "형식 오류 (YYYY-MM-DD 아님)")
    return errors


def check_outlook(items: list[dict[str, object]]) -> list[str]:
    """outlook.json 레코드들이 SCHEMA.md 규칙을 지키는지 검사한다.

    Args:
        items: 출시 예정 동향 레코드 목록.

    Returns:
        「{id}: {무엇이 왜}」 형식의 오류 목록. 위반이 없으면 빈 목록.
    """
    errors: list[str] = []
    seen: set[str] = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f"#{index}: 객체(dict)가 아니다")
            continue
        label = _label(item, index)
        outlook_id = item.get("id")
        if not _is_id(outlook_id):
            errors.append(f"{label}: id 형식 오류 (ASCII 소문자 · 숫자 · 하이픈)")
        elif isinstance(outlook_id, str):
            if outlook_id in seen:
                errors.append(f"{label}: id 중복")
            seen.add(outlook_id)
        for key in ("title", "maker", "expected"):
            _take(item, key, label, errors, _is_nonempty_str, "는 비어 있지 않은 문자열")
        _take(item, "kr_launch", label, errors, _one_of(KR_LAUNCH), "는 yes · no · unknown 중 하나")
        label_value = _take(
            item, "label", label, errors, _one_of(OUTLOOK_LABELS), "는 허용 값 중 하나"
        )
        _take(
            item,
            "summary",
            label,
            errors,
            lambda v: isinstance(v, str) and len(v) <= OUTLOOK_SUMMARY_MAX,
            f"는 {OUTLOOK_SUMMARY_MAX}자 이내 문자열",
        )
        pairs = _source_pairs(item.get("sources"), label, errors)
        kinds = {kind for _, kind in pairs}
        if label_value == "official" and "official" not in kinds:
            errors.append(f"{label}: label 이 official 이면 kind official 출처가 1개 이상 필요하다")
        if label_value == "press" and not kinds & {"official", "press"}:
            errors.append(
                f"{label}: label 이 press 이면 official 또는 press 출처가 1개 이상 필요하다"
            )
        _take(item, "checked_at", label, errors, is_date, "형식 오류 (YYYY-MM-DD 아님)")
    return errors


STORE_STATUSES: Final[frozenset[str]] = frozenset(
    {"checking", "purchase_confirmed", "trial_confirmed"}
)
STORE_ORIGINS: Final[frozenset[str]] = frozenset(
    {"chain_list", "report_confirmed", "official_list"}
)
STORE_KEYS: Final[frozenset[str]] = frozenset(
    {
        "id",
        "name",
        "chain",
        "address_road",
        "sido",
        "sgg",
        "geo",
        "products",
        "hours",
        "origin",
        "source_url",
        "checked_at",
    }
)
GEO_KEYS: Final[frozenset[str]] = frozenset({"lat", "lng", "level"})
_ADDRESS_NUMBER_END: Final = re.compile(r"\d+(?:-\d+)?$")
LAT_RANGE: Final[tuple[float, float]] = (36.8, 38.4)
LNG_RANGE: Final[tuple[float, float]] = (126.0, 127.9)


def _check_store_geo(geo: object, label: str, errors: list[str]) -> None:
    """stores 의 geo 칸(null 또는 {lat, lng, level})을 검사한다."""
    if geo is None:
        return
    if not isinstance(geo, dict):
        errors.append(f"{label}: geo 는 null 또는 객체")
        return
    if set(geo) - GEO_KEYS:
        errors.append(f"{label}: geo 에 lat · lng · level 밖의 칸이 있다")
    lat, lng = geo.get("lat"), geo.get("lng")
    if not (_is_number(lat) and _is_number(lng)) or not isinstance(lat, (int, float)):
        errors.append(f"{label}: geo.lat · geo.lng 는 숫자")
        return
    if not isinstance(lng, (int, float)):
        errors.append(f"{label}: geo.lat · geo.lng 는 숫자")
        return
    if not (LAT_RANGE[0] <= lat <= LAT_RANGE[1]):
        errors.append(f"{label}: geo.lat 가 수도권 범위(36.8~38.4) 밖")
    if not (LNG_RANGE[0] <= lng <= LNG_RANGE[1]):
        errors.append(f"{label}: geo.lng 가 수도권 범위(126.0~127.9) 밖")
    if geo.get("level") != "building":
        errors.append(f"{label}: geo.level 은 building 이어야 한다")


def _check_store_products(
    products: object, kr_product_ids: set[str], label: str, errors: list[str]
) -> None:
    """stores 의 products 칸(제품 칸 목록)을 검사한다."""
    if not isinstance(products, list) or not products:
        errors.append(f"{label}: products 는 1개 이상의 목록")
        return
    seen: set[str] = set()
    for entry in products:
        if not isinstance(entry, dict):
            errors.append(f"{label}: products 항목이 객체가 아니다")
            continue
        pid = entry.get("product_id")
        if not (isinstance(pid, str) and pid in kr_product_ids):
            errors.append(f"{label}: product_id {pid!r} 가 kr_released 제품이 아니다")
        elif pid in seen:
            errors.append(f"{label}: product_id {pid} 중복")
        if isinstance(pid, str):
            seen.add(pid)
        status = entry.get("status")
        if status not in STORE_STATUSES:
            errors.append(
                f"{label}/{pid}: status 는 checking · purchase_confirmed · trial_confirmed 중 하나"
            )
        if status != "checking" and not is_http_url(entry.get("evidence_url")):
            errors.append(
                f"{label}/{pid}: status 가 checking 이 아니면 evidence_url(http/https) 필수"
            )
        if not is_date(entry.get("checked_at")):
            errors.append(f"{label}/{pid}: checked_at 형식 오류 (YYYY-MM-DD 아님)")


def check_stores(
    items: list[dict[str, object]],
    kr_product_ids: set[str],
    chains: set[str] | None = None,
) -> list[str]:
    """stores.json 레코드들이 SCHEMA.md 규칙을 지키는지 검사한다.

    Args:
        items: 매장 레코드 목록.
        kr_product_ids: 국내 출시(kr_released) 제품 id 집합.
        chains: 판매처 체인 폴더 이름 집합. 주어지면 chain 은 이 중 하나 또는 report 여야 한다.

    Returns:
        「{id}: {무엇이 왜}」 형식의 오류 목록. 위반이 없으면 빈 목록.
    """
    errors: list[str] = []
    seen: set[str] = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f"#{index}: 객체(dict)가 아니다")
            continue
        label = _label(item, index)
        extra = set(item) - STORE_KEYS
        if extra:
            errors.append(f"{label}: 허용되지 않은 칸 {sorted(extra)} (N8 — 네이버 원본 칸 금지)")
        store_id = item.get("id")
        if not _is_id(store_id):
            errors.append(f"{label}: id 형식 오류 (ASCII 소문자 · 숫자 · 하이픈)")
        elif isinstance(store_id, str):
            if store_id in seen:
                errors.append(f"{label}: id 중복")
            seen.add(store_id)
        name = _take(item, "name", label, errors, _is_nonempty_str, "는 비어 있지 않은 문자열")
        if isinstance(name, str) and ("<" in name or ">" in name):
            errors.append(f"{label}: name 에 < > 가 남아 있다 (HTML 태그)")
        chain = _take(item, "chain", label, errors, _is_id, "는 체인 id 형식")
        if chains is not None and isinstance(chain, str) and chain not in chains | {"report"}:
            errors.append(f"{label}: chain {chain!r} 이 sources 폴더에 없다")
        sido = _take(item, "sido", label, errors, _one_of(METRO_SIDOS), "는 수도권 시도 중 하나")
        address = _take(
            item, "address_road", label, errors, _is_nonempty_str, "는 비어 있지 않은 문자열"
        )
        if isinstance(sido, str) and isinstance(address, str) and not address.startswith(sido):
            errors.append(f"{label}: address_road 가 sido 로 시작하지 않는다")
        if isinstance(address, str) and not _ADDRESS_NUMBER_END.search(address):
            errors.append(f"{label}: address_road 가 건물번호(12 · 12-3)로 끝나지 않는다")
        sgg = _take(item, "sgg", label, errors, _is_nonempty_str, "는 비어 있지 않은 문자열")
        if isinstance(sgg, str) and isinstance(address, str) and sgg not in address:
            errors.append(f"{label}: sgg 가 address_road 에 들어 있지 않다")
        if isinstance(item.get("id"), str) and isinstance(chain, str) and isinstance(address, str):
            if item.get("id") != store_id_of(chain, address):
                errors.append(f"{label}: id 가 store_id(chain, address_road) 와 다르다")
        _check_store_geo(_take(item, "geo", label, errors, None), label, errors)
        _check_store_products(
            _take(item, "products", label, errors, None), kr_product_ids, label, errors
        )
        _take(item, "hours", label, errors, _nullable(_is_nonempty_str), "는 null 또는 글")
        _take(item, "origin", label, errors, _one_of(STORE_ORIGINS), "는 허용 값 중 하나")
        _take(item, "source_url", label, errors, is_http_url, "형식 오류 (http/https 아님)")
        _take(item, "checked_at", label, errors, is_date, "형식 오류 (YYYY-MM-DD 아님)")
    return errors


LIST_KEYS: Final[frozenset[str]] = frozenset(
    {"chain", "name", "address", "product_id", "status", "evidence_url", "checked_at"}
)
LIST_STATUSES: Final[frozenset[str]] = frozenset({"purchase_confirmed", "trial_confirmed"})


def check_store_lists(
    entries: list[dict[str, object]],
    kr_product_ids: set[str],
    chains: set[str],
) -> list[str]:
    """store_lists.json 줄이 SCHEMA.md 규칙을 지키는지 검사한다.

    칸은 정확히 일곱 개여야 하고, 주소는 수도권 시도로 시작해야 한다(번호 정규화는
    apply_lists 가 한다).

    Args:
        entries: store_lists.json 줄 목록.
        kr_product_ids: 국내 출시(kr_released) 제품 id 집합.
        chains: sources/ 폴더 이름 집합.

    Returns:
        「{체인} · {이름}: {무엇이 왜}」 형식의 오류 목록. 위반이 없으면 빈 목록.
    """
    errors: list[str] = []
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            errors.append(f"#{index}: 객체(dict)가 아니다")
            continue
        label = f"{entry.get('chain', '?')} · {entry.get('name', f'#{index}')}"
        extra = set(entry) - LIST_KEYS
        missing = LIST_KEYS - set(entry)
        if extra:
            errors.append(f"{label}: 허용되지 않은 칸 {sorted(extra)}")
        if missing:
            errors.append(f"{label}: 칸이 없다 {sorted(missing)}")
        chain = _take(entry, "chain", label, errors, _is_id, "는 체인 id 형식")
        if isinstance(chain, str) and chain not in chains:
            errors.append(f"{label}: chain {chain!r} 이 sources 폴더에 없다")
        _take(entry, "name", label, errors, _is_nonempty_str, "는 비어 있지 않은 문자열")
        address = _take(
            entry, "address", label, errors, _is_nonempty_str, "는 비어 있지 않은 문자열"
        )
        if isinstance(address, str) and not address.startswith(tuple(METRO_SIDOS)):
            errors.append(f"{label}: address 가 서울특별시 · 경기도 · 인천광역시로 시작하지 않는다")
        product = _take(entry, "product_id", label, errors, None)
        if not (isinstance(product, str) and product in kr_product_ids):
            errors.append(
                f"{label}: product_id {product!r} 가 국내 출시(kr_released) 제품이 아니다"
            )
        _take(entry, "status", label, errors, _one_of(LIST_STATUSES), "는 허용 값 중 하나")
        _take(
            entry,
            "evidence_url",
            label,
            errors,
            lambda v: isinstance(v, str) and v.startswith("https://"),
            "는 https 주소",
        )
        _take(entry, "checked_at", label, errors, is_date, "형식 오류 (YYYY-MM-DD 아님)")
    return errors


def check_store_marks(marks: list[dict[str, object]], stores: list[dict[str, object]]) -> list[str]:
    """store_marks.json 항목이 SCHEMA.md 규칙을 지키고 기존 매장 · 제품을 가리키는지 검사한다.

    Args:
        marks: 확인 표식 항목 목록.
        stores: stores.json 레코드 목록(가리키는 대상 확인용).

    Returns:
        「{store_id}/{product_id}: {무엇이 왜}」 형식의 오류 목록.
    """
    products_by_store: dict[str, set[str]] = {}
    for store in stores:
        sid = store.get("id")
        products = store.get("products")
        if isinstance(sid, str) and isinstance(products, list):
            products_by_store[sid] = {
                str(p.get("product_id")) for p in products if isinstance(p, dict)
            }
    errors: list[str] = []
    for index, mark in enumerate(marks):
        if not isinstance(mark, dict):
            errors.append(f"#{index}: 객체(dict)가 아니다")
            continue
        sid = mark.get("store_id")
        pid = mark.get("product_id")
        label = f"{sid}/{pid}" if isinstance(sid, str) and isinstance(pid, str) else f"#{index}"
        if not (isinstance(sid, str) and sid in products_by_store):
            errors.append(f"{label}: store_id 가 stores 에 없다")
        elif not (isinstance(pid, str) and pid in products_by_store[sid]):
            errors.append(f"{label}: product_id 가 그 매장에 없다")
        status = _take(mark, "status", label, errors, _one_of(STORE_STATUSES), "는 허용 값 중 하나")
        if status != "checking":
            _take(mark, "evidence_url", label, errors, is_http_url, "는 http/https 주소 필수")
        else:
            _take(mark, "evidence_url", label, errors, _nullable(is_http_url), "는 null 또는 주소")
        _take(mark, "checked_at", label, errors, is_date, "형식 오류 (YYYY-MM-DD 아님)")
        _take(mark, "note", label, errors, lambda v: isinstance(v, str), "는 문자열")
    return errors


def check_events(
    items: list[dict[str, object]], product_ids: set[str], store_ids: set[str]
) -> list[str]:
    """events.json 레코드들이 SCHEMA.md 규칙을 지키는지 검사한다.

    Args:
        items: 행사 레코드 목록.
        product_ids: products.json 의 제품 id 집합.
        store_ids: stores.json 의 매장 id 집합.

    Returns:
        「{id}: {무엇이 왜}」 형식의 오류 목록. 위반이 없으면 빈 목록.
    """
    errors: list[str] = []
    seen: set[str] = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f"#{index}: 객체(dict)가 아니다")
            continue
        label = _label(item, index)
        event_id = item.get("id")
        if not _is_id(event_id):
            errors.append(f"{label}: id 형식 오류 (ASCII 소문자 · 숫자 · 하이픈)")
        elif isinstance(event_id, str):
            if event_id in seen:
                errors.append(f"{label}: id 중복")
            seen.add(event_id)
        _take(item, "title", label, errors, _is_nonempty_str, "는 비어 있지 않은 문자열")
        _take(item, "place", label, errors, _is_nonempty_str, "는 비어 있지 않은 문자열")
        _take(item, "address_road", label, errors, _nullable(_is_nonempty_str), "는 null 또는 글")
        store_id = _take(item, "store_id", label, errors, None)
        if store_id is not None and not (isinstance(store_id, str) and store_id in store_ids):
            errors.append(f"{label}: store_id 가 stores 에 없다")
        products = _take(item, "products", label, errors, None)
        if not isinstance(products, list) or not products:
            errors.append(f"{label}: products 는 1개 이상의 목록")
        else:
            for pid in products:
                if not (isinstance(pid, str) and pid in product_ids):
                    errors.append(f"{label}: product_id {pid!r} 가 products 에 없다")
        starts = _take(item, "starts", label, errors, is_date, "형식 오류 (YYYY-MM-DD 아님)")
        ends = _take(item, "ends", label, errors, _nullable(is_date), "는 null 또는 날짜")
        if isinstance(starts, str) and isinstance(ends, str) and is_date(starts) and is_date(ends):
            if starts > ends:
                errors.append(f"{label}: starts 가 ends 보다 늦다")
        _take(item, "source_url", label, errors, is_http_url, "형식 오류 (http/https 아님)")
        _take(item, "checked_at", label, errors, is_date, "형식 오류 (YYYY-MM-DD 아님)")
    return errors


PRICE_HISTORY_KEYS: Final[frozenset[str]] = frozenset(
    {"product_id", "model", "date", "list_price", "currency", "source_url", "note"}
)
OFFLINE_KEYS: Final[frozenset[str]] = frozenset(
    {"store_id", "product_id", "model", "price", "currency", "surveyed_at", "method", "note"}
)
OFFLINE_METHODS: Final[frozenset[str]] = frozenset({"visit", "phone", "official_notice"})
PRICE_LINK_KEYS: Final[frozenset[str]] = frozenset({"product_id", "query", "links", "official"})
OFFICIAL_KEYS: Final[frozenset[str]] = frozenset({"min", "max", "sale_min", "currency"})


def _is_https(value: object) -> bool:
    """값이 https:// 로 시작하는 비어 있지 않은 문자열인지 본다."""
    return isinstance(value, str) and value.startswith("https://") and len(value) > len("https://")


def _unknown_keys(item: dict[str, object], allowed: frozenset[str], label: str) -> list[str]:
    """허용 목록에 없는 칸 이름을 오류로 돌려준다 (없는 칸은 _take 가 따로 본다)."""
    extra = sorted(set(item) - allowed)
    return [f"{label}: 허용되지 않은 칸 {key}" for key in extra]


def _product_ids(products: list[dict[str, object]]) -> set[str]:
    """products 목록에서 제품 id 집합을 만든다."""
    return {str(p.get("id")) for p in products if isinstance(p, dict)}


def check_price_history(
    rows: list[dict[str, object]], products: list[dict[str, object]]
) -> list[str]:
    """price_history.json 행이 SCHEMA.md 규칙(공식 정가 변동 기록)을 지키는지 검사한다.

    Args:
        rows: 가격 변동 행 목록.
        products: products.json 레코드 목록(제품 id 확인용).

    Returns:
        「{product_id}/{model}: {무엇이 왜}」 형식의 오류 목록.
    """
    product_ids = _product_ids(products)
    errors: list[str] = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            errors.append(f"#{index}: 객체(dict)가 아니다")
            continue
        label = f"#{index}"
        if isinstance(row.get("product_id"), str) and isinstance(row.get("model"), str):
            label = f"{row.get('product_id')}/{row.get('model')}"
        errors += _unknown_keys(row, PRICE_HISTORY_KEYS, label)
        pid = row.get("product_id")
        if not (isinstance(pid, str) and pid in product_ids):
            errors.append(f"{label}: product_id 가 products 에 없다")
        _take(row, "model", label, errors, _is_nonempty_str, "는 비어 있지 않은 문자열")
        _take(row, "date", label, errors, is_date, "형식 오류 (YYYY-MM-DD 아님)")
        _take(
            row,
            "list_price",
            label,
            errors,
            lambda v: _positive_int(v) is not None,
            "는 양의 정수여야 한다",
        )
        _take(row, "currency", label, errors, _one_of(CURRENCIES), "는 허용 통화 중 하나여야 한다")
        _take(row, "source_url", label, errors, _is_https, "는 https 주소 필수")
        _take(row, "note", label, errors, lambda v: isinstance(v, str), "는 문자열")
    return errors


def check_offline_prices(
    rows: list[dict[str, object]],
    products: list[dict[str, object]],
    stores: list[dict[str, object]],
) -> list[str]:
    """offline_prices.json 행(매장 현장 가격)이 SCHEMA.md 규칙을 지키는지 검사한다.

    Args:
        rows: 오프라인 가격 행 목록.
        products: products.json 레코드 목록.
        stores: stores.json 레코드 목록 (매장 · 취급 제품 확인용).

    Returns:
        「{store_id}/{product_id}: {무엇이 왜}」 형식의 오류 목록.
    """
    product_ids = _product_ids(products)
    products_by_store: dict[str, set[str]] = {}
    for store in stores:
        sid = store.get("id")
        entries = store.get("products")
        if isinstance(sid, str) and isinstance(entries, list):
            products_by_store[sid] = {
                str(e.get("product_id")) for e in entries if isinstance(e, dict)
            }
    errors: list[str] = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            errors.append(f"#{index}: 객체(dict)가 아니다")
            continue
        sid = row.get("store_id")
        pid = row.get("product_id")
        label = f"{sid}/{pid}" if isinstance(sid, str) and isinstance(pid, str) else f"#{index}"
        errors += _unknown_keys(row, OFFLINE_KEYS, label)
        if not (isinstance(sid, str) and sid in products_by_store):
            errors.append(f"{label}: store_id 가 stores 에 없다")
        elif not (isinstance(pid, str) and pid in products_by_store[sid]):
            errors.append(f"{label}: product_id 가 그 매장에 없다")
        if not (isinstance(pid, str) and pid in product_ids):
            errors.append(f"{label}: product_id 가 products 에 없다")
        _take(row, "model", label, errors, _is_nonempty_str, "는 비어 있지 않은 문자열")
        _take(
            row,
            "price",
            label,
            errors,
            lambda v: _positive_int(v) is not None,
            "는 양의 정수여야 한다",
        )
        _take(row, "currency", label, errors, lambda v: v == "KRW", "는 KRW 여야 한다")
        _take(row, "surveyed_at", label, errors, is_date, "형식 오류 (YYYY-MM-DD 아님)")
        _take(
            row,
            "method",
            label,
            errors,
            _one_of(OFFLINE_METHODS),
            "는 visit · phone · official_notice 중 하나",
        )
        _take(row, "note", label, errors, lambda v: isinstance(v, str), "는 문자열")
    return errors


def check_price_queries(obj: object, products: list[dict[str, object]]) -> list[str]:
    """price_queries.json (제품 id → 검색 질의 덮어쓰기) 이 규칙을 지키는지 검사한다.

    Args:
        obj: 파싱한 최상위 값 (객체여야 한다).
        products: products.json 레코드 목록.

    Returns:
        오류 목록.
    """
    if not isinstance(obj, dict):
        return ["최상위가 객체(dict)가 아니다"]
    product_ids = _product_ids(products)
    errors: list[str] = []
    for key, value in obj.items():
        if key not in product_ids:
            errors.append(f"{key}: products 에 없는 product_id")
        if not _is_nonempty_str(value):
            errors.append(f"{key}: 질의는 비어 있지 않은 문자열이어야 한다")
    return errors


def check_price_links(
    rows: list[dict[str, object]], products: list[dict[str, object]]
) -> list[str]:
    """price_links.json 행(검색 링크 · 공식 가격)이 규칙을 지키는지 검사한다.

    링크 주소는 세 검색 사이트(SEARCH_SITES) 주소로 시작해야 한다.

    Args:
        rows: price_links 행 목록.
        products: products.json 레코드 목록.

    Returns:
        「{product_id}: {무엇이 왜}」 형식의 오류 목록.
    """
    product_ids = _product_ids(products)
    prefixes = {site: prefix for site, _label, prefix in SEARCH_SITES}
    errors: list[str] = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            errors.append(f"#{index}: 객체(dict)가 아니다")
            continue
        label = str(row.get("product_id", f"#{index}"))
        errors += _unknown_keys(row, PRICE_LINK_KEYS, label)
        pid = row.get("product_id")
        if not (isinstance(pid, str) and pid in product_ids):
            errors.append(f"{label}: product_id 가 products 에 없다")
        _take(row, "query", label, errors, _is_nonempty_str, "는 비어 있지 않은 문자열")
        links = row.get("links")
        if not isinstance(links, list):
            errors.append(f"{label}: links 는 목록이어야 한다")
        else:
            seen: set[str] = set()
            for link in links:
                if not isinstance(link, dict):
                    errors.append(f"{label}: links 항목은 객체여야 한다")
                    continue
                site = link.get("site")
                url = link.get("url")
                if not (isinstance(site, str) and site in prefixes):
                    errors.append(f"{label}: links.site 는 세 검색 사이트 중 하나여야 한다")
                    continue
                seen.add(site)
                if not (isinstance(url, str) and url.startswith(prefixes[site])):
                    errors.append(f"{label}: links.url 이 {site} 검색 주소가 아니다")
                if not _is_nonempty_str(link.get("label")):
                    errors.append(f"{label}: links.label 은 비어 있지 않은 문자열이어야 한다")
            if seen != set(prefixes):
                errors.append(f"{label}: links 는 세 사이트 링크를 모두 가져야 한다")
        official = row.get("official")
        if official is not None:
            if not (isinstance(official, dict) and set(official) == OFFICIAL_KEYS):
                errors.append(f"{label}: official 은 null 또는 {{min,max,sale_min,currency}}")
            elif official.get("currency") != "KRW":
                errors.append(f"{label}: official.currency 는 KRW 여야 한다")
    return errors


IMPORT_GRADES: Final[frozenset[str]] = frozenset({"verified", "estimated"})
IMPORT_COST_KEYS: Final[frozenset[str]] = frozenset(
    {
        "product_id",
        "model",
        "price",
        "currency",
        "fx",
        "shipping_assumed",
        "estimates",
        "rule_ids",
        "skipped",
    }
)
IMPORT_ESTIMATE_KEYS: Final[frozenset[str]] = frozenset(
    {"scenario_id", "label", "duty", "vat", "total", "exempt"}
)
IMPORT_SKIP_REASON: Final = "환율 없음"


_RULE_ID_PATTERN: Final = re.compile(r"^[a-z0-9_-]+$")


def _is_rule_id(value: object) -> bool:
    """값이 영문 소문자 · 숫자 · 밑줄 · 하이픈으로 된 규칙 id 문자열인지 본다."""
    return isinstance(value, str) and _RULE_ID_PATTERN.match(value) is not None


def _is_positive_number(value: object) -> bool:
    """값이 0보다 큰 정수 또는 실수(bool 제외)인지 본다."""
    return _is_number(value) and isinstance(value, (int, float)) and value > 0


def _is_rate(value: object) -> bool:
    """값이 0 이상 1 이하의 정수 또는 실수(bool 제외)인지 본다."""
    return _is_number(value) and isinstance(value, (int, float)) and 0 <= value <= 1


def _check_fx_rows(obj: dict[str, object], errors: list[str]) -> None:
    """import_rules.json 의 fx 목록(통화별 원화 환율)을 검사한다.

    Args:
        obj: import_rules.json 최상위 객체.
        errors: 오류를 쌓을 목록.
    """
    rows = obj.get("fx")
    if not isinstance(rows, list):
        errors.append("fx: 목록이어야 한다")
        return
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            errors.append(f"fx #{index}: 객체(dict)가 아니다")
            continue
        label = f"fx {row.get('currency', f'#{index}')}"
        _take(row, "currency", label, errors, _one_of(CURRENCIES), "는 허용 통화 중 하나여야 한다")
        _take(row, "krw", label, errors, _is_positive_number, "는 양의 수여야 한다")
        _take(row, "as_of", label, errors, is_date, "형식 오류 (YYYY-MM-DD 아님)")
        _take(row, "basis", label, errors, _is_nonempty_str, "는 비어 있지 않은 문자열")
        _take(row, "source_url", label, errors, _is_https, "는 https 주소 필수")


def _check_rule_rows(obj: dict[str, object], errors: list[str]) -> None:
    """import_rules.json 의 rules 목록(법 조문 규칙)을 검사한다.

    Args:
        obj: import_rules.json 최상위 객체.
        errors: 오류를 쌓을 목록.
    """
    rows = obj.get("rules")
    if not isinstance(rows, list):
        errors.append("rules: 목록이어야 한다")
        return
    seen: set[str] = set()
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            errors.append(f"rules #{index}: 객체(dict)가 아니다")
            continue
        rule_id = row.get("id")
        label = str(rule_id) if _is_rule_id(rule_id) else f"#{index}"
        if _is_rule_id(rule_id):
            if rule_id in seen:
                errors.append(f"{label}: id 가 중복됐다")
            seen.add(str(rule_id))
        else:
            errors.append(f"{label}: id 형식 오류 (영문 소문자 · 숫자 · 밑줄 · 하이픈)")
        _take(row, "value", label, errors)
        _take(row, "unit", label, errors)
        _take(row, "grade", label, errors, _one_of(IMPORT_GRADES), "는 verified 또는 estimated")
        _take(row, "article", label, errors, _is_nonempty_str, "는 비어 있지 않은 문자열")
        _take(row, "effective", label, errors, is_date, "형식 오류 (YYYY-MM-DD 아님)")
        _take(row, "source_url", label, errors, _is_https, "는 https 주소 필수")
        _take(row, "text", label, errors, _is_nonempty_str, "는 비어 있지 않은 문자열")


def _check_scenario_rows(obj: dict[str, object], errors: list[str]) -> None:
    """import_rules.json 의 duty_scenarios 목록(관세율 경우)을 검사한다.

    Args:
        obj: import_rules.json 최상위 객체.
        errors: 오류를 쌓을 목록.
    """
    rows = obj.get("duty_scenarios")
    if not isinstance(rows, list):
        errors.append("duty_scenarios: 목록이어야 한다")
        return
    seen: set[str] = set()
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            errors.append(f"duty_scenarios #{index}: 객체(dict)가 아니다")
            continue
        scenario_id = row.get("id")
        label = str(scenario_id) if _is_rule_id(scenario_id) else f"#{index}"
        if _is_rule_id(scenario_id):
            if scenario_id in seen:
                errors.append(f"{label}: id 가 중복됐다")
            seen.add(str(scenario_id))
        else:
            errors.append(f"{label}: id 형식 오류 (영문 소문자 · 숫자 · 하이픈)")
        _take(row, "label", label, errors, _is_nonempty_str, "는 비어 있지 않은 문자열")
        _take(row, "rate", label, errors, _is_rate, "는 0 이상 1 이하의 수여야 한다")
        _take(row, "grade", label, errors, _one_of(IMPORT_GRADES), "는 verified 또는 estimated")
        _take(row, "note", label, errors, lambda v: isinstance(v, str), "는 문자열")


def check_import_rules(obj: object) -> list[str]:
    """import_rules.json (환율 · 법 규칙 · 관세율 경우)이 규칙을 지키는지 검사한다.

    Args:
        obj: 파싱한 최상위 값 (객체여야 한다).

    Returns:
        「{id 또는 통화}: {무엇이 왜}」 형식의 오류 목록.
    """
    if not isinstance(obj, dict):
        return ["최상위가 객체(dict)가 아니다"]
    errors: list[str] = []
    _check_fx_rows(obj, errors)
    _check_rule_rows(obj, errors)
    _check_scenario_rows(obj, errors)
    return errors


def _expected_price(product: dict[str, object], model: str, currency: str) -> set[int]:
    """제품의 가격 줄 가운데 같은 모델 · 통화의 기대 가격(할인가 우선, 없으면 정가)을 모은다.

    Args:
        product: products.json 의 제품 레코드.
        model: 가격 줄의 모델 이름.
        currency: 통화 코드.

    Returns:
        기대 가격 정수 집합. 해당 줄이 없으면 빈 집합.
    """
    prices = product.get("prices")
    values: set[int] = set()
    for line in prices if isinstance(prices, list) else []:
        if not isinstance(line, dict):
            continue
        if line.get("model") != model or line.get("currency") != currency:
            continue
        effective = line.get("sale_price")
        if effective is None:
            effective = line.get("list_price")
        if isinstance(effective, int) and not isinstance(effective, bool):
            values.add(effective)
    return values


def _check_estimate_rows(
    row: dict[str, object],
    label: str,
    rules: Mapping[str, Any],
    scenarios: dict[str, dict[str, object]],
    errors: list[str],
) -> None:
    """예상 비용 한 줄의 estimates 를 규칙 객체로 다시 계산해 대조한다.

    Args:
        row: import_costs.json 의 한 줄.
        label: 오류 앞에 붙일 줄 이름.
        rules: import_rules.json 객체.
        scenarios: scenario id → duty_scenarios 항목.
        errors: 오류를 쌓을 목록.
    """
    estimates = row.get("estimates")
    if not isinstance(estimates, list):
        errors.append(f"{label}: estimates 는 목록이어야 한다")
        return
    covered: set[str] = set()
    price = row.get("price")
    currency = row.get("currency")
    if not (_positive_int(price) is not None and isinstance(currency, str)):
        return
    for est in estimates:
        if not isinstance(est, dict):
            errors.append(f"{label}: estimates 항목은 객체여야 한다")
            continue
        errors += _unknown_keys(est, IMPORT_ESTIMATE_KEYS, label)
        sid = est.get("scenario_id")
        if not (isinstance(sid, str) and sid in scenarios):
            errors.append(f"{label}: scenario_id 가 duty_scenarios 에 없다")
            continue
        covered.add(sid)
        scenario = scenarios[sid]
        if est.get("label") != scenario.get("label"):
            errors.append(f"{label}/{sid}: label 이 duty_scenarios 와 다르다")
        try:
            result = estimate(Decimal(str(price)), Decimal(0), currency, rules, scenario)
        except ValueError as exc:
            errors.append(f"{label}/{sid}: 다시 계산할 수 없다 ({exc})")
            continue
        expected = {
            "duty": result.duty,
            "vat": result.vat,
            "total": result.total,
            "exempt": result.exempt,
        }
        for key, value in expected.items():
            if est.get(key) != value:
                errors.append(f"{label}/{sid}: {key} 가 다시 계산한 값 {value} 과 다르다")
    if covered != set(scenarios):
        errors.append(f"{label}: estimates 는 duty_scenarios 를 모두 가져야 한다")


def check_import_costs(
    rows: list[dict[str, object]],
    products: list[dict[str, object]],
    rules: Mapping[str, Any],
) -> list[str]:
    """import_costs.json 행(해외 직구 예상 비용)이 규칙을 지키는지 검사한다.

    금액(duty · vat · total · exempt)은 import_rules.json 으로 다시 계산해 대조한다.

    Args:
        rows: import_costs.json 행 목록.
        products: products.json 레코드 목록.
        rules: import_rules.json 객체.

    Returns:
        「{product_id}/{model}: {무엇이 왜}」 형식의 오류 목록.
    """
    overseas = {
        str(p.get("id")): p
        for p in products
        if isinstance(p, dict) and p.get("status") == "overseas_only"
    }
    rule_ids = {str(r.get("id")) for r in rules.get("rules", []) if isinstance(r, dict)}
    scenarios = {
        str(s.get("id")): s for s in rules.get("duty_scenarios", []) if isinstance(s, dict)
    }
    fx_by_currency = {str(f.get("currency")): f for f in rules.get("fx", []) if isinstance(f, dict)}
    errors: list[str] = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            errors.append(f"#{index}: 객체(dict)가 아니다")
            continue
        label = f"{row.get('product_id')}/{row.get('model')}"
        errors += _unknown_keys(row, IMPORT_COST_KEYS, label)
        pid = row.get("product_id")
        product = overseas.get(pid) if isinstance(pid, str) else None
        if product is None:
            errors.append(f"{label}: product_id 가 overseas_only 제품이 아니다")
        model = row.get("model")
        currency = row.get("currency")
        if not _is_nonempty_str(model):
            errors.append(f"{label}: model 은 비어 있지 않은 문자열이어야 한다")
        if not (isinstance(currency, str) and currency in CURRENCIES):
            errors.append(f"{label}: currency 는 허용 통화 중 하나여야 한다")
            continue
        price = row.get("price")
        if _positive_int(price) is None:
            errors.append(f"{label}: price 는 양의 정수여야 한다")
        elif product is not None and price not in _expected_price(product, str(model), currency):
            errors.append(f"{label}: price 가 products 의 가격과 다르다")
        if row.get("shipping_assumed") != 0:
            errors.append(f"{label}: shipping_assumed 는 0 이어야 한다")
        fx_row = fx_by_currency.get(currency)
        fx = row.get("fx")
        if fx_row is None:
            if row.get("skipped") != IMPORT_SKIP_REASON or row.get("estimates") != []:
                errors.append(f"{label}: 환율이 없으면 skipped 와 빈 estimates 여야 한다")
            continue
        if not (
            isinstance(fx, dict)
            and fx.get("krw") == fx_row.get("krw")
            and fx.get("as_of") == fx_row.get("as_of")
        ):
            errors.append(f"{label}: fx 가 import_rules.json 의 환율과 다르다")
        rule_list = row.get("rule_ids")
        if not isinstance(rule_list, list) or not all(
            isinstance(r, str) and r in rule_ids for r in rule_list
        ):
            errors.append(f"{label}: rule_ids 는 import_rules.json 의 규칙 id 목록이어야 한다")
        _check_estimate_rows(row, label, rules, scenarios, errors)
    return errors
