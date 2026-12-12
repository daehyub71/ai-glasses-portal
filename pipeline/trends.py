"""검색어 트렌드 순수 함수 — 묶음 나누기 · 척도 맞추기 · 파일 모양 검사.

기준(anchor) 계열을 모든 묶음에 넣어 묶음끼리 같은 척도로 맞춘다.
"""

from __future__ import annotations

import datetime
import re
from collections.abc import Iterable
from typing import Any, Final
from urllib.parse import urlsplit

ANCHOR_ID: Final[str] = "_topic"
MAX_BATCH: Final[int] = 4
MAX_KEYWORDS: Final[int] = 20
SOURCE: Final[str] = "네이버 검색어 트렌드 (NAVER API HUB)"
SOURCE_URL: Final[str] = "https://datalab.naver.com/keyword/trendSearch.naver"
NOTE: Final[str] = "기간 안 최댓값을 100으로 둔 상대 지수. 실제 검색 횟수가 아니다."
_DATE_PATTERN: Final[re.Pattern[str]] = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_REQUIRED_KEYS: Final[tuple[str, ...]] = (
    "source",
    "source_url",
    "checked",
    "unit",
    "start",
    "end",
    "note",
    "series",
)


def _is_date(value: object) -> bool:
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


def _is_http_url(value: object) -> bool:
    """값이 http 또는 https 로 시작하는 문자열이고 도메인이 있는지 본다.

    Args:
        value: 검사할 값.

    Returns:
        조건을 만족하면 True.
    """
    return (
        isinstance(value, str)
        and value.startswith(("http://", "https://"))
        and bool(urlsplit(value).hostname)
    )


def _is_keyword_list(value: object) -> bool:
    """검색어 목록(1~20개, 빈 문자열 없음)인지 본다.

    Args:
        value: 검사할 값.

    Returns:
        조건을 만족하면 True.
    """
    return (
        isinstance(value, list)
        and 1 <= len(value) <= MAX_KEYWORDS
        and all(isinstance(w, str) and w.strip() for w in value)
    )


def make_batches(queries: dict[str, Any], size: int = MAX_BATCH) -> list[list[dict[str, Any]]]:
    """제품 그룹을 size 개씩 나누고, 각 묶음 맨 앞에 기준(anchor) 그룹을 넣는다.

    Args:
        queries: `{"anchor": {...}, "groups": [...]}` 형식의 검색어 자료.
        size: 한 묶음의 제품 그룹 수(1~4). 기준 그룹을 더해 최대 5개 그룹이 된다.

    Returns:
        묶음 목록. 각 묶음은 `{"groupName","keywords"}` 목록이다.

    Raises:
        ValueError: size 가 1~4 범위 밖일 때.
    """
    if not 1 <= size <= MAX_BATCH:
        raise ValueError(f"묶음 크기는 1~{MAX_BATCH} 이어야 한다 (입력 {size})")
    anchor = queries["anchor"]
    anchor_group = {"groupName": str(anchor["id"]), "keywords": list(anchor["keywords"])}
    groups = [
        {"groupName": str(g["id"]), "keywords": list(g["keywords"])} for g in queries["groups"]
    ]
    batches: list[list[dict[str, Any]]] = []
    for start in range(0, len(groups), size):
        batches.append([dict(anchor_group), *groups[start : start + size]])
    return batches


