"""M4 독립 검증 지적 — 영상 길이 · 병합 · 종류 · 리뷰 선별 · 검사 · 데이터 폴더."""

import json
from datetime import date
from pathlib import Path
from typing import Any

from pipeline.match import load_aliases
from pipeline.videos import (
    check_videos,
    classify_kind,
    merge_videos,
    parse_length,
    pick_reviews,
)

ROOT = Path(__file__).resolve().parents[1]
ALIASES = load_aliases(ROOT / "data" / "product_aliases.json")


def _v(**kw: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": "AbCdEfGhIjK",
        "title": "레이밴 메타 솔직 후기",
        "channel": "가상채널",
        "channel_url": "https://www.youtube.com/@fake",
        "published_approx": "2026-09-01",
        "seconds": 475,
        "kind": "review",
        "is_short": False,
        "lang": "ko",
        "product_ids": ["ray-ban-meta"],
        "found_at": "2026-12-01",
        "queries": ["q1"],
    }
    base.update(kw)
    return base


def test_parse_length_doubled_text_reads_one_half() -> None:
    assert parse_length("45:5445:54") == 45 * 60 + 54
    assert parse_length("15:49 15:49") == 15 * 60 + 49
    assert parse_length("15:49\n15:49") == 15 * 60 + 49


def test_merge_keeps_known_values_when_later_is_none() -> None:
    prev = _v(seconds=None, channel=None, channel_url=None, is_short=False, kind="other")
    later = _v(seconds=None, channel="새채널", channel_url="https://www.youtube.com/@new")
    merged = merge_videos([prev], [later])[0]
    assert merged["channel"] == "새채널"
    assert merged["seconds"] is None


def test_merge_recomputes_short_flag_and_kind_from_seconds() -> None:
    short_seen = _v(is_short=True, seconds=None, kind="short", channel=None, channel_url=None)
    long_seen = _v(is_short=False, seconds=475, kind="review")
    merged = merge_videos([short_seen], [long_seen])[0]
    assert merged["is_short"] is False
    assert merged["kind"] == "review"


def test_merge_keeps_short_flag_when_length_unknown() -> None:
    a = _v(is_short=True, seconds=None, kind="short")
    b = _v(is_short=False, seconds=None, kind="other")
    merged = merge_videos([a], [b])[0]
    assert merged["is_short"] is True
    assert merged["kind"] == "short"


def test_classify_review_words_added() -> None:
    assert classify_kind("레이밴 메타 한 달 써봤어요", False, 600) == "review"
    assert classify_kind("AI 안경 실사용 소감", False, 600) == "review"


def test_classify_compare_and_unboxing_word_rules() -> None:
    assert classify_kind("중국 차이나 AI 안경 소개", False, 600) != "compare"
    assert classify_kind("20대가 쓰는 AI 안경", False, 600) == "other"
    assert classify_kind("레이밴 메타 대 오클리 메타", False, 600) == "compare"
    assert classify_kind("미개봉 AI 안경 보관", False, 600) != "unboxing"
    assert classify_kind("개봉박두 AI 안경", False, 600) != "unboxing"


def test_classify_news_word_excludes_unreleased() -> None:
    assert classify_kind("AI 안경 미공개 디자인", False, 600) == "other"


def test_classify_news_channel_turns_short_review_into_news() -> None:
    assert classify_kind("레이밴 메타 리뷰", False, 150, channel="YTN 뉴스") == "news"
    assert classify_kind("레이밴 메타 리뷰", False, 600, channel="YTN 뉴스") == "review"
    assert classify_kind("레이밴 메타 리뷰", False, 150, channel="가상채널") == "review"


def test_pick_reviews_solo_first_then_kind_order() -> None:
    solo_compare = _v(
        id="SoloCompare1",
        kind="compare",
        product_ids=["ray-ban-meta"],
        published_approx="2026-01-01",
        channel="A",
    )
    multi_review = _v(
        id="MultiReview1",
        kind="review",
        product_ids=["ray-ban-meta", "rokid-glasses"],
        published_approx="2026-12-01",
        channel="B",
    )
    solo_review = _v(
        id="SoloReview1",
        kind="review",
        product_ids=["ray-ban-meta"],
        published_approx="2026-02-01",
        channel="C",
    )
    picked = pick_reviews([solo_compare, multi_review, solo_review], "ray-ban-meta")
    assert [v["id"] for v in picked] == ["SoloReview1", "SoloCompare1", "MultiReview1"]


def test_pick_reviews_excludes_short_and_under_180_seconds() -> None:
    short_len = _v(id="Short000001", seconds=170)
    long_one = _v(id="Long0000001", seconds=400)
    assert [v["id"] for v in pick_reviews([short_len, long_one], "ray-ban-meta")] == ["Long0000001"]


def test_check_videos_rejects_angle_brackets_and_bad_channel_url() -> None:
    row = _v(title="<b>레이밴</b>", channel="<x>")
    errors = check_videos([row], [{"id": "ray-ban-meta"}])
    assert any("title" in e for e in errors)
    assert any("channel" in e and "<" in e for e in errors)
    bad_url = _v(channel_url="https://www.youtube.com/@a b")
    assert any("channel_url" in e for e in check_videos([bad_url], [{"id": "ray-ban-meta"}]))
    assert check_videos([_v()], [{"id": "ray-ban-meta"}]) == []


def test_build_videos_uses_given_data_dir(tmp_path: Path) -> None:
    from pipeline.build_videos import raw_path, run

    data = tmp_path / "data"
    data.mkdir()
    (data / "product_aliases.json").write_text(
        json.dumps({"topic": ["테스트주제"], "products": {}, "companies": []}, ensure_ascii=False),
        encoding="utf-8",
    )
    (data / "video_queries.json").write_text(json.dumps(["테스트주제 영상"]), encoding="utf-8")
    raw_root = tmp_path / "raw"
    today = date(2026, 12, 11)
    path = raw_path(raw_root, today, "테스트주제 영상")
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps(
            {
                "vids": [
                    {
                        "href": "/watch?v=AbCdEfGhIjK",
                        "title": "테스트주제 소개",
                        "length": "5:00",
                        "meta": ["3일 전"],
                    }
                ],
                "shorts": [],
            }
        ),
        encoding="utf-8",
    )
    assert run(data, raw_root, today, None, offline=True) == 0
    saved = json.loads((data / "videos.json").read_text(encoding="utf-8"))
    assert [v["id"] for v in saved] == ["AbCdEfGhIjK"]
