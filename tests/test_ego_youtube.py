"""pipeline.ego_youtube — 유튜브 검색 화면 읽기 스크립트 · 실행 결과 검사."""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from pipeline import ego_youtube
from pipeline.ego_youtube import EgoError, build_script


def test_ego_youtube_script_embeds_query_as_json_literal() -> None:
    query = '레이밴 "메타"\n리뷰'
    script = build_script(query, Path("/tmp/x.json"), scrolls=2)
    assert json.dumps(query, ensure_ascii=False) in script
    assert "\n리뷰" not in script
    assert "encodeURIComponent" in script


def test_ego_youtube_script_has_task_name_and_finish() -> None:
    script = build_script("AI 안경", Path("/tmp/x.json"), scrolls=3)
    assert 'taskSpace("AI 안경 영상 검색")' in script
    assert "task.finish({ keep: [] })" in script
    assert script.count("page.mouse.wheel(0, 2500)") == 1
    assert "for (let i = 0; i < 3; i++)" in script


def test_ego_youtube_script_writes_out_path_literal() -> None:
    out = Path("/Users/someone/cache/a b.json")
    script = build_script("AI 안경", out, scrolls=1)
    assert json.dumps(str(out)) in script


def _fake_run(out: Path, payload: dict[str, Any] | None, returncode: int = 0) -> Any:
    """가짜 ego-browser: 결과 파일을 out 에 쓰고 종료 코드를 돌려준다."""

    def fake(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        assert args == ["ego-browser", "nodejs"]
        assert str(out) in kwargs["input"]
        if payload is not None:
            out.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return subprocess.CompletedProcess(args, returncode, "", "")

    return fake


def test_ego_youtube_search_saves_result(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out = tmp_path / "q.json"
    payload = {"query": "AI 안경", "vids": [{"href": "/watch?v=AbCdEfGhIjK"}], "shorts": []}
    monkeypatch.setattr(ego_youtube.subprocess, "run", _fake_run(out, payload))
    ego_youtube.search("AI 안경", out)
    assert json.loads(out.read_text(encoding="utf-8"))["vids"][0]["href"].startswith("/watch")


def test_ego_youtube_search_raises_on_nonzero_exit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "q.json"
    monkeypatch.setattr(ego_youtube.subprocess, "run", _fake_run(out, {"vids": [{}]}, 1))
    with pytest.raises(EgoError):
        ego_youtube.search("AI 안경", out)


def test_ego_youtube_search_raises_when_file_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "q.json"
    monkeypatch.setattr(ego_youtube.subprocess, "run", _fake_run(out, None))
    with pytest.raises(EgoError):
        ego_youtube.search("AI 안경", out)


def test_ego_youtube_search_raises_when_no_videos(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "q.json"
    monkeypatch.setattr(
        ego_youtube.subprocess, "run", _fake_run(out, {"query": "x", "vids": [], "shorts": []})
    )
    with pytest.raises(EgoError):
        ego_youtube.search("AI 안경", out)
    assert not out.exists()


def test_ego_youtube_search_raises_on_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*args: Any, **kwargs: Any) -> None:
        raise subprocess.TimeoutExpired(cmd="ego-browser", timeout=120)

    monkeypatch.setattr(ego_youtube.subprocess, "run", boom)
    with pytest.raises(EgoError):
        ego_youtube.search("AI 안경", tmp_path / "q.json")
