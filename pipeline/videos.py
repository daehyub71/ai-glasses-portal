"""유튜브 검색 결과에서 AI 안경 영상을 고르고 정리한다.

저장하는 칸은 영상 id · 제목 · 채널 · 대략의 올린 때 · 길이 · 종류뿐이다.
조회수 · 설명 · 미리보기 그림은 저장하지 않는다.
"""

import re
from collections.abc import Iterable, Mapping
from datetime import date, timedelta
from typing import Any, TypedDict

from pipeline.match import Aliases, is_on_topic, match_products, normalize

VIDEO_KINDS: tuple[str, ...] = ("short", "compare", "unboxing", "review", "news", "other")
VIDEO_LANGS: tuple[str, ...] = ("ko", "en", "other")

# 제목에 이 낱말이 있으면 버린다. 「VR」「퀘스트」「비전 프로」는 제품이 잡히면 버리지 않는다.
EXCLUDE_WORDS: tuple[str, ...] = (
    "클립온",
    "케이스 추천",
    "도수 렌즈 교체",
    "VR",
    "퀘스트",
    "비전 프로",
    "비전프로",
    "XREAL",
    "엑스리얼",
    "먹방",
)
PRODUCT_OVERRIDABLE: frozenset[str] = frozenset({"VR", "퀘스트", "비전 프로", "비전프로"})

ALLOWED_KEYS: frozenset[str] = frozenset(
    {
        "id",
        "title",
        "channel",
        "channel_url",
        "published_approx",
        "seconds",
        "kind",
        "is_short",
        "lang",
        "product_ids",
        "found_at",
        "queries",
    }
)
FORBIDDEN_KEYS: frozenset[str] = frozenset(
    {
        "views",
        "view_count",
        "viewCount",
        "description",
        "thumbnail",
        "thumbnail_url",
        "meta",
        "badges",
    }
)

