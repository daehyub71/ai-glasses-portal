"""pipeline.trends — 묶음 나누기 · 척도 맞추기 · 파일 모양 검사(순수 함수)."""

from typing import Any

import pytest

from pipeline.trends import (
    check_trend_queries,
    check_trends,
    make_batches,
    merge_batches,
    to_trends,
)

QUERIES: dict[str, Any] = {
    "anchor": {"id": "_topic", "name": "AI 안경(전체)", "keywords": ["AI 안경", "스마트 안경"]},
    "groups": [{"id": f"p{i}", "name": f"제품 {i}", "keywords": [f"제품{i}"]} for i in range(8)],
}


def _resp(series: dict[str, list[tuple[str, float]]]) -> dict[str, Any]:
    """테스트용 응답 객체(지어낸 숫자)를 만든다."""
    return {
        "results": [
            {
                "title": title,
                "keywords": [title],
                "data": [{"period": p, "ratio": r} for p, r in points],
            }
            for title, points in series.items()
        ]
    }


def test_make_batches_puts_anchor_first_in_each_batch() -> None:
    batches = make_batches(QUERIES, size=4)
    assert len(batches) == 2
    assert [g["groupName"] for g in batches[0]] == ["_topic", "p0", "p1", "p2", "p3"]
    assert [g["groupName"] for g in batches[1]] == ["_topic", "p4", "p5", "p6", "p7"]
    assert batches[1][0]["keywords"] == ["AI 안경", "스마트 안경"]


def test_make_batches_partial_last_batch() -> None:
    queries = {"anchor": QUERIES["anchor"], "groups": QUERIES["groups"][:5]}
    batches = make_batches(queries)
    assert [len(b) for b in batches] == [5, 2]
    assert batches[1][0]["groupName"] == "_topic"
    assert batches[1][1]["groupName"] == "p4"


def test_make_batches_rejects_size_over_four() -> None:
    with pytest.raises(ValueError):
        make_batches(QUERIES, size=5)


def test_merge_batches_scales_to_first_batch_and_rescales_max_to_100() -> None:
    # 묶음 1 기준합 40, 묶음 2 기준합 20 → 묶음 2 값에 2배
    first = _resp(
        {
            "_topic": [("2026-12-01", 10), ("2026-12-08", 30)],
            "p0": [("2026-12-01", 5), ("2026-12-08", 15)],
        }
    )
    second = _resp(
        {
            "_topic": [("2026-12-01", 10), ("2026-12-08", 10)],
            "p4": [("2026-12-01", 4), ("2026-12-08", 6)],
        }
    )
    merged = merge_batches([first, second], "_topic")
    # 전체 최댓값 30 → 100 기준. 소수 넷째 자리 반올림.
    assert merged["_topic"] == [
        {"period": "2026-12-01", "ratio": 33.3333},
        {"period": "2026-12-08", "ratio": 100.0},
    ]
    assert merged["p0"] == [
        {"period": "2026-12-01", "ratio": 16.6667},
        {"period": "2026-12-08", "ratio": 50.0},
    ]
    assert merged["p4"] == [
        {"period": "2026-12-01", "ratio": 26.6667},
        {"period": "2026-12-08", "ratio": 40.0},
    ]


def test_merge_batches_rounds_ratio_to_four_decimals() -> None:
    # 1/3 × 100 = 33.33333… → 넷째 자리 33.3333 (둘째 자리였다면 33.33)
    only = _resp({"_topic": [("2026-12-01", 1), ("2026-12-08", 3)], "p0": [("2026-12-01", 1)]})
    merged = merge_batches([only], "_topic")
    assert merged["p0"] == [{"period": "2026-12-01", "ratio": 33.3333}]


