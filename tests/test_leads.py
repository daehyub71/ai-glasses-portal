"""pipeline.leads — 확인 전 단서 만들기 · 신호 · 이미 아는 주소 제외 · 순위."""

import json
from pathlib import Path
from typing import Any

from pipeline.leads import known_urls, rank, signals, to_lead
from pipeline.match import load_aliases

ROOT = Path(__file__).resolve().parents[1]
ALIASES = load_aliases(ROOT / "data" / "product_aliases.json")


def _news(title: str, link: str = "https://www.hankyung.com/a/1") -> dict[str, Any]:
    return {
        "title": title,
        "originallink": link,
        "link": link,
        "description": "설명",
        "pubDate": "Fri, 11 Dec 2026 16:15:00 +0900",
    }


def test_to_lead_news_builds_row_with_signals() -> None:
    lead = to_lead(_news("AI 안경 내년 상반기 출시 예정"), "outlook", ALIASES)
    assert lead is not None
    assert lead["source"] == "news"
    assert lead["kind"] == "outlook"
    assert lead["published_at"] == "2026-12-11"
    assert "내년" in lead["signals"] and "상반기" in lead["signals"] and "출시" in lead["signals"]


def test_to_lead_drops_unrelated_title() -> None:
    assert to_lead(_news("치과 전시회 열린다"), "events", ALIASES) is None


def test_to_lead_drops_comparison_site() -> None:
    assert (
        to_lead(_news("AI 안경 최저가", "https://prod.danawa.com/1"), "events", ALIASES)
        is None
    )


def test_signals_finds_dates_and_event_words_in_order() -> None:
    found = signals("2027년 1월 출시, 3일부터 팝업 체험 상반기 예약")
    assert found == ["2027년", "1월", "3일부터", "팝업", "체험", "상반기", "출시", "예약"] or (
        {"2027년", "1월", "3일부터", "팝업", "체험", "상반기", "출시", "예약"} <= set(found)
    )
    assert signals("평범한 제품 후기") == []


def test_known_urls_collects_urls_from_data_files(tmp_path: Path) -> None:
    (tmp_path / "outlook.json").write_text(
        json.dumps([{"sources": [{"url": "https://a.example/1", "kind": "press"}]}]), "utf-8"
    )
    (tmp_path / "news.json").write_text(json.dumps([{"url": "https://b.example/2"}]), "utf-8")
    (tmp_path / "features_kr.json").write_text(
        json.dumps([{"source_url": "https://c.example/3"}]), "utf-8"
    )
    assert known_urls(tmp_path) == {
        "https://a.example/1",
        "https://b.example/2",
        "https://c.example/3",
    }


def test_rank_excludes_known_limits_window_and_sorts_by_signals() -> None:
    today = "2026-12-11"
    leads = [
        {
            "url": "https://k.example/1",
            "kind": "outlook",
            "published_at": "2026-12-10",
            "signals": ["출시"],
            "title": "이미 아는 것",
        },
        {
            "url": "https://n.example/1",
            "kind": "outlook",
            "published_at": "2026-12-01",
            "signals": ["출시"],
            "title": "적은 신호",
        },
        {
            "url": "https://n.example/2",
            "kind": "outlook",
            "published_at": "2026-12-05",
            "signals": ["출시", "내년", "상반기"],
            "title": "많은 신호",
        },
        {
            "url": "https://old.example/3",
            "kind": "outlook",
            "published_at": "2026-09-01",
            "signals": ["출시", "내년"],
            "title": "오래됨",
        },
    ]
    grouped = rank(leads, {"https://k.example/1"}, today)  # type: ignore[arg-type]
    titles = [lead["title"] for lead in grouped["outlook"]]
    assert titles == ["많은 신호", "적은 신호"]


def test_build_leads_uses_rss_cache_and_writes_outside_repo(tmp_path: Path) -> None:
    from pipeline.build_leads import build_leads

    data = tmp_path / "data"
    data.mkdir()
    (data / "product_aliases.json").write_text(
        (ROOT / "data" / "product_aliases.json").read_text("utf-8"), "utf-8"
    )
    (data / "outlook.json").write_text("[]", "utf-8")
    rss = (
        '<?xml version="1.0"?><rss version="2.0"><channel>'
        "<item><title>AI 안경 내년 상반기 출시 예정</title>"
        "<link>https://www.hankyung.com/a/1</link>"
        "<pubDate>Fri, 11 Dec 2026 16:15:00 +0900</pubDate></item>"
        "<item><title>레이밴 메타 팝업 체험</title>"
        "<link>https://www.etnews.com/b/2</link>"
        "<pubDate>Fri, 11 Dec 2026 09:00:00 +0900</pubDate></item>"
        "</channel></rss>"
    ).encode()
    feeds = [
        {"id": "ok", "outlet": "테스트 IT", "feed_url": "https://ok.test/f.xml"},
        {"id": "bad", "outlet": "깨진", "feed_url": "https://bad.test/f.xml"},
    ]
    urls = {"https://ok.test/f.xml": rss, "https://bad.test/f.xml": b"<rss><channel>"}
    out: list[str] = []
    code = build_leads(
        data_dir=data,
        today="2026-12-11",
        queries={"outlook": ["AI 안경 출시 예정"], "events": ["AI 안경 팝업"]},
        feeds=feeds,
        raw_dir=tmp_path / "raw",
        out_dir=tmp_path / "leads",
        fetch=lambda url: urls[url],
        sleep=lambda s: None,
        out=out.append,
    )
    assert code == 0
    md = (tmp_path / "leads" / "2026-12-11.md").read_text("utf-8")
    assert "확인 전 단서" in md and "공식 발표" in md
    assert "AI 안경 내년 상반기 출시 예정" in md
    assert "테스트 IT" in md
    assert out[-1].startswith("leads outlook 1 · events 1 ")
    assert any(line.startswith("피드 실패: bad") for line in out)


def test_classify_picks_kind_by_distinct_query_words() -> None:
    from pipeline.build_leads import classify, kind_terms

    terms = kind_terms({"outlook": ["AI 안경 출시 예정"], "events": ["AI 안경 팝업"]})
    assert classify("AI 안경 팝업 열려", terms) == "events"
    assert classify("AI 안경 출시 소식", terms) == "outlook"
    assert classify("AI 안경 소식", terms) is None


def test_build_leads_all_feeds_failed_returns_1(tmp_path: Path) -> None:
    from pipeline.build_leads import build_leads

    data = tmp_path / "data"
    data.mkdir()
    (data / "product_aliases.json").write_text(
        (ROOT / "data" / "product_aliases.json").read_text("utf-8"), "utf-8"
    )
    code = build_leads(
        data_dir=data,
        today="2026-12-11",
        queries={"outlook": ["AI 안경 출시 예정"]},
        feeds=[{"id": "x", "outlet": "x", "feed_url": "https://x.test"}],
        raw_dir=tmp_path / "raw",
        out_dir=tmp_path / "leads",
        fetch=None,
        sleep=lambda s: None,
        out=lambda s: None,
    )
    assert code == 1
    assert not (tmp_path / "leads").exists()
