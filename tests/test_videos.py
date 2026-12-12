"""pipeline.videos — 영상 id · 길이 · 날짜 · 종류 · 관련성 · 병합 · 선별 · 검사."""

from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from pipeline.match import load_aliases
from pipeline.videos import (
    VIDEO_KINDS,
    approx_date,
    check_videos,
    classify_kind,
    detect_lang,
    merge_videos,
    parse_length,
    pick_reviews,
    to_video,
    video_id,
)

ROOT = Path(__file__).resolve().parents[1]
ALIASES = load_aliases(ROOT / "data" / "product_aliases.json")
TODAY = date(2026, 12, 11)


def _video(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": "AbCdEfGhIjK",
        "title": "레이밴 메타 솔직 후기",
        "channel": "가상채널",
        "channel_url": "https://www.youtube.com/@fakechannel",
        "published_approx": "2026-09-01",
        "seconds": 475,
        "kind": "review",
        "is_short": False,
        "lang": "ko",
        "product_ids": ["ray-ban-meta"],
        "found_at": "2026-12-01",
        "queries": ["레이밴 메타 리뷰"],
    }
    base.update(overrides)
    return base


def test_videos_video_id_from_watch_and_shorts() -> None:
    assert video_id("/watch?v=AbCdEfGhIjK&pp=xyz") == "AbCdEfGhIjK"
    assert video_id("/watch?v=AbCdEfGhIjK&t=336s") == "AbCdEfGhIjK"
    assert video_id("/shorts/AbCdEfGhIjK") == "AbCdEfGhIjK"


def test_videos_video_id_rejects_wrong_length_and_missing() -> None:
    assert video_id("/watch?v=short") is None
    assert video_id("/watch?v=AbCdEfGhIjKL") is None
    assert video_id(None) is None
    assert video_id("/channel/xyz") is None


def test_videos_parse_length_minutes_and_hours() -> None:
    assert parse_length("15:49") == 949
    assert parse_length("1:02:03") == 3723
    assert parse_length("0:45") == 45


def test_videos_parse_length_unknown_values_are_none() -> None:
    assert parse_length("LIVE") is None
    assert parse_length("") is None
    assert parse_length(None) is None
    assert parse_length("1:75") is None
    assert parse_length("0:00") is None


def test_videos_approx_date_units() -> None:
    assert approx_date("3일 전", TODAY) == "2026-12-08"
    assert approx_date("2주 전", TODAY) == "2026-11-27"
    assert approx_date("10개월 전", TODAY) == (TODAY - timedelta(days=300)).isoformat()
    assert approx_date("1년 전", TODAY) == (TODAY - timedelta(days=365)).isoformat()
    assert approx_date("5시간 전", TODAY) == TODAY.isoformat()


def test_videos_approx_date_accepts_streaming_prefix() -> None:
    assert approx_date("스트리밍 시간: 3개월 전", TODAY) == (TODAY - timedelta(days=90)).isoformat()


def test_videos_approx_date_none_for_views_or_empty() -> None:
    assert approx_date("273만", TODAY) is None
    assert approx_date("", TODAY) is None


@pytest.mark.parametrize(
    ("title", "is_short", "seconds", "expected"),
    [
        ("아무거나", True, 300, "short"),
        ("메타 레이밴 한 줄 평", False, 60, "short"),
        ("레이밴 메타 vs 오클리 메타", False, 600, "compare"),
        ("이븐 G2 대 로키드 글래스", False, 600, "compare"),
        ("두 제품 차이 정리", False, 600, "compare"),
        ("20대 추천 AI 안경 리뷰", False, 600, "review"),
        ("레이밴 메타 언박싱", False, 600, "unboxing"),
        ("레이밴 메타 솔직 후기", False, 600, "review"),
        ("Oakley Meta Review", False, 600, "review"),
        ("메타 신제품 발표 소식", False, 600, "news"),
        ("기타 영상", False, 600, "other"),
    ],
)
def test_videos_classify_kind_priority(
    title: str, is_short: bool, seconds: int | None, expected: str
) -> None:
    assert classify_kind(title, is_short, seconds) == expected
    assert expected in VIDEO_KINDS