def test_merge_batches_scale_uses_only_periods_common_to_all_anchors() -> None:
    # 기준 공통 구간은 12-08 뿐이다. 묶음 1 공통 합 = 30, 묶음 2 공통 합 = 10 → 배율 3
    # (전체 합을 쓰면 40 : 60 이라 배율이 2/3 이 되어 결과가 달라진다)
    first = _resp(
        {
            "_topic": [("2026-12-01", 10), ("2026-12-08", 30)],
            "p0": [("2026-12-01", 5), ("2026-12-08", 15)],
        }
    )
    second = _resp(
        {
            "_topic": [("2026-12-08", 10), ("2026-12-15", 50)],
            "p4": [("2026-12-08", 4), ("2026-12-15", 6)],
        }
    )
    merged = merge_batches([first, second], "_topic")
    assert merged["_topic"] == [
        {"period": "2026-12-01", "ratio": 33.3333},
        {"period": "2026-12-08", "ratio": 100.0},
    ]
    assert merged["p4"] == [
        {"period": "2026-12-08", "ratio": 40.0},
        {"period": "2026-12-15", "ratio": 60.0},
    ]


def test_merge_batches_rejects_no_common_anchor_period() -> None:
    first = _resp({"_topic": [("2026-12-01", 10)], "p0": [("2026-12-01", 5)]})
    second = _resp({"_topic": [("2026-12-08", 10)], "p4": [("2026-12-08", 5)]})
    with pytest.raises(ValueError):
        merge_batches([first, second], "_topic")


def test_merge_batches_rejects_common_period_sum_zero() -> None:
    first = _resp({"_topic": [("2026-12-01", 10)], "p0": [("2026-12-01", 5)]})
    second = _resp({"_topic": [("2026-12-01", 0), ("2026-12-08", 9)], "p4": [("2026-12-01", 5)]})
    with pytest.raises(ValueError):
        merge_batches([first, second], "_topic")


def test_merge_batches_single_batch_keeps_missing_periods_out() -> None:
    only = _resp({"_topic": [("2026-12-01", 10), ("2026-12-08", 20)], "p0": [("2026-12-01", 5)]})
    merged = merge_batches([only], "_topic")
    assert merged["_topic"] == [
        {"period": "2026-12-01", "ratio": 50.0},
        {"period": "2026-12-08", "ratio": 100.0},
    ]
    assert merged["p0"] == [{"period": "2026-12-01", "ratio": 25.0}]


def test_merge_batches_rejects_zero_anchor_sum() -> None:
    zero = _resp({"_topic": [("2026-12-01", 0)], "p0": [("2026-12-01", 5)]})
    with pytest.raises(ValueError):
        merge_batches([zero], "_topic")


def test_to_trends_builds_file_shape() -> None:
    series = {"_topic": [{"period": "2026-12-01", "ratio": 100.0}]}
    obj = to_trends(series, QUERIES, "2026-12-11", "2026-12-11")
    assert obj["unit"] == "week"
    assert obj["end"] == "2026-12-11"
    assert obj["checked"] == "2026-12-11"
    assert obj["series"][0] == {
        "id": "_topic",
        "name": "AI 안경(전체)",
        "keywords": ["AI 안경", "스마트 안경"],
        "points": [{"period": "2026-12-01", "ratio": 100.0}],
        "sparse": False,
    }
    assert check_trends(obj, {f"p{i}" for i in range(8)}) == []


def test_to_trends_start_is_earliest_actual_period_not_requested() -> None:
    # 요청 시작일은 쓰지 않는다. 모든 계열 중 가장 이른 실제 점의 period 를 쓴다.
    series = {
        "_topic": [{"period": "2026-12-08", "ratio": 50.0}, {"period": "2026-12-15", "ratio": 100}],
        "p0": [{"period": "2026-12-01", "ratio": 10.0}, {"period": "2026-12-08", "ratio": 20.0}],
    }
    obj = to_trends(series, QUERIES, "2026-12-20", "2026-12-20")
    assert obj["start"] == "2026-12-01"
    assert obj["end"] == "2026-12-20"


def test_to_trends_start_is_none_when_no_points() -> None:
    obj = to_trends({}, QUERIES, "2026-12-11", "2026-12-11")
    assert obj["start"] is None
    assert obj["last_period_partial"] is False
    assert all(s["sparse"] is False for s in obj["series"])