def merge_batches(
    responses: list[dict[str, Any]], anchor_id: str
) -> dict[str, list[dict[str, Any]]]:
    """묶음 응답들을 기준(anchor) 계열로 같은 척도에 맞춘 뒤 합친다.

    묶음마다 기준 계열 ratio 합을 구해 첫 묶음 합 / 그 묶음 합을 곱한다. 합은 **모든 묶음의 기준
    계열에 공통으로 있는 period 만** 더한다(묶음마다 빠진 주가 달라 배율이 틀어지는 것을 막는다).
    그다음 기준을 포함한 전체 최댓값이 100이 되도록 다시 맞추고 소수 넷째 자리로 반올림한다.
    기준은 첫 묶음 값만 쓴다.

    Args:
        responses: 묶음 순서대로의 응답 객체 목록.
        anchor_id: 기준 계열의 id.

    Returns:
        `{id: [{"period","ratio"}...]}`. period 는 오름차순.

    Raises:
        ValueError: 기준 계열의 공통 구간이 없거나, 공통 구간 합이 0 인 묶음이 있을 때.
    """
    if not responses:
        return {}
    batch_series: list[dict[str, dict[str, float]]] = []
    for resp in responses:
        series_map: dict[str, dict[str, float]] = {}
        for item in resp.get("results", []):
            points = {str(d["period"]): float(d["ratio"]) for d in item.get("data", [])}
            series_map[str(item["title"])] = points
        batch_series.append(series_map)

    anchor_periods = [set(smap.get(anchor_id, {})) for smap in batch_series]
    common = set(anchor_periods[0]).intersection(*anchor_periods[1:])
    if not common:
        raise ValueError("묶음들의 기준 계열에 공통 구간이 없어 척도를 맞출 수 없다")
    sums = [sum(smap.get(anchor_id, {}).get(p, 0.0) for p in common) for smap in batch_series]
    for idx, total in enumerate(sums):
        if total == 0:
            raise ValueError(f"묶음 {idx + 1}의 공통 구간 기준 합이 0 이라 척도를 맞출 수 없다")

    scaled: dict[str, dict[str, float]] = {}
    base = sums[0]
    for idx, smap in enumerate(batch_series):
        factor = base / sums[idx]
        for title, points in smap.items():
            if title == anchor_id and idx > 0:
                continue
            target = scaled.setdefault(title, {})
            for period, ratio in points.items():
                target[period] = ratio * factor

    peak = max((v for pts in scaled.values() for v in pts.values()), default=0.0)
    merged: dict[str, list[dict[str, Any]]] = {}
    for title, pts in scaled.items():
        merged[title] = [
            {"period": period, "ratio": round(value / peak * 100, 4) if peak > 0 else 0.0}
            for period, value in sorted(pts.items())
        ]
    return merged


def _is_partial_last_period(periods: list[str], end: str | None) -> bool:
    """마지막 주(주 시작일 + 6일)가 끝 날짜를 넘는지 본다.

    Args:
        periods: 모든 계열의 period 목록(YYYY-MM-DD).
        end: 끝 날짜(YYYY-MM-DD) 또는 None.

    Returns:
        마지막 주가 끝 날짜 뒤까지 걸치면 True. 점이 없거나 끝 날짜가 없으면 False.
    """
    if not periods or end is None:
        return False
    last = datetime.date.fromisoformat(max(periods))
    return last + datetime.timedelta(days=6) > datetime.date.fromisoformat(end)


def _entry(
    gid: str,
    name: str,
    keywords: list[str],
    points: list[dict[str, Any]],
    anchor_count: int,
) -> dict[str, Any]:
    """계열 하나의 `trends.json` 항목을 만든다. 점이 기준의 절반 미만이면 sparse 다.

    Args:
        gid: 계열 id.
        name: 계열 이름.
        keywords: 검색어 목록.
        points: `{"period","ratio"}` 목록.
        anchor_count: 기준 계열의 점 개수.

    Returns:
        계열 항목 객체.
    """
    return {
        "id": gid,
        "name": name,
        "keywords": keywords,
        "points": points,
        "sparse": len(points) * 2 < anchor_count,
    }


