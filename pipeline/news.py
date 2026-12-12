"""뉴스 줄 만들기 · 합치기 · 검사 (순수 함수, 네트워크 없음).

기사 본문과 설명(description)은 저장하지 않는다. 설명은 요약 입력으로만 쓴다.
관련성과 제품 태그는 **제목**으로만 본다 — 제품 이름이나 주제 낱말이
제목에 있어야 싣는다.
"""

from __future__ import annotations

import datetime
import email.utils
import hashlib
import html
import re
from collections.abc import Mapping, Sequence
from typing import Any, Final
from urllib.parse import urlparse

from pipeline.match import Aliases, is_on_topic, match_products

KST: Final[datetime.timezone] = datetime.timezone(datetime.timedelta(hours=9))
ALLOWED_KEYS: Final[frozenset[str]] = frozenset(
    {
        "id",
        "title",
        "publisher",
        "published_at",
        "url",
        "product_ids",
        "summary",
        "summary_source",
        "checked_at",
        "origin",
    }
)
SOURCES: Final[frozenset[str]] = frozenset({"gemini", "haiku", "none"})
SUMMARY_MAX: Final[int] = 90
ID_RE: Final[re.Pattern[str]] = re.compile(r"news-[0-9a-f]{10}")
DATE_RE: Final[re.Pattern[str]] = re.compile(r"\d{4}-\d{2}-\d{2}")
TAG_RE: Final[re.Pattern[str]] = re.compile(r"<[^>]+>")
PHOTO_PREFIXES: Final[tuple[str, ...]] = ("[포토]", "[사진]", "[포토뉴스]")
COMPARISON_HOSTS: Final[tuple[str, ...]] = ("danawa.com", "enuri.com", "shopping.naver.com")

NewsRow = dict[str, Any]


def clean_text(text: str) -> str:
    """태그를 지우고 HTML 실체 문자를 풀고 공백을 한 칸으로 줄인다.

    Args:
        text: 네이버 응답의 제목 · 설명 문자열.

    Returns:
        정리된 한 줄 문자열.
    """
    stripped = TAG_RE.sub("", text)
    unescaped = html.unescape(stripped)
    again = TAG_RE.sub("", unescaped).replace("<", "").replace(">", "")
    return " ".join(again.split())


def kst_date(pub_date: str) -> str | None:
    """RFC 822(RSS pubDate) 또는 ISO 8601(Atom) 게시 시각을 KST 날짜(YYYY-MM-DD)로 바꾼다.

    읽을 수 없거나 시간대가 없으면 None.
    """
    text = pub_date.strip()
    try:
        moment = email.utils.parsedate_to_datetime(text)
    except (TypeError, ValueError):
        try:
            moment = datetime.datetime.fromisoformat(text)
        except ValueError:
            return None
    if moment.tzinfo is None:
        return None
    return moment.astimezone(KST).date().isoformat()


def is_comparison_url(url: str) -> bool:
    """주소가 가격 비교 사이트(또는 그 하위)인지 본다. 자동 수집 가격 금지(D4)에 따라 뉴스에서 뺀다.

    Args:
        url: 기사 주소.

    Returns:
        가격 비교 사이트이면 True.
    """
    host = (urlparse(url).hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in COMPARISON_HOSTS)


def publisher_of(url: str) -> str:
    """URL 도메인에서 `www.` · `m.` 을 뗀 매체 이름."""
    host = urlparse(url).hostname or ""
    for prefix in ("www.", "m."):
        if host.startswith(prefix):
            host = host[len(prefix) :]
            break
    return host


def to_news(item: Mapping[str, Any], aliases: Aliases, today: str) -> NewsRow | None:
    """네이버 응답 항목 하나를 뉴스 줄로 바꾼다. 관련 없는 기사는 None.

    Args:
        item: 응답의 `items` 항목.
        aliases: 별칭 자료(`data/product_aliases.json`).
        today: 기준일(YYYY-MM-DD). 이보다 뒤의 기사는 버린다.

    Returns:
        뉴스 줄(요약 칸 없음) 또는 None.
    """
    url = str(item.get("originallink") or item.get("link") or "").strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return None
    if is_comparison_url(url):
        return None
    title = clean_text(str(item.get("title", "")))
    if not title:
        return None
    if title.startswith(PHOTO_PREFIXES) or "특징주" in title:
        return None
    published = kst_date(str(item.get("pubDate", "")))
    if published is None or published > today:
        return None
    products = match_products(title, aliases, loose=True)
    if not products and not is_on_topic(title, aliases):
        return None
    return {
        "id": "news-" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:10],
        "title": title,
        "publisher": publisher_of(url),
        "published_at": published,
        "url": url,
        "product_ids": products,
    }


def _norm_title(title: str) -> str:
    """같은 기사 판별용: 공백 · 문장부호를 빼고 소문자로 바꾼다."""
    return re.sub(r"[\W_]+", "", title).lower()


