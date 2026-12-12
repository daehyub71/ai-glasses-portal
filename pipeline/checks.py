"""수집 레코드의 출처 정보(source_url, checked_at)와 자료 디렉토리 전체를 검사하는 함수.

실행: `python -m pipeline.checks data`
"""

import datetime
import json
import pathlib
import re
import sys
from typing import Any, Final, cast
from urllib.parse import urlsplit

from pipeline.news import check_news
from pipeline.schema import (
    check_events,
    check_features,
    check_import_costs,
    check_import_rules,
    check_offline_prices,
    check_outlook,
    check_price_history,
    check_price_links,
    check_price_queries,
    check_products,
    check_store_lists,
    check_store_marks,
    check_stores,
)
from pipeline.trends import check_trend_queries, check_trends
from pipeline.videos import check_videos

_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_QUERY_FILES: Final[tuple[str, str, str]] = (
    "news_queries.json",
    "video_queries.json",
    "lead_queries.json",
)


def _is_http_url(value: object) -> bool:
    """값이 http 또는 https 로 시작하는 비어 있지 않은 문자열인지 본다.

    Args:
        value: 검사할 값.

    Returns:
        조건을 만족하면 True.
    """
    return isinstance(value, str) and value.startswith(("http://", "https://"))


def _is_date_string(value: object) -> bool:
    """값이 실제 존재하는 YYYY-MM-DD 날짜 문자열인지 본다.

    Args:
        value: 검사할 값.

    Returns:
        조건을 만족하면 True.
    """
    if not isinstance(value, str) or not _DATE_PATTERN.match(value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def require_sources(records: list[dict[str, object]]) -> list[str]:
    """각 레코드에 출처 URL과 확인 날짜가 있는지 검사한다.

    검사 기준은 다음과 같다.
        - source_url: http 또는 https 로 시작하는 비어 있지 않은 문자열
        - checked_at: YYYY-MM-DD 형식의 실제 날짜 문자열

    Args:
        records: 검사할 레코드 목록. 각 레코드는 id 키를 가질 수 있다.

    Returns:
        발견된 오류 문자열 목록. 모두 통과하면 빈 목록.
    """
    errors: list[str] = []
    for record in records:
        record_id = str(record.get("id", "?"))
        if "source_url" not in record:
            errors.append(f"{record_id}: source_url 없음")
        elif not _is_http_url(record["source_url"]):
            errors.append(f"{record_id}: source_url 형식 오류 (http/https 아님)")
        if not _is_date_string(record.get("checked_at")):
            errors.append(f"{record_id}: checked_at 형식 오류 (YYYY-MM-DD 아님)")
    return errors


_DATA_FILES: Final[tuple[str, str, str]] = ("products.json", "features_kr.json", "outlook.json")
_STORE_FILES: Final[tuple[str, str, str]] = ("stores.json", "store_marks.json", "events.json")
_IMPORT_FILES: Final[tuple[str, str]] = ("import_rules.json", "import_costs.json")
_PRICE_FILES: Final[tuple[str, str, str, str]] = (
    "price_history.json",
    "offline_prices.json",
    "price_queries.json",
    "price_links.json",
)
# 자동 수집 가격의 칸 이름 — 어디에도 있으면 안 된다 (결정 D4).
# 칸 이름은 소문자로 바꾸고 _ · - 를 뺀 뒤 비교한다(Lowest_Price · lowestPrice 도 같은 칸).
_BANNED_KEYS: Final[frozenset[str]] = frozenset(
    {
        "lowestprice",
        "minprice",
        "mallcount",
        "malls",
        "pcode",
        "collectedat",
        "overseasprice",
        "danawaprice",
        "enuriprice",
        "pricelow",
    }
)
# 출처 주소 칸 이름(정규화 후) — 이 칸의 값이 가격 비교 사이트면 오류
_URL_KEYS: Final[frozenset[str]] = frozenset(
    {"sourceurl", "url", "evidenceurl", "basisurl", "officialurl"}
)
# 가격 비교 사이트 도메인 — 출처 URL 로 쓰면 안 된다 (쿠팡은 판매처라 허용)
_BANNED_HOSTS: Final[tuple[str, ...]] = ("danawa.com", "enuri.com", "shopping.naver.com")


def _source_chains(path: pathlib.Path) -> set[str]:
    """자료 디렉토리의 상위(저장소 루트)/sources 아래 체인 폴더 이름 집합을 돌려준다."""
    sources = path.parent / "sources"
    if not sources.is_dir():
        return set()
    return {p.name for p in sources.iterdir() if (p / "source.json").is_file()}


def _check_store_files(
    path: pathlib.Path, products: list[dict[str, object]] | None
) -> tuple[list[str], dict[str, int]]:
    """매장 · 확인 표식 · 행사 파일을 검사한다. 파일이 없으면 건너뛴다.

    Args:
        path: 자료 디렉토리.
        products: 읽은 products.json 레코드(없으면 None).

    Returns:
        (파일 이름이 앞에 붙은 오류 목록, 있었던 파일의 레코드 수).
    """
    stores_name, marks_name, events_name = _STORE_FILES
    kr_ids: set[str] = set()
    product_ids: set[str] = set()
    for item in products or []:
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            product_ids.add(str(item.get("id")))
            if item.get("status") == "kr_released":
                kr_ids.add(str(item.get("id")))

    errors: list[str] = []
    counts: dict[str, int] = {}
    stores: list[dict[str, object]] = []
    store_ids: set[str] = set()
    if (path / stores_name).is_file():
        loaded, file_errors = _load_array(path / stores_name, stores_name)
        errors += file_errors
        if loaded is not None:
            stores = loaded
            counts["stores"] = len(stores)
            store_ids = {str(s.get("id")) for s in stores if isinstance(s, dict)}
            chains = _source_chains(path)
            errors += [f"{stores_name}: {e}" for e in check_stores(stores, kr_ids, chains or None)]
    lists_name = "store_lists.json"
    if (path / lists_name).is_file():
        lists, file_errors = _load_array(path / lists_name, lists_name)
        errors += file_errors
        if lists is not None:
            counts["lists"] = len(lists)
            chains = _source_chains(path)
            errors += [f"{lists_name}: {e}" for e in check_store_lists(lists, kr_ids, chains)]
    if (path / marks_name).is_file():
        marks, file_errors = _load_array(path / marks_name, marks_name)
        errors += file_errors
        if marks is not None:
            counts["marks"] = len(marks)
            errors += [f"{marks_name}: {e}" for e in check_store_marks(marks, stores)]
    if (path / events_name).is_file():
        events, file_errors = _load_array(path / events_name, events_name)
        errors += file_errors
        if events is not None:
            counts["events"] = len(events)
            errors += [f"{events_name}: {e}" for e in check_events(events, product_ids, store_ids)]
    return errors, counts


def check_product_aliases(obj: object, products: list[dict[str, object]]) -> list[str]:
    """별칭 파일(product_aliases.json)의 모양과 제품 대응을 검사한다.

    Args:
        obj: 읽은 JSON 값.
        products: products.json 레코드.

    Returns:
        오류 문구 목록. 비어 있으면 통과.
    """
    if not isinstance(obj, dict):
        return ["객체여야 한다"]
    errors: list[str] = []
    topic = obj.get("topic")
    if not isinstance(topic, list) or not topic:
        errors.append("topic 은 비어 있지 않은 목록이어야 한다")
    elif not all(isinstance(w, str) and w.strip() for w in topic):
        errors.append("topic 에 빈 낱말 또는 문자열이 아닌 값이 있다")
    companies = obj.get("companies")
    if not isinstance(companies, list) or not all(
        isinstance(w, str) and w.strip() for w in companies
    ):
        errors.append("companies 는 빈 문자열이 없는 목록이어야 한다")
    rules = obj.get("products")
    if not isinstance(rules, dict):
        return errors + ["products 는 객체여야 한다"]
    product_ids = {str(p.get("id")) for p in products if isinstance(p, dict)}
    for pid, rule in rules.items():
        if pid not in product_ids:
            errors.append(f"{pid}: products.json 에 없는 제품 id")
        if not isinstance(rule, dict):
            errors.append(f"{pid}: 규칙은 객체여야 한다")
            continue
        groups = rule.get("groups")
        if not isinstance(groups, list) or not groups:
            errors.append(f"{pid}: groups 는 비어 있지 않은 목록이어야 한다")
        else:
            errors += _group_errors(pid, "groups", groups)
        if "loose_groups" in rule:
            errors += _group_errors(pid, "loose_groups", rule["loose_groups"])
        exclude = rule.get("exclude")
        if not isinstance(exclude, list) or not all(
            isinstance(w, str) and w.strip() for w in exclude
        ):
            errors.append(f"{pid}: exclude 는 빈 문자열이 없는 목록이어야 한다")
    return errors


def _group_errors(pid: str, name: str, groups: object) -> list[str]:
    """groups · loose_groups 의 모양을 본다(묶음은 비지 않은 문자열 목록)."""
    if not isinstance(groups, list):
        return [f"{pid}: {name} 는 목록이어야 한다"]
    for group in groups:
        if (
            not isinstance(group, list)
            or not group
            or not all(isinstance(w, str) and w.strip() for w in group)
        ):
            return [f"{pid}: {name} 의 묶음은 비지 않은 문자열 목록이어야 한다"]
    return []


def check_query_file(obj: object) -> list[str]:
    """검색 질의 파일을 검사한다. 목록이거나 묶음(객체 → 목록)이다. 빈 값 · 중복 금지.

    Args:
        obj: 읽은 JSON 값.

    Returns:
        오류 문구 목록. 비어 있으면 통과.
    """
    if isinstance(obj, list):
        groups: dict[str, object] = {"(목록)": obj}
    elif isinstance(obj, dict):
        groups = dict(obj)
    else:
        return ["목록 또는 묶음(객체)이어야 한다"]
    errors: list[str] = []
    seen: set[str] = set()
    for name, values in groups.items():
        if not isinstance(values, list) or not values:
            errors.append(f"{name}: 비어 있지 않은 질의 목록이어야 한다")
            continue
        for value in values:
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{name}: 빈 질의 또는 문자열이 아닌 값")
                continue
            key = " ".join(value.split())
            if key in seen:
                errors.append(f"{name}: 질의 중복 {value}")
            seen.add(key)
    return errors


def _check_extra_files(
    path: pathlib.Path, products: list[dict[str, object]] | None
) -> tuple[list[str], dict[str, int]]:
    """뉴스 · 영상 · 별칭 · 질의 파일을 검사한다. 파일이 없으면 건너뛴다.

    Args:
        path: 자료 디렉토리.
        products: 읽은 products.json 레코드(없으면 None).

    Returns:
        (파일 이름이 앞에 붙은 오류 목록, 있었던 파일의 레코드 수).
    """
    product_list = products or []
    errors: list[str] = []
    counts: dict[str, int] = {}
    news_name = "news.json"
    if (path / news_name).is_file():
        rows, file_errors = _load_array(path / news_name, news_name)
        errors += file_errors
        if rows is not None:
            counts["news"] = len(rows)
            errors += [f"{news_name}: {e}" for e in check_news(rows, product_list)]
    videos_name = "videos.json"
    if (path / videos_name).is_file():
        rows, file_errors = _load_array(path / videos_name, videos_name)
        errors += file_errors
        if rows is not None:
            counts["videos"] = len(rows)
            errors += [f"{videos_name}: {e}" for e in check_videos(rows, product_list)]
    aliases_name = "product_aliases.json"
    if (path / aliases_name).is_file():
        raw_aliases = _read_json_quiet(path / aliases_name)
        if raw_aliases is None:
            errors.append(f"{aliases_name}: JSON 파싱 오류 또는 읽기 오류")
        else:
            errors += [
                f"{aliases_name}: {e}" for e in check_product_aliases(raw_aliases, product_list)
            ]
    for name in _QUERY_FILES:
        if (path / name).is_file():
            raw_queries = _read_json_quiet(path / name)
            if raw_queries is None:
                errors.append(f"{name}: JSON 파싱 오류 또는 읽기 오류")
            else:
                errors += [f"{name}: {e}" for e in check_query_file(raw_queries)]
    product_id_list = [str(p.get("id")) for p in product_list if isinstance(p, dict)]
    trend_queries_name = "trend_queries.json"
    if (path / trend_queries_name).is_file():
        raw_trend_queries = _read_json_quiet(path / trend_queries_name)
        if raw_trend_queries is None:
            errors.append(f"{trend_queries_name}: JSON 파싱 오류 또는 읽기 오류")
        else:
            found_tq = check_trend_queries(raw_trend_queries, product_id_list)
            errors += [f"{trend_queries_name}: {e}" for e in found_tq]
    trends_name = "trends.json"
    if (path / trends_name).is_file():
        raw_trends = _read_json_quiet(path / trends_name)
        if raw_trends is None:
            errors.append(f"{trends_name}: JSON 파싱 오류 또는 읽기 오류")
        else:
            found_trends = check_trends(raw_trends, set(product_id_list))
            errors += [f"{trends_name}: {e}" for e in found_trends]
    return errors, counts


def _read_json_quiet(path: pathlib.Path) -> object:
    """JSON 파일을 조용히 읽는다. 없음 · 읽기 · 파싱 실패는 None 을 돌려준다.

    오류 보고는 다른 검사가 맡는다.

    Args:
        path: 읽을 파일 경로.

    Returns:
        파싱한 값 또는 None.
    """
    try:
        data: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return data


def _norm_key(key: object) -> str:
    """칸 이름을 비교용으로 바꾼다(소문자, _ · - 제거).

    Args:
        key: 칸 이름.

    Returns:
        정규화한 칸 이름.
    """
    return str(key).lower().replace("_", "").replace("-", "")


def _walk_banned_keys(node: object, found: set[str]) -> None:
    """중첩 객체 · 배열을 돌며 자동 수집 가격 칸 이름을 모은다.

    Args:
        node: 검사할 값.
        found: 찾은 칸 이름을 모을 집합.
    """
    if isinstance(node, dict):
        for key, value in node.items():
            if _norm_key(key) in _BANNED_KEYS:
                found.add(str(key))
            _walk_banned_keys(value, found)
    elif isinstance(node, list):
        for item in node:
            _walk_banned_keys(item, found)


def _walk_url_values(node: object, out: list[tuple[str, object]]) -> None:
    """중첩 객체 · 배열을 돌며 출처 주소 칸(_URL_KEYS)의 값을 모은다.

    Args:
        node: 검사할 값.
        out: (칸 이름, 값) 을 모을 목록.
    """
    if isinstance(node, dict):
        for key, value in node.items():
            if _norm_key(key) in _URL_KEYS:
                out.append((str(key), value))
            _walk_url_values(value, out)
    elif isinstance(node, list):
        for item in node:
            _walk_url_values(item, out)


def _is_comparison_host(url: object) -> bool:
    """주소의 도메인이 가격 비교 사이트(_BANNED_HOSTS)이거나 그 하위인지 본다.

    Args:
        url: 검사할 값.

    Returns:
        가격 비교 사이트 주소이면 True.
    """
    if not isinstance(url, str):
        return False
    host = (urlsplit(url).hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in _BANNED_HOSTS)


def check_no_collected_prices(data_dir: pathlib.Path) -> list[str]:
    """자동 수집 가격이 저장소 자료에 없는지 검사한다 (결정 D4, AC3).

    - data/*.json 어디에도 금지 칸(_BANNED_KEYS, 정규화 비교)이 없어야 한다 (중첩 포함).
    - data/*.json 의 모든 출처 주소 칸(_URL_KEYS)이 가격 비교 사이트 도메인이면 오류.
      price_links.json 의 url 은 링크뿐이라 예외다.

    Args:
        data_dir: 자료 디렉토리.

    Returns:
        「{파일}: {무엇이 왜}」 형식의 오류 목록.
    """
    errors: list[str] = []
    for path in sorted(data_dir.glob("*.json")):
        data = _read_json_quiet(path)
        if data is None:
            continue
        found: set[str] = set()
        _walk_banned_keys(data, found)
        errors += [
            f"{path.name}: 자동 수집 가격 칸 {key} 은 저장소에 둘 수 없다" for key in sorted(found)
        ]
        if path.name == "price_links.json":
            continue
        urls: list[tuple[str, object]] = []
        _walk_url_values(data, urls)
        for key, url in urls:
            if _is_comparison_host(url):
                host = urlsplit(str(url)).hostname
                errors.append(
                    f"{path.name}: {key} 이 가격 비교 사이트다 ({host}, 자동 수집 가격 금지)"
                )
    return errors


def _check_price_files(
    path: pathlib.Path, products: list[dict[str, object]] | None
) -> tuple[list[str], dict[str, int]]:
    """가격 파일 네 개를 검사한다. 파일이 없으면 건너뛴다.

    Args:
        path: 자료 디렉토리.
        products: 읽은 products.json 레코드(없으면 None).

    Returns:
        (파일 이름이 앞에 붙은 오류 목록, 있었던 파일의 레코드 수).
    """
    history_name, offline_name, queries_name, links_name = _PRICE_FILES
    product_list = products or []
    stores_raw = _read_json_quiet(path / "stores.json")
    stores = [s for s in stores_raw if isinstance(s, dict)] if isinstance(stores_raw, list) else []
    errors: list[str] = []
    counts: dict[str, int] = {}
    if (path / history_name).is_file():
        rows, file_errors = _load_array(path / history_name, history_name)
        errors += file_errors
        if rows is not None:
            counts["history"] = len(rows)
            errors += [f"{history_name}: {e}" for e in check_price_history(rows, product_list)]
    if (path / offline_name).is_file():
        rows, file_errors = _load_array(path / offline_name, offline_name)
        errors += file_errors
        if rows is not None:
            counts["offline"] = len(rows)
            found_offline = check_offline_prices(rows, product_list, stores)
            errors += [f"{offline_name}: {e}" for e in found_offline]
    if (path / queries_name).is_file():
        queries_raw: object = _read_json_quiet(path / queries_name)
        if queries_raw is None:
            errors.append(f"{queries_name}: JSON 파싱 오류 또는 읽기 오류")
        else:
            found_queries = check_price_queries(queries_raw, product_list)
            errors += [f"{queries_name}: {e}" for e in found_queries]
    if (path / links_name).is_file():
        rows, file_errors = _load_array(path / links_name, links_name)
        errors += file_errors
        if rows is not None:
            counts["links"] = len(rows)
            errors += [f"{links_name}: {e}" for e in check_price_links(rows, product_list)]
    return errors, counts


def _check_import_files(
    path: pathlib.Path, products: list[dict[str, object]] | None
) -> tuple[list[str], dict[str, int]]:
    """해외 직구 규칙(import_rules.json)과 예상 비용(import_costs.json)을 검사한다. 없으면 건너뛴다.

    예상 비용은 규칙 객체로 금액을 다시 계산해 대조한다.

    Args:
        path: 자료 디렉토리.
        products: 읽은 products.json 레코드(없으면 None).

    Returns:
        (파일 이름이 앞에 붙은 오류 목록, 있었던 파일의 레코드 수).
    """
    rules_name, costs_name = _IMPORT_FILES
    errors: list[str] = []
    counts: dict[str, int] = {}
    rules: dict[str, Any] | None = None
    if (path / rules_name).is_file():
        raw_rules = _read_json_quiet(path / rules_name)
        if raw_rules is None:
            errors.append(f"{rules_name}: JSON 파싱 오류 또는 읽기 오류")
        else:
            errors += [f"{rules_name}: {e}" for e in check_import_rules(raw_rules)]
            if isinstance(raw_rules, dict):
                rules = cast(dict[str, Any], raw_rules)
                counts["import_rules"] = len(rules.get("rules", []))
    if (path / costs_name).is_file():
        rows, file_errors = _load_array(path / costs_name, costs_name)
        errors += file_errors
        if rows is not None:
            counts["import_costs"] = len(rows)
            if rules is None:
                errors.append(f"{costs_name}: {rules_name} 을 읽을 수 없어 다시 계산할 수 없다")
            else:
                found = check_import_costs(rows, products or [], rules)
                errors += [f"{costs_name}: {e}" for e in found]
    return errors, counts


def _load_array(path: pathlib.Path, name: str) -> tuple[list[dict[str, object]] | None, list[str]]:
    """JSON 배열 파일을 읽는다. 없음 · 읽기 실패 · 파싱 실패 · 배열 아님을 오류로 돌려준다.

    Args:
        path: 읽을 파일 경로.
        name: 오류 앞에 붙일 파일 이름.

    Returns:
        (읽은 배열 또는 None, 파일 수준 오류 목록).
    """
    if not path.is_file():
        return None, [f"{name}: 없음"]
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return None, [f"{name}: 읽기 오류 ({exc})"]
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, [f"{name}: JSON 파싱 오류 (줄 {exc.lineno})"]
    if not isinstance(data, list):
        return None, [f"{name}: 최상위가 배열(list)이 아니다"]
    return cast(list[dict[str, object]], data), []


def _run_data_checks(path: pathlib.Path) -> tuple[list[str], dict[str, int]]:
    """자료 디렉토리의 세 파일을 읽어 칸 규칙을 검사한다.

    products.json 을 읽지 못하면 제품 id 집합이 비어 features_kr.json 의 모든 제품 참조가
    오류로 나온다. 제품 파일 오류가 먼저 보이므로 그대로 둔다.

    Args:
        path: 자료 디렉토리.

    Returns:
        (파일 이름이 앞에 붙은 오류 목록, 파일별 레코드 수).
    """
    products_name, features_name, outlook_name = _DATA_FILES
    products, errors = _load_array(path / products_name, products_name)
    features, feature_file_errors = _load_array(path / features_name, features_name)
    outlook, outlook_file_errors = _load_array(path / outlook_name, outlook_name)
    errors = errors + feature_file_errors + outlook_file_errors

    counts = {
        "products": len(products) if products is not None else 0,
        "features": len(features) if features is not None else 0,
        "outlook": len(outlook) if outlook is not None else 0,
    }
    if products is not None:
        product_ids: set[str] = set()
        for item in products:
            if isinstance(item, dict) and isinstance(item.get("id"), str):
                product_ids.add(str(item.get("id")))
        errors += [f"{products_name}: {e}" for e in check_products(products)]
        if features is not None:
            errors += [f"{features_name}: {e}" for e in check_features(features, product_ids)]
    elif features is not None:
        # 제품 목록을 못 읽었으므로 모든 product_id 가 「products 에 없다」로 나온다 (사실이다)
        errors += [f"{features_name}: {e}" for e in check_features(features, set())]
    if outlook is not None:
        errors += [f"{outlook_name}: {e}" for e in check_outlook(outlook)]
    store_errors, store_counts = _check_store_files(path, products)
    price_errors, price_counts = _check_price_files(path, products)
    import_errors, import_counts = _check_import_files(path, products)
    extra_errors, extra_counts = _check_extra_files(path, products)
    banned = check_no_collected_prices(path)
    all_errors = errors + store_errors + price_errors + import_errors + extra_errors + banned
    return all_errors, {
        **counts,
        **store_counts,
        **price_counts,
        **import_counts,
        **extra_counts,
    }


def check_data_dir(path: pathlib.Path) -> list[str]:
    """자료 디렉토리(products · features_kr · outlook)를 SCHEMA.md 규칙으로 검사한다.

    Args:
        path: 자료 디렉토리 경로.

    Returns:
        「{파일}: {id}: {무엇이 왜}」 형식의 오류 목록. 위반이 없으면 빈 목록.
    """
    errors, _ = _run_data_checks(path)
    return errors


def main(argv: list[str] | None = None) -> int:
    """명령줄에서 자료 디렉토리를 검사한다.

    Args:
        argv: 인자 목록. None 이면 sys.argv[1:] 를 쓴다. 인자는 자료 디렉토리 하나.

    Returns:
        오류가 없으면 0, 오류가 있으면 1, 사용법이 틀리면 2.
    """
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("사용법: python -m pipeline.checks <자료 디렉토리>", file=sys.stderr)
        return 2
    errors, counts = _run_data_checks(pathlib.Path(args[0]))
    if errors:
        for line in errors:
            print(line)
        return 1
    line = (
        f"OK products {counts['products']} · features {counts['features']} "
        f"· outlook {counts['outlook']}"
    )
    for key in (
        "stores",
        "marks",
        "events",
        "history",
        "offline",
        "links",
        "import_costs",
        "news",
        "videos",
    ):
        if key in counts:
            line += f" · {key} {counts[key]}"
    print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
