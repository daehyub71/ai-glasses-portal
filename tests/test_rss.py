"""pipeline.rss — RSS 2.0 · Atom 파싱, 원본 캐시 적재(가짜 가져오기)."""

from pathlib import Path

import pytest

from pipeline.news import kst_date
from pipeline.rss import FeedError, load_feed, parse_feed

RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>테스트</title>
<item><title>레이밴 메타 신제품 출시</title>
<link>https://news.example.com/a/1</link>
<description>&lt;b&gt;가격&lt;/b&gt; 299달러</description>
<pubDate>Fri, 11 Dec 2026 16:15:00 +0900</pubDate></item>
</channel></rss>"""

ATOM = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
<entry><title>AI 안경 팝업 열려</title>
<link rel="alternate" href="https://news.example.com/b/2"/>
<summary>체험존 운영</summary>
<updated>2026-12-10T23:30:00Z</updated></entry>
</feed>"""

DOCTYPE = """<?xml version="1.0"?>
<!DOCTYPE rss [<!ENTITY x "boom">]>
<rss version="2.0"><channel><item><title>&x;</title><link>https://a.com/1</link></item></channel></rss>"""


def test_parse_feed_reads_rss_items() -> None:
    items = parse_feed(RSS.encode("utf-8"))
    assert items == [
        {
            "title": "레이밴 메타 신제품 출시",
            "link": "https://news.example.com/a/1",
            "description": "가격 299달러",
            "pub_date": "Fri, 11 Dec 2026 16:15:00 +0900",
        }
    ]


def test_parse_feed_reads_atom_entries_with_href_and_updated() -> None:
    items = parse_feed(ATOM.encode("utf-8"))
    assert len(items) == 1
    assert items[0]["link"] == "https://news.example.com/b/2"
    assert items[0]["description"] == "체험존 운영"
    assert items[0]["pub_date"] == "2026-12-10T23:30:00Z"


def test_parse_feed_rejects_doctype_with_empty_list() -> None:
    assert parse_feed(DOCTYPE.encode("utf-8")) == []


def test_parse_feed_broken_xml_raises() -> None:
    with pytest.raises(FeedError):
        parse_feed(b"<rss><channel><item>")


def test_kst_date_handles_rfc822_and_iso() -> None:
    assert kst_date("Fri, 11 Dec 2026 16:15:00 +0900") == "2026-12-11"
    assert kst_date("2026-12-10T23:30:00Z") == "2026-12-11"
    assert kst_date("어제") is None


def test_load_feed_fetches_once_then_reads_cache(tmp_path: Path) -> None:
    calls: list[str] = []

    def fetch(url: str) -> bytes:
        calls.append(url)
        return RSS.encode("utf-8")

    raw = tmp_path / "2026-12-11"
    pauses: list[float] = []
    assert load_feed("bloter", "https://x.test/f.xml", raw, fetch, pauses.append) == RSS.encode()
    load_feed("bloter", "https://x.test/f.xml", raw, fetch, pauses.append)
    assert calls == ["https://x.test/f.xml"]
    assert (raw / "bloter.xml").is_file()
    assert pauses == [1.0]


def test_load_feed_does_not_cache_broken_xml(tmp_path: Path) -> None:
    raw = tmp_path / "d"
    with pytest.raises(FeedError):
        load_feed("bad", "https://x.test/bad", raw, lambda u: b"<rss><channel>", lambda s: None)
    assert not (raw / "bad.xml").exists()


def test_load_feed_offline_without_cache_raises(tmp_path: Path) -> None:
    with pytest.raises(FeedError):
        load_feed("none", "https://x.test/none", tmp_path, None, lambda s: None)


RSS_BODY = (
    '<rss version="2.0"><channel><item><title>제목</title>'
    "<link>https://x.test/1</link><description>본문</description>"
    "<pubDate>Fri, 11 Dec 2026 16:15:00 +0900</pubDate></item></channel></rss>"
)


def test_parse_feed_rejects_utf16_bom_feed() -> None:
    """UTF-16 BOM 이 붙은 피드는 바이트 검사를 피하므로 읽지 않는다(빈 목록)."""
    assert parse_feed(RSS_BODY.encode("utf-16")) == []


def test_parse_feed_rejects_utf16_le_without_bom() -> None:
    """BOM 없이 `<` 가 NUL 과 번갈아 오는 UTF-16 LE 도 거부한다."""
    raw = ('<?xml version="1.0"?>' + RSS_BODY).encode("utf-16-le")
    assert parse_feed(raw) == []


def test_parse_feed_rejects_non_utf8_declared_encoding() -> None:
    """XML 선언이 euc-kr 이면 읽지 않는다(대소문자 무시)."""
    raw = ('<?xml version="1.0" encoding="EUC-KR"?>' + RSS_BODY).encode("euc-kr")
    assert parse_feed(raw) == []


def test_parse_feed_accepts_utf8_declaration_in_any_case() -> None:
    """선언이 UTF-8(대문자 포함)이면 정상으로 읽는다."""
    raw = ('<?xml version="1.0" encoding="UTF-8"?>' + RSS_BODY).encode("utf-8")
    items = parse_feed(raw)
    assert [item["title"] for item in items] == ["제목"]


def test_parse_feed_accepts_feed_without_encoding_declaration() -> None:
    """선언이 없으면 UTF-8 로 보고 읽는다."""
    items = parse_feed(RSS_BODY.encode("utf-8"))
    assert [item["link"] for item in items] == ["https://x.test/1"]
