"""pipeline.news — 뉴스 줄 만들기 · 합치기 · 검사(순수 함수)."""

import pathlib

from pipeline.match import load_aliases
from pipeline.news import check_news, clean_text, merge_news, to_news

_ROOT = pathlib.Path(__file__).resolve().parents[1]
ALIASES = load_aliases(_ROOT / "data" / "product_aliases.json")
PRODUCTS = [{"id": "ray-ban-meta"}, {"id": "even-g2"}, {"id": "rokid-glasses"}]
TODAY = "2026-12-11"


def _item(
    title: str, desc: str = "", link: str = "https://www.hankyung.com/article/1"
) -> dict[str, str]:
    return {
        "title": title,
        "originallink": link,
        "link": "https://n.news.naver.com/mnews/article/015/1",
        "description": desc,
        "pubDate": "Fri, 11 Dec 2026 16:15:00 +0900",
    }


def test_clean_text_removes_tags_and_entities() -> None:
    assert clean_text("<b>AI</b> 안경&quot;  출시 ") == 'AI 안경" 출시'


def test_to_news_builds_row_from_title_with_product() -> None:
    row = to_news(_item("<b>레이밴</b> 메타 신제품 출시"), ALIASES, TODAY)
    assert row is not None
    assert row["title"] == "레이밴 메타 신제품 출시"
    assert row["publisher"] == "hankyung.com"
    assert row["published_at"] == "2026-12-11"
    assert row["url"] == "https://www.hankyung.com/article/1"
    assert row["product_ids"] == ["ray-ban-meta"]
    assert row["id"].startswith("news-") and len(row["id"]) == len("news-") + 10


def test_to_news_keeps_topic_title_without_product() -> None:
    row = to_news(_item("AI 안경 시장 커진다"), ALIASES, TODAY)
    assert row is not None
    assert row["product_ids"] == []


def test_to_news_drops_description_only_mention() -> None:
    assert to_news(_item("신제품 발표 행사 열려", "레이밴 메타도 전시"), ALIASES, TODAY) is None


def test_to_news_uses_link_when_originallink_empty_and_rejects_other_schemes() -> None:
    row = to_news(_item("AI 안경 후기", link=""), ALIASES, TODAY)
    assert row is not None
    assert row["url"] == "https://n.news.naver.com/mnews/article/015/1"
    assert to_news(_item("AI 안경 후기", link="ftp://x.example/a"), ALIASES, TODAY) is None


def test_to_news_strips_mobile_and_www_prefix() -> None:
    row = to_news(_item("AI 안경 후기", link="https://m.example.co.kr/a"), ALIASES, TODAY)
    assert row is not None
    assert row["publisher"] == "example.co.kr"


def test_to_news_drops_future_dated_item() -> None:
    item = _item("AI 안경 후기")
    item["pubDate"] = "Mon, 14 Dec 2026 09:00:00 +0900"
    assert to_news(item, ALIASES, TODAY) is None


def _row(news_id: str, title: str, published: str, **extra: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": news_id,
        "title": title,
        "publisher": "a.com",
        "published_at": published,
        "url": "https://a.com/" + news_id,
        "product_ids": [],
        "summary": None,
        "summary_source": "none",
        "checked_at": published,
        "origin": "rss",
    }
    base.update(extra)
    return base


def test_merge_keeps_existing_summary_and_sorts_desc() -> None:
    existing = [
        _row("news-aaaaaaaaaa", "옛 기사", "2026-12-09", summary="요약", summary_source="haiku")
    ]
    new = [
        {
            "id": "news-aaaaaaaaaa",
            "title": "옛 기사",
            "publisher": "a.com",
            "published_at": "2026-12-09",
            "url": "https://a.com/x",
            "product_ids": [],
        },
        {
            "id": "news-bbbbbbbbbb",
            "title": "새 기사",
            "publisher": "b.com",
            "published_at": "2026-12-10",
            "url": "https://b.com/y",
            "product_ids": ["even-g2"],
        },
    ]
    merged = merge_news(existing, new, TODAY)  # type: ignore[arg-type]
    assert [r["id"] for r in merged] == ["news-bbbbbbbbbb", "news-aaaaaaaaaa"]
    old = merged[1]
    assert old["summary"] == "요약" and old["summary_source"] == "haiku"
    assert merged[0]["summary"] is None and merged[0]["summary_source"] == "none"