def merge_news(
    existing: Sequence[NewsRow],
    new: Sequence[NewsRow],
    today: str,
    keep_days: int = 45,
    max_items: int = 400,
) -> list[NewsRow]:
    """기존 줄과 새 줄을 합친다.

    id 로 합치고 기존 줄의 요약(`summary`, `summary_source`)은 보존한다. 같은 제목이
    여러 매체에 있으면 가장 이른 것 하나만 남긴다. `keep_days` 보다 오래된 줄은 버린다.

    Args:
        existing: 현재 `news.json` 의 줄들.
        new: 이번 수집에서 만든 줄들.
        today: 기준일(YYYY-MM-DD). 이번에 본 줄의 `checked_at` 이 된다.
        keep_days: 보관 일수.
        max_items: 최대 줄 수.

    Returns:
        게시일 내림차순(같으면 id 순)으로 정렬한 줄 목록.
    """
    by_id: dict[str, NewsRow] = {str(row["id"]): dict(row) for row in existing}
    for item in new:
        news_id = str(item["id"])
        old = by_id.get(news_id, {})
        by_id[news_id] = {
            **item,
            "summary": old.get("summary"),
            "summary_source": old.get("summary_source", "none"),
            "checked_at": today,
        }
    cutoff = (datetime.date.fromisoformat(today) - datetime.timedelta(days=keep_days)).isoformat()
    rows = [row for row in by_id.values() if str(row["published_at"]) >= cutoff]
    rows.sort(key=lambda row: (str(row["published_at"]), str(row["id"])))
    seen_titles: set[str] = set()
    unique: list[NewsRow] = []
    for row in rows:
        key = _norm_title(str(row["title"]))
        if key in seen_titles:
            continue
        seen_titles.add(key)
        unique.append(row)
    unique.sort(key=lambda row: str(row["id"]))
    unique.sort(key=lambda row: str(row["published_at"]), reverse=True)
    return unique[:max_items]


def check_news(
    rows: Sequence[Mapping[str, Any]], products: Sequence[Mapping[str, Any]]
) -> list[str]:
    """`news.json` 줄들을 검사한다. 빈 목록이면 통과.

    Args:
        rows: 뉴스 줄 목록.
        products: `data/products.json` 의 제품 목록(각 항목에 `id`).

    Returns:
        문제 설명 목록(`줄 id: 사유`).
    """
    product_ids = {str(p["id"]) for p in products}
    errors: list[str] = []
    seen: set[str] = set()
    for index, row in enumerate(rows):
        rid = str(row.get("id", f"#{index}"))
        extra = set(row) - ALLOWED_KEYS
        if extra:
            errors.append(
                f"{rid}: 허용되지 않은 칸 {sorted(extra)} (기사 본문·설명은 저장하지 않는다)"
            )
        missing = ALLOWED_KEYS - set(row)
        if missing:
            errors.append(f"{rid}: 칸 누락 {sorted(missing)}")
        if not ID_RE.fullmatch(rid):
            errors.append(f"{rid}: id 형식이 아니다")
        if rid in seen:
            errors.append(f"{rid}: 중복 id")
        seen.add(rid)
        title_value = row.get("title")
        if not isinstance(title_value, str) or not title_value:
            errors.append(f"{rid}: title 이 비었다")
        elif "<" in title_value or ">" in title_value:
            errors.append(f"{rid}: title 에 < 또는 > 가 있다")
        if not isinstance(row.get("publisher"), str):
            errors.append(f"{rid}: publisher 는 문자열이어야 한다")
        for key in ("published_at", "checked_at"):
            value = row.get(key)
            if not isinstance(value, str) or not DATE_RE.fullmatch(value):
                errors.append(f"{rid}: {key} 날짜 형식(YYYY-MM-DD)이 아니다")
            else:
                try:
                    datetime.date.fromisoformat(value)
                except ValueError:
                    errors.append(f"{rid}: {key} 날짜 형식(YYYY-MM-DD)이 아니다")
        url = row.get("url")
        if not isinstance(url, str) or not re.match(r"https?://", url):
            errors.append(f"{rid}: url 은 http(s) 주소여야 한다")
        elif re.search(r"[\"'<>\s]", url):
            errors.append(f"{rid}: url 에 따옴표 · 꺾쇠 · 공백이 있다")
        ids = row.get("product_ids")
        if not isinstance(ids, list):
            errors.append(f"{rid}: product_ids 는 목록이어야 한다")
        else:
            for pid in ids:
                if pid not in product_ids:
                    errors.append(f"{rid}: product_ids 에 없는 제품 {pid}")
        if row.get("origin") != "rss":
            errors.append(f"{rid}: origin 은 rss 여야 한다(네이버 검색 줄은 싣지 않는다)")
        source = row.get("summary_source")
        summary = row.get("summary")
        if source not in SOURCES:
            errors.append(f"{rid}: summary_source 는 gemini · haiku · none 중 하나여야 한다")
        if summary is None:
            if source != "none":
                errors.append(f"{rid}: summary 가 없으면 summary_source 는 none 이어야 한다")
        elif not isinstance(summary, str):
            errors.append(f"{rid}: summary 는 문자열이거나 None 이어야 한다")
        else:
            if len(summary) > SUMMARY_MAX:
                errors.append(f"{rid}: summary 는 90자 이하여야 한다")
            if "\n" in summary or "\r" in summary:
                errors.append(f"{rid}: summary 는 한 줄이어야 한다")
            if "<" in summary or ">" in summary:
                errors.append(f"{rid}: summary 에 `<` `>` 가 들어갈 수 없다")
            if source not in ("gemini", "haiku"):
                errors.append(f"{rid}: summary 가 있으면 summary_source 는 gemini 또는 haiku")
    return errors
