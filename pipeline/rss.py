"""언론사 RSS · Atom 피드 읽기 (표준 라이브러리, 네트워크는 주입 가능).

2026-12-11 네이버 검색 API 약관(저장 · 가공 · AI 입력 금지) 때문에 뉴스 출처를 언론사 공식
RSS 로 바꿨다. 원본 피드는 저장소 밖 `~/.cache/ai-glasses-portal/raw/rss/<날짜>/<피드 id>.xml`
에 두고, 같은 날 파일이 있으면 다시 부르지 않는다.

DOCTYPE · ENTITY 선언이 있는 피드는 외부 엔티티 · 폭탄 공격을 피하려고 읽지 않는다(빈 목록).
"""

from __future__ import annotations

import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Callable
from pathlib import Path
from typing import Final

from pipeline.news import clean_text

USER_AGENT: Final[str] = "Mozilla/5.0 (compatible; ai-glasses-portal)"
TIMEOUT_S: Final[float] = 20.0
MAX_BYTES: Final[int] = 1024 * 1024
PAUSE_S: Final[float] = 1.0
UNSAFE_MARKERS: Final[tuple[bytes, ...]] = (b"<!doctype", b"<!entity")
# XML 선언 앞부분에서 encoding 값을 찾는다(선언은 피드 맨 앞에 와야 한다).
_ENCODING_DECL: Final[re.Pattern[bytes]] = re.compile(
    rb"""^\s*<\?xml[^>]*?encoding\s*=\s*["']([^"']+)["']""", re.IGNORECASE
)
ITEM_TAGS: Final[frozenset[str]] = frozenset({"item", "entry"})

Fetch = Callable[[str], bytes]
Opener = Callable[[urllib.request.Request, float], bytes]


class FeedError(Exception):
    """피드를 받거나 읽지 못했다. 사유 문구만 가진다(주소는 넣지 않는다)."""


def _local(tag: object) -> str:
    """네임스페이스를 뗀 태그 이름."""
    return str(tag).rsplit("}", 1)[-1]


def _text(elem: ET.Element, names: tuple[str, ...]) -> str:
    """자식 가운데 첫 번째로 값이 있는 것의 글자."""
    for name in names:
        for child in elem:
            if _local(child.tag) == name:
                value = "".join(child.itertext()).strip()
                if value:
                    return value
    return ""


def _link(elem: ET.Element) -> str:
    """RSS 의 `<link>` 글자 또는 Atom 의 대체(alternate) `href`."""
    for child in elem:
        if _local(child.tag) != "link":
            continue
        href = (child.get("href") or "").strip()
        if href and child.get("rel", "alternate") == "alternate":
            return href
        if (child.text or "").strip():
            return (child.text or "").strip()
    return ""


def _is_utf8_feed(xml_bytes: bytes) -> bool:
    """피드 바이트가 UTF-8 로 볼 수 있는지 본다.

    UTF-16 · UTF-32 BOM 이 있거나, 앞 네 바이트에 NUL 이 있으면(BOM 없는 UTF-16 · UTF-32)
    거부한다. XML 선언의 encoding 이 있으면 utf-8 인지(대소문자 무시) 본다.
    선언이 없으면 UTF-8 로 간주한다.

    Args:
        xml_bytes: 피드 원본 바이트.

    Returns:
        읽어도 되면 True.
    """
    if xml_bytes.startswith((b"\xff\xfe", b"\xfe\xff", b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff")):
        return False
    if b"\x00" in xml_bytes[:4]:
        return False
    match = _ENCODING_DECL.match(xml_bytes)
    if match is None:
        return True
    return match.group(1).decode("ascii", "replace").lower() == "utf-8"


def parse_feed(xml_bytes: bytes) -> list[dict[str, str]]:
    """RSS 2.0 또는 Atom 피드의 항목 목록을 돌려준다.

    Args:
        xml_bytes: 피드 원본 바이트.

    Returns:
        항목마다 `title`, `link`, `description`(태그 제거), `pub_date`(원문 날짜 문자열).

    Raises:
        FeedError: XML 이 깨져 읽을 수 없을 때.
    """
    lowered = xml_bytes.lower()
    if any(marker in lowered for marker in UNSAFE_MARKERS):
        return []
    if not _is_utf8_feed(xml_bytes):
        return []
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        raise FeedError("XML 을 읽을 수 없다") from None
    items: list[dict[str, str]] = []
    for elem in root.iter():
        if _local(elem.tag) not in ITEM_TAGS:
            continue
        items.append(
            {
                "title": _text(elem, ("title",)),
                "link": _link(elem),
                "description": clean_text(_text(elem, ("description", "summary", "content"))),
                "pub_date": _text(elem, ("pubDate", "published", "updated")),
            }
        )
    return items


def fetch_feed(url: str, opener: Opener | None = None) -> bytes:
    """피드 주소를 받아 본문 바이트를 돌려준다. 1MB 를 넘으면 자른다.

    Args:
        url: 피드 주소(https 권장).
        opener: 요청 함수(테스트에서는 가짜를 넣는다). 없으면 urllib.

    Returns:
        응답 본문(최대 1MB).

    Raises:
        FeedError: 연결 · HTTP 오류 · 시간 초과.
    """

    def default(req: urllib.request.Request, timeout: float) -> bytes:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body: bytes = resp.read(MAX_BYTES)
        return body

    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    send = opener or default
    try:
        return send(request, TIMEOUT_S)[:MAX_BYTES]
    except urllib.error.HTTPError as exc:
        raise FeedError(f"HTTP {exc.code}") from None
    except (urllib.error.URLError, OSError, ValueError):
        raise FeedError("연결 실패") from None


def load_feed(
    feed_id: str,
    url: str,
    raw_dir: Path,
    fetch: Fetch | None,
    sleep: Callable[[float], None] = time.sleep,
) -> bytes:
    """같은 날 캐시가 있으면 읽고, 없으면 받아서 읽을 수 있을 때만 캐시에 쓴다.

    Args:
        feed_id: 피드 id(파일 이름이 된다).
        url: 피드 주소.
        raw_dir: 이 날짜의 원본 폴더.
        fetch: 주소 → 바이트 함수. None 이면 캐시만 쓴다(오프라인).
        sleep: 받은 뒤 쉬는 함수(피드 사이 1초).

    Returns:
        읽을 수 있는 피드 본문.

    Raises:
        FeedError: 받기 · 읽기 실패, 또는 오프라인인데 캐시가 없을 때.
    """
    path = raw_dir / f"{feed_id}.xml"
    if path.is_file():
        xml = path.read_bytes()
        parse_feed(xml)
        return xml
    if fetch is None:
        raise FeedError("오프라인 실행인데 원본이 없다")
    xml = fetch(url)
    sleep(PAUSE_S)
    parse_feed(xml)
    raw_dir.mkdir(parents=True, exist_ok=True)
    path.write_bytes(xml)
    return xml
