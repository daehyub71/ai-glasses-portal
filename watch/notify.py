"""맥 알림(osascript) · 메일(Gmail SMTP) 보내기. 비밀값은 로그에 남기지 않는다."""

import smtplib
import subprocess
from email.message import EmailMessage
from pathlib import Path

MAIL_HOST = "smtp.gmail.com"
MAIL_PORT = 465
REQUIRED_MAIL_KEYS: tuple[str, ...] = ("AGP_SMTP_USER", "AGP_SMTP_PASS", "AGP_MAIL_TO")


def _applescript_quote(text: str) -> str:
    """AppleScript 문자열 리터럴로 감싼다(역슬래시 · 따옴표 이스케이프).

    Args:
        text: 원문.

    Returns:
        큰따옴표로 감싼 문자열.
    """
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def mac_notify(title: str, text: str) -> bool:
    """맥 알림 센터에 알림을 띄운다.

    Args:
        title: 알림 제목.
        text: 알림 본문.

    Returns:
        성공 여부. osascript 를 실행할 수 없어도 예외 없이 False.
    """
    body = _applescript_quote(text)
    heading = _applescript_quote(title)
    script = f"display notification {body} with title {heading}"
    try:
        result = subprocess.run(
            ["osascript", "-e", script], check=False, capture_output=True, timeout=30
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def send_mail(subject: str, body: str, env: dict[str, str]) -> bool:
    """Gmail SMTP(SSL)로 메일을 보낸다. 설정 값이 하나라도 없으면 보내지 않는다.

    Args:
        subject: 제목.
        body: 본문.
        env: mail.env 를 읽은 dict(AGP_SMTP_USER · AGP_SMTP_PASS · AGP_MAIL_TO).

    Returns:
        보냈으면 True. 설정 누락 · 연결 실패면 False(예외 메시지는 버린다).
    """
    if any(not env.get(key) for key in REQUIRED_MAIL_KEYS):
        return False
    user = env["AGP_SMTP_USER"]
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = user
    message["To"] = env["AGP_MAIL_TO"]
    message.set_content(body)
    try:
        with smtplib.SMTP_SSL(MAIL_HOST, MAIL_PORT, timeout=30) as smtp:
            smtp.login(user, env["AGP_SMTP_PASS"])
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException):
        return False
    return True


def load_mail_env(path: Path) -> dict[str, str]:
    """개인 폴더 mail.env(KEY=VALUE)를 읽는다. 파일이 없으면 빈 dict.

    Args:
        path: mail.env 경로.

    Returns:
        키 → 값 dict.
    """
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values
