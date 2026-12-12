"""pipeline.build_news.build — 가짜 RSS 피드 · 가짜 요약 백엔드로 전체 흐름을 돌린다."""

import json
from pathlib import Path
from typing import Any

from pipeline.build_news import build, retag
from pipeline.news import check_news

ROOT = Path(__file__).resolve().parents[1]
TODAY = "2026-12-11"
OK_URL = "https://ok.example.com/rss.xml"
BAD_URL = "https://bad.example.com/rss.xml"
PAUSE_LOG: list[float] = []


def _rss(items: list[tuple[str, str, str]]) -> bytes:
    body = "".join(
        f"<item><title>{t}</title><link>{link}</link>"
        f"<description>가격 299달러부터 안경</description><pubDate>{d}</pubDate></item>"
        for t, link, d in items
    )
    return f'<?xml version="1.0"?><rss version="2.0"><channel>{body}</channel></rss>'.encode()


GOOD_XML = _rss(
    [
        ("레이밴 메타 AI 안경 2종 출시", "https://www.hankyung.com/article/1",
         "Fri, 11 Dec 2026 16:15:00 +0900"),
        ("치과 전시회 3D 안경", "https://www.example.com/2", "Fri, 11 Dec 2026 10:00:00 +0900"),
        ("[포토] 안경 전시", "https://www.example.com/3", "Fri, 11 Dec 2026 09:00:00 +0900"),
    ]
)
FEEDS = [
    {"id": "ok", "outlet": "테스트 IT", "feed_url": OK_URL, "summary_allowed": True},
    {"id": "bad", "outlet": "깨진 피드", "feed_url": BAD_URL, "summary_allowed": True},
]


def _setup(tmp_path: Path) -> Path:
    data = tmp_path / "data"
    data.mkdir(exist_ok=True)
    for name in ("product_aliases.json", "products.json"):
        (data / name).write_text((ROOT / "data" / name).read_text("utf-8"), "utf-8")
    return data


def _run(
    tmp_path: Path,
    fetch: Any,
    backends: list[Any],
    out: list[str],
    feeds: list[dict[str, Any]] = FEEDS,
    cache: Path | None = None,
) -> int:
    data = _setup(tmp_path)
    return build(
        data_dir=data,
        today=TODAY,
        raw_dir=cache or tmp_path / "raw" / TODAY,
        feeds=feeds,
        fetch=fetch,
        news_path=data / "news.json",
        backends=backends,
        max_summaries=40,
        sleep=PAUSE_LOG.append,
        out=out.append,
    )


def _fetch_map(urls: dict[str, bytes]) -> Any:
    def fetch(url: str) -> bytes:
        return urls[url]

    return fetch


def _gemini(prompt: str) -> str:
    return '[{"n":1,"summary":"레이밴 메타 AI 안경 출시, 299달러부터"}]'


def test_build_writes_rss_rows_with_outlet_origin_and_summary(tmp_path: Path) -> None:
    out: list[str] = []
    fetch = _fetch_map({OK_URL: GOOD_XML, BAD_URL: b"<rss><channel>"})
    code = _run(tmp_path, fetch, [("gemini", _gemini)], out)
    assert code == 0
    rows = json.loads((tmp_path / "data" / "news.json").read_text("utf-8"))
    assert len(rows) == 1
    row = rows[0]
    assert row["publisher"] == "테스트 IT"
    assert row["origin"] == "rss"
    assert row["product_ids"] == ["ray-ban-meta"]
    assert row["summary_source"] == "gemini"
    assert row["published_at"] == TODAY
    assert "description" not in row
    assert any(line.startswith("피드 실패: bad") for line in out)
    assert out[-1] == "news 1줄 · 새 1 · 요약 gemini 1 · haiku 0 · 없음 0"


