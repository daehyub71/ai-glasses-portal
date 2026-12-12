"""pipeline.build_trends — CLI 흐름(키 없음 · 캐시 · 실패 · 정상 저장). 가짜 opener 사용."""

import datetime
import hashlib
import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from pipeline.build_trends import cache_name, main
from pipeline.trends import check_trends

DATE = "2026-12-11"
PRODUCTS = [{"id": f"p{i}"} for i in range(6)]
QUERIES: dict[str, Any] = {
    "anchor": {"id": "_topic", "name": "AI 안경(전체)", "keywords": ["AI 안경"]},
    "groups": [{"id": f"p{i}", "name": f"제품 {i}", "keywords": [f"제품{i}"]} for i in range(5)],
}
ENV = {"NAVER_HUB_CLIENT_ID": "cid-test", "NAVER_HUB_CLIENT_SECRET": "csec-test"}
OLD_TRENDS = {"series": [], "marker": "기존 파일"}


class FakeOpener:
    """요청 바디의 그룹마다 고정 값을 돌려주는 가짜 opener. 호출 기록을 남긴다."""

    def __init__(self, fail_status: int | None = None, raw_body: bytes | None = None) -> None:
        self.calls: list[urllib.request.Request] = []
        self.fail_status = fail_status
        self.raw_body = raw_body

    def __call__(self, req: urllib.request.Request, timeout: float, context: object) -> bytes:
        self.calls.append(req)
        if self.fail_status is not None:
            raise urllib.error.HTTPError(req.full_url, self.fail_status, "err", {}, None)
        if self.raw_body is not None:
            return self.raw_body
        body = json.loads(req.data or b"")
        results = [
            {
                "title": group["groupName"],
                "keywords": group["keywords"],
                "data": [{"period": "2026-12-01", "ratio": 50}],
            }
            for group in body["keywordGroups"]
        ]
        return json.dumps({"results": results}).encode("utf-8")


def _setup(tmp_path: Path) -> tuple[Path, Path, Path]:
    """임시 자료 폴더 · 캐시 폴더 · 결과 파일 경로를 만들고 자료 파일을 쓴다."""
    data = tmp_path / "data"
    data.mkdir()
    (data / "products.json").write_text(json.dumps(PRODUCTS), "utf-8")
    (data / "trend_queries.json").write_text(json.dumps(QUERIES, ensure_ascii=False), "utf-8")
    out = data / "trends.json"
    out.write_text(json.dumps(OLD_TRENDS, ensure_ascii=False), "utf-8")
    return data, tmp_path / "raw", out


def test_missing_key_exits_2_and_keeps_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data, raw, out = _setup(tmp_path)
    opener = FakeOpener()
    code = main(
        ["--date", DATE],
        env={},
        opener=opener,
        sleep=lambda s: None,
        raw_root=raw,
        data_dir=data,
    )
    assert code == 2
    assert "NAVER API HUB 키가 없다" in capsys.readouterr().err
    assert opener.calls == []
    assert json.loads(out.read_text("utf-8")) == OLD_TRENDS


def test_success_writes_valid_trends_and_caches_raw(tmp_path: Path) -> None:
    data, raw, out = _setup(tmp_path)
    opener = FakeOpener()
    pauses: list[float] = []
    code = main(
        ["--date", DATE],
        env=ENV,
        opener=opener,
        sleep=pauses.append,
        raw_root=raw,
        data_dir=data,
    )
    assert code == 0
    assert len(opener.calls) == 2  # 그룹 5개 → 묶음 2개
    assert pauses == [1.0]  # 호출 사이 1초
    cached = sorted(p.name for p in (raw / DATE).iterdir())
    assert len(cached) == 2
    assert all(re.fullmatch(r"batch_[12]_[0-9a-f]{8}\.json", name) for name in cached)
    assert not list((raw / DATE).glob("*.tmp"))
    assert not list(data.glob("*.tmp"))
    obj = json.loads(out.read_text("utf-8"))
    assert check_trends(obj, {f"p{i}" for i in range(6)}) == []
    ids = [s["id"] for s in obj["series"]]
    assert ids == ["_topic", "p0", "p1", "p2", "p3", "p4"]
    assert obj["start"] == "2026-12-01"  # 실제 첫 점
    assert isinstance(obj["last_period_partial"], bool)
    assert all(isinstance(s["sparse"], bool) for s in obj["series"])


def test_request_dates_cover_weeks_ending_on_date(tmp_path: Path) -> None:
    data, raw, _ = _setup(tmp_path)
    opener = FakeOpener()
    main(
        ["--date", DATE, "--weeks", "52"],
        env=ENV,
        opener=opener,
        sleep=lambda s: None,
        raw_root=raw,
        data_dir=data,
    )
    body = json.loads(opener.calls[0].data or b"")
    end = datetime.date(2026, 12, 11)
    assert body["endDate"] == DATE
    assert body["startDate"] == (end - datetime.timedelta(days=52 * 7 - 1)).isoformat()
    assert body["timeUnit"] == "week"


