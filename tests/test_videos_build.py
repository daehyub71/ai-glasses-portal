"""pipeline.build_videos — 질의 수집 · 캐시 · 쉼 · 병합 · 실패 처리 (브라우저 가짜 교체)."""

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from pipeline import build_videos
from pipeline.ego_youtube import EgoError

TODAY = date(2026, 12, 11)
ROOT = Path(__file__).resolve().parents[1]


def _raw(
    query: str, vids: list[dict[str, Any]], shorts: list[list[str]] | None = None
) -> dict[str, Any]:
    return {"query": query, "vids": vids, "shorts": shorts or []}


def _write_queries(data_dir: Path, queries: list[str]) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "video_queries.json").write_text(json.dumps(queries, ensure_ascii=False), "utf-8")
    (data_dir / "product_aliases.json").write_text(
        (ROOT / "data" / "product_aliases.json").read_text("utf-8"), "utf-8"
    )


def _cache_file(raw_root: Path, query: str) -> Path:
    return raw_root / TODAY.isoformat() / f"{build_videos.query_hash(query)}.json"


def _seed_cache(raw_root: Path, query: str, raw: dict[str, Any]) -> None:
    path = _cache_file(raw_root, query)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(raw, ensure_ascii=False), "utf-8")


GOOD = {
    "href": "/watch?v=AbCdEfGhIjK&t=5s",
    "title": "레이벤 메타 솔직 후기",
    "channel": "가상채널",
    "channelHref": "/@fakechannel",
    "meta": ["1.2만", "3개월 전"],
    "length": "7:55",
}
BAD = {"href": "/watch?v=ZyXwVuTsRqP", "title": "치과 전시회 안경", "meta": ["1만", "1일 전"]}


def test_videos_build_run_collects_and_writes(tmp_path: Path) -> None:
    data = tmp_path / "data"
    raw_root = tmp_path / "raw"
    _write_queries(data, ["AI 안경 리뷰", "레이밴 메타 리뷰"])
    calls: list[str] = []

    def fake_search(query: str, out: Path) -> None:
        calls.append(query)
        out.parent.mkdir(parents=True, exist_ok=True)
        raw = _raw(query, [GOOD, BAD], [["/shorts/QqQqQqQqQqQ", "레이밴 메타 한줄평"]])
        out.write_text(json.dumps(raw), "utf-8")

    sleeps: list[float] = []
    code = build_videos.run(
        data, raw_root, TODAY, None, False, search_fn=fake_search, sleep_fn=sleeps.append
    )
    assert code == 0
    assert calls == ["AI 안경 리뷰", "레이밴 메타 리뷰"]
    assert sleeps == [8]
    videos = json.loads((data / "videos.json").read_text(encoding="utf-8"))
    ids = sorted(v["id"] for v in videos)
    assert ids == ["AbCdEfGhIjK", "QqQqQqQqQqQ"]
    main = next(v for v in videos if v["id"] == "AbCdEfGhIjK")
    assert main["queries"] == ["AI 안경 리뷰", "레이밴 메타 리뷰"]
    assert main["found_at"] == TODAY.isoformat()


def test_videos_build_uses_cache_without_browser(tmp_path: Path) -> None:
    data = tmp_path / "data"
    raw_root = tmp_path / "raw"
    _write_queries(data, ["AI 안경 리뷰"])
    _seed_cache(raw_root, "AI 안경 리뷰", _raw("AI 안경 리뷰", [GOOD]))

    def no_browser(query: str, out: Path) -> None:
        raise AssertionError("캐시가 있으면 브라우저를 열지 않는다")

    code = build_videos.run(
        data, raw_root, TODAY, None, False, search_fn=no_browser, sleep_fn=lambda s: None
    )
    assert code == 0
    assert (data / "videos.json").exists()


def test_videos_build_skips_failed_query_and_continues(tmp_path: Path) -> None:
    data = tmp_path / "data"
    raw_root = tmp_path / "raw"
    _write_queries(data, ["실패 질의", "AI 안경 리뷰"])

    def fake_search(query: str, out: Path) -> None:
        if query == "실패 질의":
            raise EgoError("권한 창")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(_raw(query, [GOOD])), "utf-8")

    code = build_videos.run(
        data, raw_root, TODAY, None, False, search_fn=fake_search, sleep_fn=lambda s: None
    )
    assert code == 0
    videos = json.loads((data / "videos.json").read_text(encoding="utf-8"))
    assert [v["id"] for v in videos] == ["AbCdEfGhIjK"]


def test_videos_build_all_failed_exits_one_and_keeps_old_file(tmp_path: Path) -> None:
    data = tmp_path / "data"
    raw_root = tmp_path / "raw"
    _write_queries(data, ["질의 하나", "질의 둘"])
    old = [{"id": "OLDOLDOLDOL"}]
    (data / "videos.json").write_text(json.dumps(old), "utf-8")

    def always_fail(query: str, out: Path) -> None:
        raise EgoError("로그인 창")

    code = build_videos.run(
        data, raw_root, TODAY, None, False, search_fn=always_fail, sleep_fn=lambda s: None
    )
    assert code == 1
    assert json.loads((data / "videos.json").read_text(encoding="utf-8")) == old


def test_videos_build_offline_reads_cache_only(tmp_path: Path) -> None:
    data = tmp_path / "data"
    raw_root = tmp_path / "raw"
    _write_queries(data, ["AI 안경 리뷰", "없는 질의"])
    _seed_cache(raw_root, "AI 안경 리뷰", _raw("AI 안경 리뷰", [GOOD]))

    def no_browser(query: str, out: Path) -> None:
        raise AssertionError("--offline 에서는 브라우저를 열지 않는다")

    code = build_videos.run(
        data, raw_root, TODAY, None, True, search_fn=no_browser, sleep_fn=lambda s: None
    )
    assert code == 0
    assert (data / "videos.json").exists()


def test_videos_build_limit_queries(tmp_path: Path) -> None:
    data = tmp_path / "data"
    raw_root = tmp_path / "raw"
    _write_queries(data, ["AI 안경 리뷰", "레이밴 메타 리뷰", "오클리 메타 리뷰"])
    calls: list[str] = []

    def fake_search(query: str, out: Path) -> None:
        calls.append(query)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(_raw(query, [GOOD])), "utf-8")

    build_videos.run(
        data, raw_root, TODAY, 1, False, search_fn=fake_search, sleep_fn=lambda s: None
    )
    assert calls == ["AI 안경 리뷰"]


def test_videos_build_summary_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data = tmp_path / "data"
    raw_root = tmp_path / "raw"
    _write_queries(data, ["AI 안경 리뷰"])
    _seed_cache(raw_root, "AI 안경 리뷰", _raw("AI 안경 리뷰", [GOOD]))
    build_videos.run(
        data, raw_root, TODAY, None, True, search_fn=lambda q, o: None, sleep_fn=lambda s: None
    )
    last = capsys.readouterr().out.strip().splitlines()[-1]
    assert last.startswith("videos 1편 · 새 1 · 쇼츠 0 · 제품 대응 1 · 종류별 ")


def test_videos_build_main_parses_cli(tmp_path: Path) -> None:
    data = tmp_path / "data"
    _write_queries(data, ["AI 안경 리뷰"])
    raw_root = tmp_path / "raw"
    _seed_cache(raw_root, "AI 안경 리뷰", _raw("AI 안경 리뷰", [GOOD]))
    code = build_videos.main(
        ["--data", str(data), "--today", TODAY.isoformat(), "--offline"], raw_root=raw_root
    )
    assert code == 0