_VIDEO_ID_RE = re.compile(r"(?:/watch\?v=|/shorts/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])")
_LENGTH_RE = re.compile(r"^\s*(?:(\d+):)?(\d{1,2}):(\d{2})\s*$")
_AGO_RE = re.compile(r"(\d+)\s*(분|시간|일|주|개월|년)\s*전")
_STANDALONE_DAE_RE = re.compile(r"\S\s+대\s+\S")
_VS_RE = re.compile(r"(?<![a-z])vs(?![a-z])", re.IGNORECASE)
_ASCII_WORD_RE = re.compile(r"[A-Za-z0-9]")
_HANGUL_RE = re.compile(r"[ᄀ-ᇿ㄰-㆏가-힣]")
_CHANNEL_HREF_RE = re.compile(r"^/@[^/?#\s]+$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_COMPARE_WORDS = ("비교",)
_COMPARE_DIFF_RE = re.compile(r"차이(?!나)")
_UNBOXING_WORDS = ("언박싱", "언빡싱", "unboxing")
_UNBOXING_OPEN_RE = re.compile(r"(?<!미)개봉(?!박두)")
_REVIEW_WORDS = (
    "리뷰",
    "후기",
    "review",
    "써보",
    "써 봤",
    "써봤",
    "써본",
    "실사용",
    "사용 후기",
    "사용기",
    "한 달",
    "일주일",
    "장단점",
    "솔직",
)
_NEWS_WORDS = ("출시", "발표", "뉴스", "소식", "루머", "유출")
_NEWS_OPEN_RE = re.compile(r"(?<!미)공개")
_NEWS_CHANNEL_WORDS: tuple[str, ...] = (
    "뉴스",
    "채널A",
    "YTN",
    "KBS",
    "MBC",
    "SBS",
    "JTBC",
    "연합",
    "TV조선",
    "MBN",
)
NEWS_MAX_SECONDS = 180

_AGO_DAYS: dict[str, int] = {"일": 1, "주": 7, "개월": 30, "년": 365}


class Video(TypedDict):
    """저장하는 영상 한 편."""

    id: str
    title: str
    channel: str | None
    channel_url: str | None
    published_approx: str | None
    seconds: int | None
    kind: str
    is_short: bool
    lang: str
    product_ids: list[str]
    found_at: str
    queries: list[str]


def video_id(href: str | None) -> str | None:
    """링크에서 유튜브 영상 id(11자)를 뽑는다.

    Args:
        href: `/watch?v=...` 또는 `/shorts/...` 형태의 링크.

    Returns:
        영상 id. 없으면 None.
    """
    if not href:
        return None
    match = _VIDEO_ID_RE.search(href)
    return match.group(1) if match else None


def parse_length(text: str | None) -> int | None:
    """「15:49」「1:02:03」 같은 길이 글을 초로 바꾼다.

    Args:
        text: 길이 글.

    Returns:
        양의 초 수. 알 수 없거나 0이면 None.
    """
    if not text:
        return None
    compact = "".join(text.split())
    half = len(compact) // 2
    if len(compact) % 2 == 0 and half > 0 and compact[:half] == compact[half:]:
        compact = compact[:half]
    match = _LENGTH_RE.match(compact)
    if not match:
        return None
    hours, minutes, seconds = match.group(1), int(match.group(2)), int(match.group(3))
    if seconds >= 60 or (hours is not None and minutes >= 60):
        return None
    total = (int(hours) * 3600 if hours is not None else 0) + minutes * 60 + seconds
    return total if total > 0 else None


def approx_date(text: str | None, today: date) -> str | None:
    """「3일 전」「10개월 전」 같은 글을 대략의 날짜로 바꾼다.

    주는 7일, 개월은 30일, 년은 365일로 센다. 분 · 시간 전은 오늘로 본다.

    Args:
        text: 화면의 올린 때 글(「스트리밍 시간: 」 앞말 가능).
        today: 기준 날짜.

    Returns:
        ISO 날짜 문자열. 모르면 None.
    """
    if not text:
        return None
    match = _AGO_RE.search(text)
    if not match:
        return None
    count, unit = int(match.group(1)), match.group(2)
    if unit in ("분", "시간"):
        return today.isoformat()
    return (today - timedelta(days=count * _AGO_DAYS[unit])).isoformat()


def _has_word(title: str, word: str) -> bool:
    """제목에 낱말이 있는지 본다. ASCII 낱말은 앞뒤가 영문 · 숫자가 아닐 때만 맞춘다."""
    if _ASCII_WORD_RE.fullmatch(word[0]) and word.isascii():
        pattern = rf"(?<![A-Za-z0-9]){re.escape(word)}(?![A-Za-z0-9])"
        return re.search(pattern, title, re.IGNORECASE) is not None
    return normalize(word) in normalize(title)


def classify_kind(
    title: str, is_short: bool, seconds: int | None, channel: str | None = None
) -> str:
    """제목과 길이로 영상 종류를 고른다. 우선순위: 쇼츠 · 비교 · 언박싱 · 리뷰 · 소식.

    「대」는 `A 대 B` 처럼 앞뒤가 떨어진 낱말일 때만 비교로 본다. 「차이나」「미개봉」「개봉박두」
    「미공개」는 제외한다. 180초 이하 리뷰인데 채널 이름이 언론사 · 뉴스 채널이면 소식으로 본다.
    채널 이름은 소식 판정에만 쓰고, 나머지는 제목만 본다.

    Args:
        title: 영상 제목.
        is_short: 쇼츠 링크에서 왔는지.
        seconds: 길이(초). 모르면 None.
        channel: 채널 이름(없으면 None).

    Returns:
        VIDEO_KINDS 중 하나.
    """
    if is_short or (seconds is not None and seconds <= 60):
        return "short"
    lowered = title.lower()
    if (
        any(word in lowered for word in _COMPARE_WORDS)
        or _COMPARE_DIFF_RE.search(title)
        or _VS_RE.search(title)
        or _STANDALONE_DAE_RE.search(title)
    ):
        return "compare"
    if any(word in lowered for word in _UNBOXING_WORDS) or _UNBOXING_OPEN_RE.search(title):
        return "unboxing"
    if any(word in lowered for word in _REVIEW_WORDS):
        if (
            seconds is not None
            and seconds <= NEWS_MAX_SECONDS
            and channel
            and any(_has_word(channel, word) for word in _NEWS_CHANNEL_WORDS)
        ):
            return "news"
        return "review"
    if any(word in lowered for word in _NEWS_WORDS) or _NEWS_OPEN_RE.search(title):
        return "news"
    return "other"


def detect_lang(title: str) -> str:
    """제목의 언어를 본다. 한글이 있으면 ko, 라틴 문자가 절반 이상이면 en.

    Args:
        title: 영상 제목.

    Returns:
        "ko" · "en" · "other".
    """
    if _HANGUL_RE.search(title):
        return "ko"
    letters = [ch for ch in title if ch.isalpha()]
    if not letters:
        return "other"
    latin = sum(1 for ch in letters if ch.isascii())
    return "en" if latin * 2 >= len(letters) else "other"


def _channel_url(href: Any) -> str | None:
    """채널 링크(`/@handle`)를 절대 주소로 바꾼다."""
    if isinstance(href, str) and _CHANNEL_HREF_RE.match(href):
        return f"https://www.youtube.com{href}"
    return None


def to_video(raw: Mapping[str, Any], is_short: bool, aliases: Aliases, today: date) -> Video | None:
    """화면에서 읽은 한 항목을 저장할 영상으로 바꾼다. 관련 없으면 None.

    관련성: 제품이 잡히거나 제목에 주제 낱말이 있어야 한다. 제외어가 있으면 버린다.

    Args:
        raw: `href` · `title` · `channel` · `channelHref` · `meta` · `length` 칸.
        is_short: 쇼츠 목록에서 왔는지.
        aliases: 별칭 자료.
        today: 기준 날짜(찾은 날 · 대략의 날짜 계산).

    Returns:
        Video 또는 None.
    """
    vid = video_id(raw.get("href"))
    title = str(raw.get("title") or "").strip()
    if vid is None or not title:
        return None
    product_ids = match_products(title, aliases)
    if not product_ids and not is_on_topic(title, aliases):
        return None
    for word in EXCLUDE_WORDS:
        if not _has_word(title, word):
            continue
        if product_ids and word in PRODUCT_OVERRIDABLE:
            continue
        return None

    channel = None if is_short else (str(raw.get("channel") or "").strip() or None)
    meta_raw = raw.get("meta")
    meta = [str(item) for item in meta_raw] if isinstance(meta_raw, list) else []
    published = None
    for text in meta:
        published = approx_date(text, today)
        if published is not None:
            break
    seconds = parse_length(raw.get("length"))
    return {
        "id": vid,
        "title": title,
        "channel": channel,
        "channel_url": None if is_short else _channel_url(raw.get("channelHref")),
        "published_approx": published,
        "seconds": seconds,
        "kind": classify_kind(title, is_short, seconds),
        "is_short": is_short,
        "lang": detect_lang(title),
        "product_ids": product_ids,
        "found_at": today.isoformat(),
        "queries": [],
    }


def merge_videos(existing: Iterable[Video], new: Iterable[Video]) -> list[Video]:
    """같은 id 끼리 합친다. 처음 본 날 · 처음 대략 날짜를 유지하고 질의는 합집합이다.

    정렬은 대략 날짜 내림차순(없으면 뒤), 같으면 id 순이다.

    Args:
        existing: 이미 저장된 영상.
        new: 이번에 모은 영상.

    Returns:
        합쳐서 정렬한 목록.
    """
    merged: dict[str, Video] = {}
    for video in [*existing, *new]:
        prev = merged.get(video["id"])
        if prev is None:
            merged[video["id"]] = {**video, "queries": list(video["queries"])}
            continue
        queries = list(prev["queries"])
        queries += [q for q in video["queries"] if q not in queries]
        seconds = prev["seconds"] if prev["seconds"] is not None else video["seconds"]
        is_short = (prev["is_short"] or video["is_short"]) and not (
            seconds is not None and seconds > 60
        )
        product_ids = list(prev["product_ids"])
        product_ids += [p for p in video["product_ids"] if p not in product_ids]
        channel = prev["channel"] if prev["channel"] is not None else video["channel"]
        merged[video["id"]] = {
            **prev,
            "channel": channel,
            "channel_url": prev["channel_url"]
            if prev["channel_url"] is not None
            else video["channel_url"],
            "published_approx": prev["published_approx"] or video["published_approx"],
            "seconds": seconds,
            "is_short": is_short,
            "kind": classify_kind(prev["title"], is_short, seconds, channel),
            "lang": detect_lang(prev["title"]),
            "product_ids": product_ids,
            "queries": queries,
        }
    ordered = sorted(merged.values(), key=lambda v: v["id"])
    return sorted(ordered, key=lambda v: v["published_approx"] or "", reverse=True)


def pick_reviews(videos: Iterable[Video], product_id: str, n: int = 6) -> list[Video]:
    """제품 상세에 붙일 리뷰 영상을 고른다.

    review · compare · unboxing 이고 쇼츠가 아닌 것. 한국어 먼저, 최신순,
    채널당 최대 2편.

    Args:
        videos: 저장된 영상.
        product_id: 제품 id.
        n: 최대 편 수.

    Returns:
        선별한 영상 목록.
    """
    kind_rank = {"review": 0, "unboxing": 1, "compare": 2}
    pool = [
        v
        for v in videos
        if product_id in v["product_ids"]
        and v["kind"] in kind_rank
        and not v["is_short"]
        and (v["seconds"] is None or v["seconds"] > NEWS_MAX_SECONDS)
    ]
    pool.sort(key=lambda v: v["published_approx"] or "", reverse=True)
    pool.sort(
        key=lambda v: (
            0 if v["product_ids"] == [product_id] else 1,
            kind_rank[v["kind"]],
            0 if v["lang"] == "ko" else 1,
        )
    )
    picked: list[Video] = []
    per_channel: dict[str, int] = {}
    for video in pool:
        key = video["channel"] or video["id"]
        if per_channel.get(key, 0) >= 2:
            continue
        per_channel[key] = per_channel.get(key, 0) + 1
        picked.append(video)
        if len(picked) >= n:
            break
    return picked


def _is_valid_date(value: str) -> bool:
    """YYYY-MM-DD 형식이고 실제 날짜인지 본다."""
    if not _DATE_RE.match(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def check_videos(
    rows: Iterable[Mapping[str, Any]], products: Iterable[Mapping[str, Any]]
) -> list[str]:
    """videos.json 행을 검사한다. 허용 칸만, 형식 · 중복 · 대응 제품을 본다.

    Args:
        rows: 영상 행 목록.
        products: 제품 목록(각 항목에 `id`).

    Returns:
        오류 문구 목록. 비어 있으면 통과.
    """
    product_ids = {str(p["id"]) for p in products}
    errors: list[str] = []
    seen: set[str] = set()
    for i, row in enumerate(rows):
        where = f"[{i}]"
        for key in sorted(set(row) - ALLOWED_KEYS):
            if key in FORBIDDEN_KEYS:
                errors.append(f"{where} 금지 칸: {key}")
            else:
                errors.append(f"{where} 허용 밖 칸: {key}")
        vid = row.get("id")
        if not isinstance(vid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
            errors.append(f"{where} id 형식 오류: {vid!r}")
        elif vid in seen:
            errors.append(f"{where} 중복 id: {vid}")
        else:
            seen.add(vid)
        title = row.get("title")
        if not isinstance(title, str) or not title.strip():
            errors.append(f"{where} title 없음")
        elif "<" in title or ">" in title:
            errors.append(f"{where} title 에 < 또는 > 가 있다")
        channel = row.get("channel")
        if channel is not None and not isinstance(channel, str):
            errors.append(f"{where} channel 형식 오류")
        elif isinstance(channel, str) and ("<" in channel or ">" in channel):
            errors.append(f"{where} channel 에 < 또는 > 가 있다")
        channel_url = row.get("channel_url")
        if channel_url is not None and not (
            isinstance(channel_url, str)
            and channel_url.startswith("https://www.youtube.com/")
            and not re.search(r"[\"'<>\s]", channel_url)
        ):
            errors.append(f"{where} channel_url 형식 오류")
        published = row.get("published_approx")
        if published is not None and not (isinstance(published, str) and _is_valid_date(published)):
            errors.append(f"{where} published_approx 형식 오류: {published!r}")
        found = row.get("found_at")
        if not (isinstance(found, str) and _is_valid_date(found)):
            errors.append(f"{where} found_at 형식 오류: {found!r}")
        seconds = row.get("seconds")
        if seconds is not None and (
            isinstance(seconds, bool) or not isinstance(seconds, int) or seconds <= 0
        ):
            errors.append(f"{where} seconds 는 None 또는 양의 정수: {seconds!r}")
        kind = row.get("kind")
        if kind not in VIDEO_KINDS:
            errors.append(f"{where} kind 허용 밖: {kind!r}")
        lang = row.get("lang")
        if lang not in VIDEO_LANGS:
            errors.append(f"{where} lang 허용 밖: {lang!r}")
        if not isinstance(row.get("is_short"), bool):
            errors.append(f"{where} is_short 는 true/false")
        pids = row.get("product_ids")
        if not isinstance(pids, list):
            errors.append(f"{where} product_ids 는 목록")
        else:
            for pid in pids:
                if pid not in product_ids:
                    errors.append(f"{where} 없는 제품 id: {pid}")
        queries = row.get("queries")
        if not (isinstance(queries, list) and all(isinstance(q, str) for q in queries)):
            errors.append(f"{where} queries 는 문자열 목록")
    return errors