def test_videos_detect_lang() -> None:
    assert detect_lang("레이밴 메타 리뷰") == "ko"
    assert detect_lang("Ray-Ban Meta review") == "en"
    assert detect_lang("Ray-Ban 메타") == "ko"
    assert detect_lang("🤖 ???") == "other"


def test_videos_to_video_keeps_relevant_long_video() -> None:
    raw = {
        "href": "/watch?v=AbCdEfGhIjK&t=10s",
        "title": "레이벤 메타 솔직 후기",
        "channel": "가상채널",
        "channelHref": "/@fakechannel",
        "meta": ["1.2만", "3개월 전"],
        "length": "7:55",
    }
    video = to_video(raw, False, ALIASES, TODAY)
    assert video is not None
    assert video["id"] == "AbCdEfGhIjK"
    assert video["product_ids"] == ["ray-ban-meta"]
    assert video["kind"] == "review"
    assert video["published_approx"] == (TODAY - timedelta(days=90)).isoformat()
    assert video["seconds"] == 475
    assert video["channel_url"] == "https://www.youtube.com/@fakechannel"
    assert video["lang"] == "ko"
    assert video["found_at"] == TODAY.isoformat()
    assert video["is_short"] is False


def test_videos_to_video_drops_unrelated_title() -> None:
    raw = {"href": "/watch?v=AbCdEfGhIjK", "title": "치과 전시회 안경 후기", "meta": []}
    assert to_video(raw, False, ALIASES, TODAY) is None


def test_videos_to_video_drops_excluded_word_without_product() -> None:
    raw = {"href": "/watch?v=AbCdEfGhIjK", "title": "AI 안경 먹방 리뷰", "meta": []}
    assert to_video(raw, False, ALIASES, TODAY) is None
    raw2 = {"href": "/watch?v=AbCdEfGhIjK", "title": "AI 안경 엑스리얼 비교", "meta": []}
    assert to_video(raw2, False, ALIASES, TODAY) is None


def test_videos_to_video_keeps_vr_word_when_product_matches() -> None:
    raw = {"href": "/watch?v=AbCdEfGhIjK", "title": "레이벤 메타 vs 퀘스트 3", "meta": []}
    video = to_video(raw, False, ALIASES, TODAY)
    assert video is not None
    assert video["product_ids"] == ["ray-ban-meta"]


def test_videos_to_video_drops_vr_word_without_product() -> None:
    raw = {"href": "/watch?v=AbCdEfGhIjK", "title": "AI 안경 VR 게임 후기", "meta": []}
    assert to_video(raw, False, ALIASES, TODAY) is None


def test_videos_to_video_short_has_no_channel_or_date() -> None:
    raw = {"href": "/shorts/AbCdEfGhIjK", "title": "레이밴 메타 한줄평"}
    video = to_video(raw, True, ALIASES, TODAY)
    assert video is not None
    assert video["kind"] == "short"
    assert video["channel"] is None
    assert video["channel_url"] is None
    assert video["published_approx"] is None
    assert video["seconds"] is None
    assert video["is_short"] is True


def test_videos_to_video_none_without_id_or_title() -> None:
    assert to_video({"href": "/channel/x", "title": "레이밴 메타"}, False, ALIASES, TODAY) is None
    assert to_video({"href": "/watch?v=AbCdEfGhIjK", "title": " "}, False, ALIASES, TODAY) is None