def test_to_trends_last_period_partial_when_week_runs_past_end() -> None:
    # 12-08 주 + 6일 = 12-14 > 끝 12-11 → 마지막 주가 덜 찼다
    series = {
        "_topic": [{"period": "2026-12-01", "ratio": 10.0}, {"period": "2026-12-08", "ratio": 20.0}]
    }
    obj = to_trends(series, QUERIES, "2026-12-11", "2026-12-11")
    assert obj["last_period_partial"] is True


def test_to_trends_last_period_full_when_week_ends_on_or_before_end() -> None:
    # 12-01 주 + 6일 = 12-07 ≤ 끝 12-11 → 온전한 주
    series = {"_topic": [{"period": "2026-12-01", "ratio": 10.0}]}
    obj = to_trends(series, QUERIES, "2026-12-11", "2026-12-11")
    assert obj["last_period_partial"] is False


def test_to_trends_sparse_when_fewer_than_half_of_anchor_points() -> None:
    anchor = [{"period": f"2026-11-{d:02d}", "ratio": 10.0} for d in (2, 9, 16, 23)]
    series = {
        "_topic": anchor,
        "p0": [{"period": "2026-11-02", "ratio": 5.0}],  # 1점 < 4의 절반(2)
        "p1": [
            {"period": "2026-11-02", "ratio": 5.0},
            {"period": "2026-11-09", "ratio": 5.0},
        ],  # 2점 = 절반
    }
    obj = to_trends(series, QUERIES, "2026-12-11", "2026-12-11")
    flags = {s["id"]: s["sparse"] for s in obj["series"]}
    assert flags["_topic"] is False
    assert flags["p0"] is True
    assert flags["p1"] is False
    assert flags["p2"] is True  # 점이 없는 계열: 0점 < 4의 절반 → 자료 부족


def _valid() -> dict[str, Any]:
    """검사를 통과하는 파일 객체(지어낸 값)."""
    return {
        "source": "네이버 검색어 트렌드 (NAVER API HUB)",
        "source_url": "https://datalab.naver.com/keyword/trendSearch.naver",
        "checked": "2026-12-11",
        "unit": "week",
        "start": "2025-12-13",
        "end": "2026-12-11",
        "note": "기간 안 최댓값을 100으로 둔 상대 지수.",
        "last_period_partial": False,
        "series": [
            {
                "id": "p0",
                "name": "제품",
                "keywords": ["제품"],
                "sparse": False,
                "points": [
                    {"period": "2026-12-01", "ratio": 10.0},
                    {"period": "2026-12-08", "ratio": 100},
                ],
            }
        ],
    }


def test_check_trends_accepts_valid_object() -> None:
    assert check_trends(_valid(), {"p0"}) == []


def test_check_trends_accepts_empty_series_with_null_range() -> None:
    obj = _valid()
    obj["series"] = []
    obj["start"] = None
    obj["end"] = None
    assert check_trends(obj, {"p0"}) == []


def test_check_trends_accepts_empty_series_without_new_keys() -> None:
    # 빈 틀에서는 last_period_partial · sparse 칸이 없어도 된다
    obj = _valid()
    obj["series"] = []
    obj["start"] = None
    obj["end"] = None
    del obj["last_period_partial"]
    assert check_trends(obj, {"p0"}) == []


def test_check_trends_requires_last_period_partial_bool_when_series_present() -> None:
    obj = _valid()
    del obj["last_period_partial"]
    assert any("last_period_partial" in e for e in check_trends(obj, {"p0"}))
    obj = _valid()
    obj["last_period_partial"] = "no"
    assert any("last_period_partial" in e for e in check_trends(obj, {"p0"}))


def test_check_trends_requires_sparse_bool_per_series() -> None:
    obj = _valid()
    del obj["series"][0]["sparse"]
    assert any("sparse" in e for e in check_trends(obj, {"p0"}))
    obj = _valid()
    obj["series"][0]["sparse"] = 0
    assert any("sparse" in e for e in check_trends(obj, {"p0"}))


