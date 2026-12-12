"""확인 전 단서 — 뉴스 · 블로그 검색으로 모은 「출시 예정 · 행사 · 기능」 후보.

단서는 사실이 아니다. 이 모듈은 저장소 밖에 쓸 목록만 만든다(저장 · 게시는 하지 않는다).
공식 발표 · 보도자료로 대조한 뒤에만 자료에 반영한다.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, Final, TypedDict
from urllib.parse import urlparse

from pipeline.match import Aliases, is_on_topic, match_products
from pipeline.news import clean_text, is_comparison_url, kst_date, publisher_of

KNOWN_FILES: Final[tuple[str, ...]] = (
    "outlook.json",
    "events.json",
    "features_kr.json",
    "news.json",
)
URL_KEYS: Final[frozenset[str]] = frozenset({"url", "source_url"})
SIGNAL_RE: Final[re.Pattern[str]] = re.compile(
    r"\d{1,2}[일월]까지|\d{1,2}월|상반기|하반기|내년|20\d{2}년|\d{1,2}일부터|출시|예약|팝업|체험"
)
LIMIT: Final[int] = 25
WINDOW_DAYS: Final[int] = 30


class Lead(TypedDict):
    """확인 전 단서 한 건."""

    id: str
    kind: str
    source: str
    title: str
    url: str
    publisher: str
    published_at: str
    product_ids: list[str]
    signals: list[str]


def signals(title: str) -> list[str]:
    """제목에서 날짜 · 시기 표현과 출시 · 행사 낱말을 순서대로 찾는다(중복 없음).

    Args:
        title: 기사 · 글 제목.

    Returns:
        찾은 표현 목록.
    """
    found: list[str] = []
    for match in SIGNAL_RE.finditer(title):
        if match.group(0) not in found:
            found.append(match.group(0))
    return found


def _item_date(item: Mapping[str, Any]) -> str | None:
    """RSS 항목의 날짜(pubDate · Atom 날짜)를 KST YYYY-MM-DD 로 바꾼다."""
    return kst_date(str(item.get("pubDate", "")))


def to_lead(item: Mapping[str, Any], kind: str, aliases: Aliases) -> Lead | None:
    """피드 항목 하나를 단서로 바꾼다. 제목이 주제이거나 제품이 잡힐 때만 싣는다.

    Args:
        item: `originallink`(또는 `link`) · `title` · `pubDate` 칸을 가진 항목.
        kind: 묶음 이름(`outlook` · `events` · `features`).
        aliases: 별칭 자료.

    Returns:
        단서 또는 None.
    """
    url = str(item.get("originallink") or item.get("link") or "").strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or is_comparison_url(url):
        return None
    title = clean_text(str(item.get("title", "")))
    if not title:
        return None
    published = _item_date(item)
    if published is None:
        return None
    products = match_products(title, aliases, loose=True)
    if not products and not is_on_topic(title, aliases):
        return None
    publisher = publisher_of(url)
    return {
        "id": "lead-" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:10],
        "kind": kind,
        "source": "news",
        "title": title,
        "url": url,
        "publisher": publisher,
        "published_at": published,
        "product_ids": products,
        "signals": signals(title),
    }


def known_urls(data_dir: Path) -> set[str]:
    """이미 자료에 있는 주소(url · source_url, 중첩 포함)를 모은다.

    Args:
        data_dir: data 폴더.

    Returns:
        http(s) 주소 집합.
    """
    found: set[str] = set()

    def walk(node: object) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key in URL_KEYS and isinstance(value, str) and value.startswith("http"):
                    found.add(value)
                walk(value)
        elif isinstance(node, list):
            for child in node:
                walk(child)

    for name in KNOWN_FILES:
        path = data_dir / name
        if path.is_file():
            walk(json.loads(path.read_text(encoding="utf-8")))
    return found


def rank(
    leads: Iterable[Lead],
    known: set[str],
    today: str,
    limit: int = LIMIT,
    window_days: int = WINDOW_DAYS,
) -> dict[str, list[Lead]]:
    """이미 아는 주소를 빼고, 최근 기간 안에서 신호가 많은 순 · 최신순으로 묶음별 최대 `limit` 건.

    Args:
        leads: 단서 목록.
        known: 이미 자료에 있는 주소 집합.
        today: 기준일(YYYY-MM-DD).
        limit: 묶음별 최대 건수.
        window_days: 이 날 수 안의 단서만 본다.

    Returns:
        묶음 이름 → 단서 목록.
    """
    cutoff = (datetime.date.fromisoformat(today) - datetime.timedelta(days=window_days)).isoformat()
    unique: dict[str, Lead] = {}
    for lead in leads:
        if lead["url"] in known or lead["url"] in unique:
            continue
        if not (cutoff <= lead["published_at"] <= today):
            continue
        unique[lead["url"]] = lead
    ordered = sorted(unique.values(), key=lambda lead: lead["published_at"], reverse=True)
    ordered.sort(key=lambda lead: len(lead["signals"]), reverse=True)
    grouped: dict[str, list[Lead]] = {}
    for lead in ordered:
        bucket = grouped.setdefault(lead["kind"], [])
        if len(bucket) < limit:
            bucket.append(lead)
    return grouped
