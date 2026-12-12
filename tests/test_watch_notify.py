"""watch.notify (맥 알림 · 메일) 단위 테스트."""

import subprocess
from pathlib import Path
from typing import Any

import pytest

from watch import notify


def test_mac_notify_escapes_quotes_and_backslashes(monkeypatch: pytest.MonkeyPatch) -> None:
    """따옴표와 역슬래시를 AppleScript 문자열에 맞게 이스케이프한다."""
    captured: list[list[str]] = []

    def fake_run(args: list[str], **_: Any) -> subprocess.CompletedProcess[bytes]:
        captured.append(args)
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(notify.subprocess, "run", fake_run)
    assert notify.mac_notify('제목 "A"', "path\\to") is True
    script = captured[0][-1]
    assert 'display notification "path\\\\to"' in script
    assert 'with title "제목 \\"A\\""' in script


def test_mac_notify_false_when_osascript_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    """osascript 가 없으면 False 를 돌려주고 예외를 올리지 않는다."""

    def fake_run(*_: Any, **__: Any) -> None:
        raise OSError("no osascript")

    monkeypatch.setattr(notify.subprocess, "run", fake_run)
    assert notify.mac_notify("t", "b") is False


def test_send_mail_skips_when_env_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    """설정 값이 하나라도 없으면 보내지 않고 False 다."""
    called: list[str] = []

    class FakeSMTP:
        def __init__(self, *_: Any, **__: Any) -> None:
            called.append("init")

    monkeypatch.setattr(notify.smtplib, "SMTP_SSL", FakeSMTP)
    assert notify.send_mail("s", "b", {"AGP_SMTP_USER": "u"}) is False
    assert called == []


def test_send_mail_sends_with_ssl(monkeypatch: pytest.MonkeyPatch) -> None:
    """SMTP_SSL 로 로그인 후 메일을 보낸다."""
    events: list[str] = []
    env = {"AGP_SMTP_USER": "sender", "AGP_SMTP_PASS": "pw", "AGP_MAIL_TO": "to"}

    class FakeSMTP:
        def __init__(self, host: str, port: int, **_: Any) -> None:
            events.append(f"{host}:{port}")

        def __enter__(self) -> "FakeSMTP":
            return self

        def __exit__(self, *_: object) -> None:
            events.append("close")

        def login(self, user: str, password: str) -> None:
            events.append(f"login:{user}")

        def send_message(self, message: Any) -> None:
            events.append(f"send:{message['Subject']}")

    monkeypatch.setattr(notify.smtplib, "SMTP_SSL", FakeSMTP)
    assert notify.send_mail("제목", "본문", env) is True
    assert events[0] == "smtp.gmail.com:465"
    assert "login:sender" in events
    assert "send:제목" in events


def test_send_mail_failure_hides_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    """실패해도 False 만 돌려주고 비밀번호는 드러나지 않는다."""
    env = {"AGP_SMTP_USER": "sender", "AGP_SMTP_PASS": "secret-pw", "AGP_MAIL_TO": "to"}

    class BrokenSMTP:
        def __init__(self, *_: Any, **__: Any) -> None:
            raise OSError("network down")

    monkeypatch.setattr(notify.smtplib, "SMTP_SSL", BrokenSMTP)
    assert notify.send_mail("s", "b", env) is False


def test_load_mail_env_parses_keys(tmp_path: Path) -> None:
    """mail.env 는 KEY=VALUE 줄을 dict 로 읽고, 없으면 빈 dict 다."""
    path = tmp_path / "mail.env"
    path.write_text('# 주석\nAGP_SMTP_USER=abc\nAGP_SMTP_PASS="x y"\n', encoding="utf-8")
    assert notify.load_mail_env(path) == {"AGP_SMTP_USER": "abc", "AGP_SMTP_PASS": "x y"}
    assert notify.load_mail_env(tmp_path / "none.env") == {}
