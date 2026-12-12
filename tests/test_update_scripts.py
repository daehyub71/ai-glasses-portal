"""예약 실행 스크립트(daily · weekly) 시험.

임시 git 저장소에 scripts/ · data/ · .gitignore 만 복사해 시험 모드(UPDATE_TEST=1)로 돌린다.
단계 명령 · 검증 · 알림은 STEP_CMD_* · VERIFY_CMD · NOTIFY_CMD 로
대체하므로 실제 수집은 돌지 않는다.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DAILY_STEPS = ["news", "prices", "import_costs", "watch"]
WEEKLY_STEPS = ["videos", "trends", "leads", "stores"]
# 2026-12-11 은 금요일, 2026-12-12 는 토요일
FRIDAY = "2026-12-11"
SATURDAY = "2026-12-12"


def _git(repo: Path, *args: str) -> str:
    """임시 저장소에서 git 명령을 실행하고 표준 출력을 돌려준다."""
    result = subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, check=True
    )
    return result.stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """scripts/ · data/ · .gitignore 를 복사한 main 브랜치 임시 저장소를 만든다."""
    repo = tmp_path / "repo"
    repo.mkdir()
    shutil.copytree(
        ROOT / "scripts", repo / "scripts", ignore=shutil.ignore_patterns("__pycache__")
    )
    (repo / "data").mkdir()
    (repo / "data" / "prices.json").write_text("old\n", encoding="utf-8")
    shutil.copy(ROOT / ".gitignore", repo / ".gitignore")
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.name", "tester")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "init")
    return repo


def _env(repo: Path, now: str, steps: dict[str, str], steps_names: list[str]) -> dict[str, str]:
    """시험 모드 환경변수를 만든다. 지정하지 않은 단계는 true 로 둔다."""
    prefixes = ("UPDATE_", "STEP_CMD_", "VERIFY_CMD", "NOTIFY_CMD")
    env = {k: v for k, v in os.environ.items() if not k.startswith(prefixes)}
    env["UPDATE_TEST"] = "1"
    env["UPDATE_NOW"] = now
    for name in steps_names:
        env[f"STEP_CMD_{name}"] = steps.get(name, "true")
    env["VERIFY_CMD"] = "true"
    env["NOTIFY_CMD"] = f'printf "%s\\n%s\\n" "$1" "$2" >> "{repo / "alert.txt"}"'
    return env


def _run(repo: Path, script: str, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    """임시 저장소의 스크립트를 실행한다."""
    return subprocess.run(
        ["bash", str(repo / "scripts" / script)],
        cwd=repo, env=env, capture_output=True, text=True, check=False,
    )


def _commit_count(repo: Path) -> int:
    """저장소의 커밋 수."""
    return int(_git(repo, "rev-list", "--count", "HEAD"))


def test_daily_update_commits_when_steps_change_data(repo: Path) -> None:
    """모든 단계 성공 + data 변경 → 커밋 1개, 알림 없음."""
    env = _env(repo, FRIDAY, {"news": "printf 'new\\n' > data/prices.json"}, DAILY_STEPS)
    result = _run(repo, "daily_update.sh", env)
    assert result.returncode == 0, result.stdout + result.stderr
    assert _commit_count(repo) == 2
    assert _git(repo, "log", "-1", "--format=%s") == "chore: daily data update 2026-12-11"
    assert not (repo / "alert.txt").exists()


def test_daily_update_continues_after_failed_step_and_alerts(repo: Path) -> None:
    """한 단계 실패 → 나머지 단계는 돌고, 알림에 그 단계 이름, 성공한 단계의 변경은 커밋된다."""
    steps = {
        "prices": "false",
        "news": "printf 'new\\n' > data/prices.json",
        "watch": "printf w > ran_watch.txt",
    }
    env = _env(repo, FRIDAY, steps, DAILY_STEPS)
    result = _run(repo, "daily_update.sh", env)
    assert result.returncode != 0
    alert = (repo / "alert.txt").read_text(encoding="utf-8")
    assert "prices" in alert
    assert (repo / "ran_watch.txt").exists()
    assert _commit_count(repo) == 2
    assert (repo / "data" / "prices.json").read_text(encoding="utf-8") == "new\n"


def test_daily_update_reverts_data_when_verify_fails(repo: Path) -> None:
    """verify 실패 → data/ 가 실행 전 내용으로 되돌아가고 커밋 없음, 알림, 종료 1."""
    env = _env(repo, FRIDAY, {"news": "printf 'new\\n' > data/prices.json"}, DAILY_STEPS)
    env["VERIFY_CMD"] = "false"
    result = _run(repo, "daily_update.sh", env)
    assert result.returncode == 1
    assert (repo / "data" / "prices.json").read_text(encoding="utf-8") == "old\n"
    assert _commit_count(repo) == 1
    assert (repo / "alert.txt").exists()


def test_daily_update_skips_when_tracked_files_are_dirty(repo: Path) -> None:
    """추적 파일에 미커밋 변경 → 아무 단계도 안 돌고 종료 0."""
    (repo / "data" / "prices.json").write_text("user edit\n", encoding="utf-8")
    env = _env(repo, FRIDAY, {"news": "printf x > ran_news.txt"}, DAILY_STEPS)
    result = _run(repo, "daily_update.sh", env)
    assert result.returncode == 0
    assert not (repo / "ran_news.txt").exists()
    assert _commit_count(repo) == 1


def test_daily_update_skips_when_live_lock_exists(repo: Path) -> None:
    """살아 있는 pid 의 잠금 디렉터리가 있으면 건너뛰고 잠금은 그대로 둔다."""
    lock = repo / ".daily.lock"
    lock.mkdir()
    (lock / "pid").write_text(str(os.getpid()), encoding="utf-8")
    (lock / "started").write_text(str(int(time.time())), encoding="utf-8")
    env = _env(repo, FRIDAY, {"news": "printf x > ran_news.txt"}, DAILY_STEPS)
    result = _run(repo, "daily_update.sh", env)
    assert result.returncode == 0
    assert not (repo / "ran_news.txt").exists()
    assert lock.exists()


def test_weekly_update_runs_only_on_saturday(repo: Path) -> None:
    """토요일이 아니면 건너뛰고, 토요일이면 실행한다."""
    env = _env(repo, FRIDAY, {"videos": "printf x > ran_videos.txt"}, WEEKLY_STEPS)
    result = _run(repo, "weekly_update.sh", env)
    assert result.returncode == 0
    assert not (repo / "ran_videos.txt").exists()

    env = _env(repo, SATURDAY, {"videos": "printf 'v\\n' > data/prices.json"}, WEEKLY_STEPS)
    result = _run(repo, "weekly_update.sh", env)
    assert result.returncode == 0, result.stdout + result.stderr
    assert _git(repo, "log", "-1", "--format=%s") == "chore: weekly data update 2026-12-12"


def test_weekly_update_force_runs_on_friday(repo: Path) -> None:
    """UPDATE_FORCE=1 이면 금요일에도 실행한다."""
    env = _env(repo, FRIDAY, {"videos": "printf x > ran_videos.txt"}, WEEKLY_STEPS)
    env["UPDATE_FORCE"] = "1"
    result = _run(repo, "weekly_update.sh", env)
    assert result.returncode == 0
    assert (repo / "ran_videos.txt").exists()


@pytest.mark.parametrize("script", ["daily_update.sh", "weekly_update.sh"])
def test_update_script_syntax_and_test_guard(script: str) -> None:
    """문법 검사를 통과하고, 단계 대체 환경변수는 시험 모드 조건 안에서만 읽는다.

    실제 수집은 돌리지 않고 grep 으로만 확인한다.
    """
    path = ROOT / "scripts" / script
    subprocess.run(["bash", "-n", str(path)], check=True)
    text = path.read_text(encoding="utf-8")
    assert 'UPDATE_TEST:-0}" = "1"' in text
    assert "STEP_CMD_" in text


def _alert_text(repo: Path) -> str:
    """NOTIFY_CMD 가 남긴 알림 기록(없으면 빈 문자열)."""
    path = repo / "alert.txt"
    return path.read_text(encoding="utf-8") if path.exists() else ""


def test_daily_update_notifies_when_skipped_for_dirty_files(repo: Path) -> None:
    """추적 파일 미커밋 변경으로 건너뛰면 알림을 보낸다(종료 0 유지)."""
    (repo / "data" / "prices.json").write_text("user edit\n", encoding="utf-8")
    env = _env(repo, FRIDAY, {}, DAILY_STEPS)
    result = _run(repo, "daily_update.sh", env)
    assert result.returncode == 0
    assert "건너뜀: 커밋 안 된 변경" in _alert_text(repo)


def test_daily_update_notifies_when_not_on_main(repo: Path) -> None:
    """main 이 아닌 브랜치에서 건너뛸 때도 알림을 보낸다."""
    _git(repo, "checkout", "-q", "-b", "feature")
    env = _env(repo, FRIDAY, {}, DAILY_STEPS)
    result = _run(repo, "daily_update.sh", env)
    assert result.returncode == 0
    assert "건너뜀" in _alert_text(repo)
    assert "feature" in _alert_text(repo)


def test_weekly_update_notifies_when_skipped_for_dirty_files(repo: Path) -> None:
    """주간 스크립트도 미커밋 변경으로 건너뛰면 같은 알림을 보낸다."""
    (repo / "data" / "prices.json").write_text("user edit\n", encoding="utf-8")
    env = _env(repo, SATURDAY, {}, WEEKLY_STEPS)
    result = _run(repo, "weekly_update.sh", env)
    assert result.returncode == 0
    assert "건너뜀: 커밋 안 된 변경" in _alert_text(repo)


def test_weekly_update_notifies_when_not_on_main(repo: Path) -> None:
    """주간 스크립트: main 이 아닌 브랜치에서 건너뛰면 알림을 보낸다."""
    _git(repo, "checkout", "-q", "-b", "feature")
    env = _env(repo, SATURDAY, {}, WEEKLY_STEPS)
    result = _run(repo, "weekly_update.sh", env)
    assert result.returncode == 0
    assert "feature" in _alert_text(repo)