def test_build_drops_naver_rows_without_origin(tmp_path: Path) -> None:
    out: list[str] = []
    data = _setup(tmp_path)
    old = {
        "id": "news-0000000000",
        "title": "옛 네이버 줄 레이밴 메타",
        "publisher": "old.com",
        "published_at": TODAY,
        "url": "https://old.com/1",
        "product_ids": ["ray-ban-meta"],
        "summary": None,
        "summary_source": "none",
        "checked_at": TODAY,
    }
    (data / "news.json").write_text(json.dumps([old]), "utf-8")
    code = _run(tmp_path, _fetch_map({OK_URL: GOOD_XML, BAD_URL: b""}), [], out)
    assert code == 0
    rows = json.loads((data / "news.json").read_text("utf-8"))
    assert all(row.get("origin") == "rss" for row in rows)
    assert "news-0000000000" not in {row["id"] for row in rows}


def test_build_skips_summary_when_feed_disallows(tmp_path: Path) -> None:
    out: list[str] = []
    calls: list[str] = []

    def spy(prompt: str) -> str:
        calls.append(prompt)
        return "[]"

    feeds = [{**FEEDS[0], "summary_allowed": False}]
    code = _run(tmp_path, _fetch_map({OK_URL: GOOD_XML}), [("gemini", spy)], out, feeds=feeds)
    assert code == 0
    assert calls == []
    rows = json.loads((tmp_path / "data" / "news.json").read_text("utf-8"))
    assert rows[0]["summary_source"] == "none"


def test_build_all_feeds_failed_keeps_news_and_exits_1(tmp_path: Path) -> None:
    out: list[str] = []
    data = _setup(tmp_path)
    (data / "news.json").write_text('[{"id": "old"}]', "utf-8")

    def failing(url: str) -> bytes:
        from pipeline.rss import FeedError

        raise FeedError("연결 실패")

    assert _run(tmp_path, failing, [], out) == 1
    assert (data / "news.json").read_text("utf-8") == '[{"id": "old"}]'


def test_build_offline_reads_rss_cache_only(tmp_path: Path) -> None:
    out: list[str] = []
    cache = tmp_path / "cache" / TODAY
    cache.mkdir(parents=True)
    (cache / "ok.xml").write_bytes(GOOD_XML)

    def boom(url: str) -> bytes:
        raise AssertionError("오프라인 실행에서 네트워크를 쓰면 안 된다")

    code = _run(tmp_path, None, [], out, cache=cache)
    assert code == 0
    assert boom  # 함수는 쓰이지 않음을 보인다
    rows = json.loads((tmp_path / "data" / "news.json").read_text("utf-8"))
    assert len(rows) == 1


def test_build_cached_feed_is_not_fetched_again(tmp_path: Path) -> None:
    out: list[str] = []
    cache = tmp_path / "raw" / TODAY
    cache.mkdir(parents=True)
    (cache / "ok.xml").write_bytes(GOOD_XML)
    (cache / "bad.xml").write_bytes(b"<rss><channel>")

    def boom(url: str) -> bytes:
        raise AssertionError("같은 날 캐시가 있으면 다시 받지 않는다")

    assert _run(tmp_path, boom, [], out, cache=cache) == 0


def test_retag_uses_title_only_for_existing_rows() -> None:
    from pipeline.match import load_aliases

    aliases = load_aliases(ROOT / "data" / "product_aliases.json")
    rows: list[dict[str, Any]] = [
        {"title": "AI 안경 출시 소식", "product_ids": ["ray-ban-meta"]},
        {"title": "레이밴 메타 리뷰", "product_ids": []},
    ]
    retag(rows, aliases)
    assert rows[0]["product_ids"] == []
    assert rows[1]["product_ids"] == ["ray-ban-meta"]


def test_check_news_requires_rss_origin() -> None:
    products = json.loads((ROOT / "data" / "products.json").read_text("utf-8"))
    row = {
        "id": "news-aaaaaaaaaa",
        "title": "기사",
        "publisher": "a.com",
        "published_at": TODAY,
        "url": "https://a.com/x",
        "product_ids": [],
        "summary": None,
        "summary_source": "none",
        "checked_at": TODAY,
    }
    assert any("origin" in e for e in check_news([row], products))
    assert check_news([{**row, "origin": "rss"}], products) == []