def test_videos_merge_keeps_first_found_and_first_date() -> None:
    old = _video(found_at="2026-12-01", published_approx="2026-09-01", queries=["A"])
    new = _video(found_at="2026-12-11", published_approx="2026-08-01", queries=["B", "A"])
    merged = merge_videos([old], [new])
    assert len(merged) == 1
    assert merged[0]["found_at"] == "2026-12-01"
    assert merged[0]["published_approx"] == "2026-09-01"
    assert merged[0]["queries"] == ["A", "B"]


def test_videos_merge_sorts_by_date_desc_with_none_last() -> None:
    a = _video(id="AAAAAAAAAAA", published_approx=None)
    b = _video(id="BBBBBBBBBBB", published_approx="2026-01-01")
    c = _video(id="CCCCCCCCCCC", published_approx="2026-06-01")
    merged = merge_videos([a, b], [c])
    assert [v["id"] for v in merged] == ["CCCCCCCCCCC", "BBBBBBBBBBB", "AAAAAAAAAAA"]


def test_videos_pick_reviews_filters_kind_short_and_product() -> None:
    videos = [
        _video(id="AAAAAAAAAA1", kind="news"),
        _video(id="AAAAAAAAAA2", is_short=True, kind="short"),
        _video(id="AAAAAAAAAA3", product_ids=["oakley-meta-hstn"]),
        _video(id="AAAAAAAAAA4", kind="unboxing", lang="en", channel="영문채널"),
        _video(id="AAAAAAAAAA5", kind="review", lang="ko", channel="한국채널"),
    ]
    picked = pick_reviews(videos, "ray-ban-meta")
    assert [v["id"] for v in picked] == ["AAAAAAAAAA5", "AAAAAAAAAA4"]


def test_videos_pick_reviews_caps_per_channel_and_count() -> None:
    videos = [
        _video(id=f"ID{i:09d}", channel="같은채널", published_approx=f"2026-0{i}-01")
        for i in range(1, 5)
    ]
    videos += [
        _video(id=f"OT{i:09d}", channel=f"채널{i}", published_approx="2025-12-01")
        for i in range(1, 7)
    ]
    picked = pick_reviews(videos, "ray-ban-meta", n=6)
    assert len(picked) == 6
    same = [v for v in picked if v["channel"] == "같은채널"]
    assert len(same) == 2
    assert pick_reviews(videos, "unknown-product") == []


def _products() -> list[dict[str, Any]]:
    return [{"id": "ray-ban-meta"}, {"id": "even-g2"}]


def test_videos_check_accepts_valid_rows() -> None:
    assert check_videos([_video()], _products()) == []


def test_videos_check_rejects_forbidden_and_extra_columns() -> None:
    errors = check_videos([_video(views=1234)], _products())
    assert any("views" in e for e in errors)
    errors2 = check_videos([_video(description="설명")], _products())
    assert any("description" in e for e in errors2)
    errors3 = check_videos([_video(thumbnail_url="https://example.com/x.jpg")], _products())
    assert any("thumbnail_url" in e for e in errors3)


def test_videos_check_rejects_bad_id_and_duplicates() -> None:
    assert check_videos([_video(id="short")], _products())
    errors = check_videos([_video(), _video()], _products())
    assert any("중복" in e for e in errors)


def test_videos_check_rejects_bad_enums_and_products() -> None:
    assert check_videos([_video(kind="random")], _products())
    assert check_videos([_video(lang="fr")], _products())
    assert check_videos([_video(product_ids=["no-such"])], _products())


def test_videos_check_rejects_bad_dates_seconds_and_title() -> None:
    assert check_videos([_video(published_approx="2026-13-01")], _products())
    assert check_videos([_video(published_approx="3일 전")], _products())
    assert check_videos([_video(seconds=0)], _products())
    assert check_videos([_video(seconds=True)], _products())
    assert check_videos([_video(title="<b>레이밴</b>")], _products())


def test_videos_check_accepts_none_optionals() -> None:
    row = _video(channel=None, channel_url=None, published_approx=None, seconds=None)
    assert check_videos([row], _products()) == []
