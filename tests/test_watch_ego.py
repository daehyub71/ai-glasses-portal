"""watch.ego (브라우저 읽기 스크립트 · 실행) 단위 테스트."""

import subprocess
from pathlib import Path
from typing import Any

import pytest

from watch import ego


def test_ego_script_contains_url_path_and_steps(tmp_path: Path) -> None:
    """스크립트는 URL · 저장 경로 · 화면 글 읽기 · 종료 단계를 담는다."""
    out = tmp_path / "page.txt"
    script = ego.build_script("https://example.test/list/?cate=1", out)
    assert '"https://example.test/list/?cate=1"' in script
    assert json_path(out) in script
    assert "taskSpace" in script
    assert "innerText" in script
    assert "finish" in script


def json_path(path: Path) -> str:
    """경로를 스크립트에 넣을 JSON 문자열 형태로 만든다."""
    import json

    return json.dumps(str(path))


def test_read_page_success_when_file_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """종료 코드 0 이고 파일이 생기면 True 다."""
    out = tmp_path / "page.txt"

    def fake_run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        assert args == ["ego-browser", "nodejs"]
        assert kwargs["timeout"] == 120
        assert "taskSpace" in kwargs["input"]
        out.write_text("text", encoding="utf-8")
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(ego.subprocess, "run", fake_run)
    assert ego.read_page("https://example.test/", out) is True


def test_read_page_false_on_nonzero_exit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """종료 코드가 0 이 아니면 False 다."""
    out = tmp_path / "page.txt"

    def fake_run(args: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        out.write_text("stale", encoding="utf-8")
        return subprocess.CompletedProcess(args, 3, "", "err")

    monkeypatch.setattr(ego.subprocess, "run", fake_run)
    assert ego.read_page("https://example.test/", out) is False


def test_read_page_false_when_no_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """종료 코드 0 이어도 파일이 없으면 False 다."""

    def fake_run(args: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(ego.subprocess, "run", fake_run)
    assert ego.read_page("https://example.test/", tmp_path / "missing.txt") is False


def test_read_page_false_when_binary_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ego-browser 실행 파일이 없으면 False 다."""

    def fake_run(*_: Any, **__: Any) -> None:
        raise FileNotFoundError("ego-browser")

    monkeypatch.setattr(ego.subprocess, "run", fake_run)
    assert ego.read_page("https://example.test/", tmp_path / "p.txt") is False
