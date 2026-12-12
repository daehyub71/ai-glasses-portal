"""개인 폴더 위치를 정한다. 저장소 밖에만 둔다."""

import os
from pathlib import Path

DEFAULT_PRIVATE_DIR = "~/.cache/ai-glasses-portal/private"


def private_dir() -> Path:
    """개인 폴더 경로를 돌려준다. 환경 변수 AGP_PRIVATE_DIR 가 우선한다.

    Returns:
        개인 폴더 경로(아직 만들지 않는다).
    """
    raw = os.environ.get("AGP_PRIVATE_DIR") or DEFAULT_PRIVATE_DIR
    return Path(raw).expanduser()