def test_check_trends_accepts_sparse_true() -> None:
    obj = _valid()
    obj["series"][0]["sparse"] = True
    obj["last_period_partial"] = True
    assert check_trends(obj, {"p0"}) == []


def test_check_trends_rejects_non_object() -> None:
    assert check_trends([], {"p0"}) != []


def test_check_trends_reports_missing_key() -> None:
    obj = _valid()
    del obj["note"]
    assert any("note" in e for e in check_trends(obj, {"p0"}))


def test_check_trends_rejects_bad_source_url_and_date() -> None:
    obj = _valid()
    obj["source_url"] = "ftp://example.com"
    obj["checked"] = "2026-13-01"
    errors = check_trends(obj, {"p0"})
    assert any("source_url" in e for e in errors)
    assert any("checked" in e for e in errors)


def test_check_trends_rejects_null_range_when_series_present() -> None:
    obj = _valid()
    obj["start"] = None
    assert any("start" in e for e in check_trends(obj, {"p0"}))


def test_check_trends_rejects_unknown_series_id() -> None:
    assert any("p0" in e for e in check_trends(_valid(), {"p1"}))


def test_check_trends_accepts_anchor_id() -> None:
    obj = _valid()
    obj["series"][0]["id"] = "_topic"
    assert check_trends(obj, set()) == []


def test_check_trends_rejects_ratio_out_of_range_and_bool() -> None:
    obj = _valid()
    obj["series"][0]["points"][0]["ratio"] = 101
    assert any("ratio" in e for e in check_trends(obj, {"p0"}))
    obj = _valid()
    obj["series"][0]["points"][0]["ratio"] = True
    assert any("ratio" in e for e in check_trends(obj, {"p0"}))


def test_check_trends_rejects_duplicate_or_unsorted_periods() -> None:
    obj = _valid()
    obj["series"][0]["points"] = [
        {"period": "2026-12-08", "ratio": 10},
        {"period": "2026-12-01", "ratio": 20},
    ]
    assert any("오름차순" in e for e in check_trends(obj, {"p0"}))
    obj["series"][0]["points"] = [
        {"period": "2026-12-01", "ratio": 10},
        {"period": "2026-12-01", "ratio": 20},
    ]
    assert any("중복" in e for e in check_trends(obj, {"p0"}))


def test_check_trends_rejects_bad_period_format() -> None:
    obj = _valid()
    obj["series"][0]["points"][0]["period"] = "2026/12/01"
    assert any("period" in e for e in check_trends(obj, {"p0"}))


def _queries() -> dict[str, Any]:
    """검사를 통과하는 검색어 파일 객체(지어낸 값)."""
    return {
        "anchor": {"id": "_topic", "name": "전체", "keywords": ["AI 안경"]},
        "groups": [{"id": "p0", "name": "제품", "keywords": ["제품"]}],
    }


def test_check_trend_queries_accepts_valid() -> None:
    assert check_trend_queries(_queries(), {"p0"}) == []


def test_check_trend_queries_rejects_unknown_product_id() -> None:
    assert any("p0" in e for e in check_trend_queries(_queries(), {"p1"}))


def test_check_trend_queries_rejects_keyword_count_and_duplicates() -> None:
    obj = _queries()
    obj["groups"][0]["keywords"] = []
    assert check_trend_queries(obj, {"p0"}) != []
    obj = _queries()
    obj["groups"][0]["keywords"] = [f"k{i}" for i in range(21)]
    assert check_trend_queries(obj, {"p0"}) != []
    obj = _queries()
    obj["groups"].append({"id": "p0", "name": "중복", "keywords": ["x"]})
    assert any("중복" in e for e in check_trend_queries(obj, {"p0"}))


def test_check_trend_queries_rejects_bad_anchor() -> None:
    obj = _queries()
    obj["anchor"]["id"] = "topic"
    assert check_trend_queries(obj, {"p0"}) != []