def test_second_run_reuses_cache_without_calls(tmp_path: Path) -> None:
    data, raw, _ = _setup(tmp_path)
    main(
        ["--date", DATE],
        env=ENV,
        opener=FakeOpener(),
        sleep=lambda s: None,
        raw_root=raw,
        data_dir=data,
    )
    second = FakeOpener()
    code = main(
        ["--date", DATE], env=ENV, opener=second, sleep=lambda s: None, raw_root=raw, data_dir=data
    )
    assert code == 0
    assert second.calls == []


def test_api_failure_keeps_file_and_exits_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data, raw, out = _setup(tmp_path)
    code = main(
        ["--date", DATE],
        env={**ENV, "NAVER_HUB_CLIENT_SECRET": "SECRET-DO-NOT-PRINT"},
        opener=FakeOpener(fail_status=500),
        sleep=lambda s: None,
        raw_root=raw,
        data_dir=data,
    )
    captured = capsys.readouterr()
    assert code == 1
    assert "SECRET-DO-NOT-PRINT" not in captured.out + captured.err
    assert json.loads(out.read_text("utf-8")) == OLD_TRENDS


def _run(tmp_path: Path, opener: FakeOpener, data: Path, raw: Path) -> int:
    """정상 키 · 고정 기준일로 main 을 한 번 돌린다."""
    return main(
        ["--date", DATE],
        env=ENV,
        opener=opener,
        sleep=lambda s: None,
        raw_root=raw,
        data_dir=data,
    )


def test_cache_name_is_eight_char_hash_of_request_body() -> None:
    body = {
        "startDate": "2025-12-13",
        "endDate": DATE,
        "timeUnit": "week",
        "keywordGroups": [{"groupName": "_topic", "keywords": ["AI 안경"]}],
    }
    text = json.dumps(body, sort_keys=True, ensure_ascii=False)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]
    assert cache_name(1, body) == f"batch_1_{digest}.json"


def test_cache_name_changes_when_keywords_or_period_change() -> None:
    body = {
        "startDate": "2025-12-13",
        "endDate": DATE,
        "timeUnit": "week",
        "keywordGroups": [{"groupName": "_topic", "keywords": ["AI 안경"]}],
    }
    other_keyword = {**body, "keywordGroups": [{"groupName": "_topic", "keywords": ["AI글래스"]}]}
    other_period = {**body, "startDate": "2025-11-01"}
    assert cache_name(1, body) != cache_name(1, other_keyword)
    assert cache_name(1, body) != cache_name(1, other_period)


def test_old_name_cache_file_is_ignored(tmp_path: Path) -> None:
    data, raw, _ = _setup(tmp_path)
    (raw / DATE).mkdir(parents=True)
    stale = {
        "results": [
            {"title": "_topic", "keywords": [], "data": [{"period": "2026-12-01", "ratio": 1}]}
        ]
    }
    (raw / DATE / "batch_1.json").write_text(json.dumps(stale), "utf-8")
    opener = FakeOpener()
    assert _run(tmp_path, opener, data, raw) == 0
    assert len(opener.calls) == 2


def test_changed_keyword_forces_new_request(tmp_path: Path) -> None:
    data, raw, _ = _setup(tmp_path)
    assert _run(tmp_path, FakeOpener(), data, raw) == 0
    queries = json.loads((data / "trend_queries.json").read_text("utf-8"))
    queries["anchor"]["keywords"] = ["AI 안경", "AI글래스"]
    (data / "trend_queries.json").write_text(json.dumps(queries, ensure_ascii=False), "utf-8")
    second = FakeOpener()
    assert _run(tmp_path, second, data, raw) == 0
    assert len(second.calls) == 2


def test_non_json_response_fails_without_cache_or_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data, raw, out = _setup(tmp_path)
    code = _run(tmp_path, FakeOpener(raw_body=b"<html>oops</html>"), data, raw)
    assert code == 1
    assert "JSON" in capsys.readouterr().err
    assert not list((raw / DATE).glob("batch_*.json"))
    assert json.loads(out.read_text("utf-8")) == OLD_TRENDS


@pytest.mark.parametrize(
    "raw_body",
    [
        json.dumps({"results": []}).encode("utf-8"),
        json.dumps({"results": "없음"}).encode("utf-8"),
        json.dumps({"data": []}).encode("utf-8"),
        b"[1, 2]",
    ],
)
def test_invalid_response_shape_fails_without_cache(
    tmp_path: Path, raw_body: bytes, capsys: pytest.CaptureFixture[str]
) -> None:
    data, raw, out = _setup(tmp_path)
    code = _run(tmp_path, FakeOpener(raw_body=raw_body), data, raw)
    assert code == 1
    assert capsys.readouterr().err != ""
    assert not list((raw / DATE).glob("batch_*.json"))
    assert json.loads(out.read_text("utf-8")) == OLD_TRENDS


@pytest.mark.parametrize("broken", [b"{broken", b'{"results": []}', b"[1]"])
def test_broken_cache_file_fails_with_path_and_does_not_recall(
    tmp_path: Path, broken: bytes, capsys: pytest.CaptureFixture[str]
) -> None:
    data, raw, out = _setup(tmp_path)
    assert _run(tmp_path, FakeOpener(), data, raw) == 0
    cached = sorted((raw / DATE).glob("batch_1_*.json"))[0]
    cached.write_bytes(broken)
    second = FakeOpener()
    assert _run(tmp_path, second, data, raw) == 1
    assert second.calls == []
    assert str(cached) in capsys.readouterr().err