def to_trends(
    series: dict[str, list[dict[str, Any]]],
    queries: dict[str, Any],
    end: str | None,
    checked: str,
) -> dict[str, Any]:
    """병합 결과와 검색어 자료로 `trends.json` 객체를 만든다.

    `start` 는 요청한 시작 날짜가 아니라 모든 계열 중 가장 이른 실제 점의 period 다.
    `last_period_partial` 은 마지막 주가 `end` 를 넘는지, 계열별 `sparse` 는 점이 기준의
    절반 미만인지 나타낸다. 빠진 주는 0 으로 채우지 않는다.

    Args:
        series: `merge_batches` 의 결과.
        queries: `trend_queries.json` 자료.
        end: 끝 날짜(YYYY-MM-DD) 또는 None.
        checked: 확인 날짜(YYYY-MM-DD).

    Returns:
        `trends.json` 으로 쓸 객체. 기준 계열이 맨 앞이다.
    """
    anchor = queries["anchor"]
    anchor_id = str(anchor["id"])
    anchor_count = len(series.get(anchor_id, []))
    entries = [
        _entry(
            anchor_id,
            str(anchor["name"]),
            list(anchor["keywords"]),
            list(series.get(anchor_id, [])),
            anchor_count,
        )
    ]
    for group in queries["groups"]:
        gid = str(group["id"])
        entries.append(
            _entry(
                gid,
                str(group["name"]),
                list(group["keywords"]),
                list(series.get(gid, [])),
                anchor_count,
            )
        )
    periods = [str(p["period"]) for pts in series.values() for p in pts]
    return {
        "source": SOURCE,
        "source_url": SOURCE_URL,
        "checked": checked,
        "unit": "week",
        "start": min(periods) if periods else None,
        "end": end,
        "last_period_partial": _is_partial_last_period(periods, end),
        "note": NOTE,
        "series": entries,
    }


def _series_errors(index: int, item: object, product_ids: set[str], seen: set[str]) -> list[str]:
    """series 원소 하나의 모양을 검사한다.

    Args:
        index: 원소 위치(오류 문구용).
        item: 검사할 원소.
        product_ids: products.json 의 제품 id 집합.
        seen: 지금까지 본 id 집합(중복 검사용, 갱신된다).

    Returns:
        오류 문구 목록.
    """
    label = f"series[{index}]"
    if not isinstance(item, dict):
        return [f"{label}: 객체여야 한다"]
    sid = item.get("id")
    if not isinstance(sid, str):
        return [f"{label}: id 는 문자열이어야 한다"]
    errors: list[str] = []
    if sid != ANCHOR_ID and sid not in product_ids:
        errors.append(f"{sid}: products.json 에 없는 id")
    if sid in seen:
        errors.append(f"{sid}: id 중복")
    seen.add(sid)
    if not isinstance(item.get("name"), str) or not item.get("name"):
        errors.append(f"{sid}: name 은 비어 있지 않은 문자열이어야 한다")
    if not _is_keyword_list(item.get("keywords")):
        errors.append(f"{sid}: keywords 는 1~{MAX_KEYWORDS}개 문자열 목록이어야 한다")
    if not isinstance(item.get("sparse"), bool):
        errors.append(f"{sid}: sparse 는 true/false 여야 한다")
    points = item.get("points")
    if not isinstance(points, list):
        return errors + [f"{sid}: points 는 목록이어야 한다"]
    previous: str | None = None
    for pi, point in enumerate(points):
        if not isinstance(point, dict):
            errors.append(f"{sid}: points[{pi}] 객체여야 한다")
            continue
        period = point.get("period")
        ratio = point.get("ratio")
        if not _is_date(period):
            errors.append(f"{sid}: points[{pi}] period 형식 오류 (YYYY-MM-DD 아님)")
            continue
        if not isinstance(ratio, (int, float)) or isinstance(ratio, bool) or not 0 <= ratio <= 100:
            errors.append(f"{sid}: points[{pi}] ratio 는 0~100 숫자여야 한다")
        period_text = str(period)
        if previous is not None:
            if period_text == previous:
                errors.append(f"{sid}: period 중복 {period_text}")
            elif period_text < previous:
                errors.append(f"{sid}: period 가 오름차순이 아니다 ({period_text})")
        previous = period_text
    return errors


