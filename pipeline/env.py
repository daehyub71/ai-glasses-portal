"""프로젝트 `.env` 읽기 (표준 라이브러리). 키 값은 출력하지 않는다."""

from __future__ import annotations

from pathlib import Path


def load_env(path: Path) -> dict[str, str]:
    """`.env` 파일의 `KEY=값` 줄을 읽는다. 빈 줄 · `#` 주석은 건너뛴다.

    Args:
        path: `.env` 파일 경로.

    Returns:
        키와 값(양쪽 따옴표 제거).
    """
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        values[key.strip()] = value
    return values