def test_merge_keeps_only_earliest_of_same_title() -> None:
    new = [
        {
            "id": "news-cccccccccc",
            "title": "AI 안경 출시!",
            "publisher": "x.com",
            "published_at": "2026-12-10",
            "url": "https://x.com/1",
            "product_ids": [],
        },
        {
            "id": "news-dddddddddd",
            "title": "AI  안경 출시",
            "publisher": "y.com",
            "published_at": "2026-12-09",
            "url": "https://y.com/1",
            "product_ids": [],
        },
    ]
    merged = merge_news([], new, TODAY)  # type: ignore[arg-type]
    assert [r["id"] for r in merged] == ["news-dddddddddd"]


def test_merge_drops_rows_older_than_keep_days_and_caps_size() -> None:
    new = [
        {
            "id": "news-eeeeeeeeee",
            "title": "오래된 기사",
            "publisher": "x.com",
            "published_at": "2026-10-01",
            "url": "https://x.com/o",
            "product_ids": [],
        },
        {
            "id": "news-ffffffffff",
            "title": "최근 기사 하나",
            "publisher": "x.com",
            "published_at": "2026-12-10",
            "url": "https://x.com/r",
            "product_ids": [],
        },
        {
            "id": "news-gggggggggg",
            "title": "최근 기사 둘",
            "publisher": "x.com",
            "published_at": "2026-12-09",
            "url": "https://x.com/s",
            "product_ids": [],
        },
    ]
    merged = merge_news([], new, TODAY, keep_days=45, max_items=1)  # type: ignore[arg-type]
    assert [r["id"] for r in merged] == ["news-ffffffffff"]


def test_check_news_passes_valid_rows() -> None:
    rows = [
        _row(
            "news-aaaaaaaaaa",
            "기사",
            "2026-12-10",
            product_ids=["even-g2"],
            summary="이븐 G2 출시 소식",
            summary_source="gemini",
        )
    ]
    assert check_news(rows, PRODUCTS) == []  # type: ignore[arg-type]


def test_check_news_flags_bad_fields() -> None:
    rows = [
        _row("bad-id", "기사", "2026-12-10"),
        _row("news-aaaaaaaaaa", "기사", "2026-13-10"),
        _row("news-bbbbbbbbbb", "기사", "2026-12-10", product_ids=["unknown"]),
        _row("news-cccccccccc", "기사", "2026-12-10", url="javascript:alert(1)"),
        _row("news-dddddddddd", "기사", "2026-12-10", summary="줄\n바꿈", summary_source="haiku"),
        _row("news-eeeeeeeeee", "기사", "2026-12-10", summary="<b>x</b>", summary_source="haiku"),
        _row("news-ffffffffff", "기사", "2026-12-10", summary="가" * 91, summary_source="haiku"),
        _row("news-gggggggggg", "기사", "2026-12-10", summary="요약", summary_source="openai"),
        _row("news-hhhhhhhhhh", "기사", "2026-12-10", description="본문"),
        _row("news-hhhhhhhhhh", "기사", "2026-12-10"),
    ]
    errors = check_news(rows, PRODUCTS)  # type: ignore[arg-type]
    text = "\n".join(errors)
    for needle in (
        "id",
        "날짜",
        "product_ids",
        "url",
        "줄",
        "<",
        "90",
        "summary_source",
        "description",
        "중복",
    ):
        assert needle in text, needle


def test_to_news_tags_products_from_title_only() -> None:
    row = to_news(_item("AI 안경 출시 소식", "레이밴 메타와 비교"), ALIASES, TODAY)
    assert row is not None
    assert row["product_ids"] == []


def test_to_news_drops_comparison_site_url() -> None:
    assert (
        to_news(_item("AI 안경 최저가", link="https://prod.danawa.com/x"), ALIASES, TODAY) is None
    )
    assert to_news(_item("AI 안경 최저가", link="https://www.enuri.com/x"), ALIASES, TODAY) is None