def check_trends(obj: object, product_ids: set[str]) -> list[str]:
    """`trends.json` 객체의 모양을 검사한다.

    Args:
        obj: 읽은 JSON 값.
        product_ids: products.json 의 제품 id 집합.

    Returns:
        「칸: 무엇이 틀렸나」 형식의 오류 목록. 비어 있으면 통과.
    """
    if not isinstance(obj, dict):
        return ["객체여야 한다"]
    missing = [key for key in _REQUIRED_KEYS if key not in obj]
    if missing:
        return [f"{key} 없음" for key in missing]
    errors: list[str] = []
    for key in ("source", "note", "unit"):
        value = obj[key]
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{key} 는 비어 있지 않은 문자열이어야 한다")
    if not _is_http_url(obj["source_url"]):
        errors.append("source_url 형식 오류 (http/https 아님)")
    if not _is_date(obj["checked"]):
        errors.append("checked 형식 오류 (YYYY-MM-DD 아님)")
    series = obj["series"]
    if not isinstance(series, list):
        return errors + ["series 는 목록이어야 한다"]
    if series and not isinstance(obj.get("last_period_partial"), bool):
        errors.append("last_period_partial 은 true/false 여야 한다 (series 가 있을 때)")
    for key in ("start", "end"):
        if obj[key] is None:
            if series:
                errors.append(f"{key}: series 가 있으면 null 일 수 없다")
        elif not _is_date(obj[key]):
            errors.append(f"{key} 형식 오류 (YYYY-MM-DD 아님)")
    seen: set[str] = set()
    for index, item in enumerate(series):
        errors += _series_errors(index, item, product_ids, seen)
    return errors


def check_trend_queries(obj: object, product_ids: Iterable[str]) -> list[str]:
    """`trend_queries.json` 의 모양을 검사한다(기준 · 그룹 · 검색어 개수 · id 중복).

    Args:
        obj: 읽은 JSON 값.
        product_ids: products.json 의 제품 id.

    Returns:
        오류 문구 목록. 비어 있으면 통과.
    """
    if not isinstance(obj, dict):
        return ["객체여야 한다"]
    known = set(product_ids)
    errors: list[str] = []
    anchor = obj.get("anchor")
    if not isinstance(anchor, dict):
        errors.append("anchor 는 객체여야 한다")
    else:
        if anchor.get("id") != ANCHOR_ID:
            errors.append(f"anchor.id 는 {ANCHOR_ID} 이어야 한다")
        if not isinstance(anchor.get("name"), str) or not anchor.get("name"):
            errors.append("anchor.name 은 비어 있지 않은 문자열이어야 한다")
        if not _is_keyword_list(anchor.get("keywords")):
            errors.append(f"anchor.keywords 는 1~{MAX_KEYWORDS}개 문자열 목록이어야 한다")
    groups = obj.get("groups")
    if not isinstance(groups, list) or not groups:
        return errors + ["groups 는 비어 있지 않은 목록이어야 한다"]
    seen: set[str] = set()
    for index, group in enumerate(groups):
        if not isinstance(group, dict):
            errors.append(f"groups[{index}] 객체여야 한다")
            continue
        gid = group.get("id")
        if not isinstance(gid, str):
            errors.append(f"groups[{index}] id 는 문자열이어야 한다")
            continue
        if gid not in known:
            errors.append(f"{gid}: products.json 에 없는 제품 id")
        if gid in seen:
            errors.append(f"{gid}: id 중복")
        seen.add(gid)
        if not isinstance(group.get("name"), str) or not group.get("name"):
            errors.append(f"{gid}: name 은 비어 있지 않은 문자열이어야 한다")
        if not _is_keyword_list(group.get("keywords")):
            errors.append(f"{gid}: 그룹당 검색어는 1~{MAX_KEYWORDS}개여야 한다")
    return errors
