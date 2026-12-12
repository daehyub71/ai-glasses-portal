"""ego-browser 로 다나와 카테고리 화면 글을 읽어 파일로 남긴다."""

import json
import subprocess
from pathlib import Path

DANAWA_URL = "https://prod.danawa.com/list/?cate=12257029"
EGO_TIMEOUT_SECONDS = 120


def build_script(url: str, out_path: Path) -> str:
    """ego-browser nodejs 에 넣을 스크립트를 만든다.

    Args:
        url: 읽을 주소.
        out_path: 화면 글을 저장할 절대 경로.

    Returns:
        스크립트 본문.
    """
    url_literal = json.dumps(url)
    out_literal = json.dumps(str(out_path))
    return (
        'const { writeFile } = await import("node:fs/promises");\n'
        'const task = await taskSpace("AI 안경 가격 읽기");\n'
        'const page = task.page("p1");\n'
        f"await page.goto({url_literal});\n"
        "await page.waitForTimeout(6000);\n"
        "const txt = await page.evaluate(() => document.body.innerText);\n"
        f'await writeFile({out_literal}, txt, "utf8");\n'
        "await task.finish({ keep: [] });\n"
    )


def read_page(url: str, out_path: Path, timeout: int = EGO_TIMEOUT_SECONDS) -> bool:
    """브라우저로 한 쪽을 읽어 out_path 에 쓴다.

    Args:
        url: 읽을 주소.
        out_path: 저장 경로.
        timeout: 제한 시간(초).

    Returns:
        파일이 생기면 True. 실행 실패 · 종료 코드 오류 · 파일 없음이면 False.
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.unlink(missing_ok=True)
    try:
        proc = subprocess.run(
            ["ego-browser", "nodejs"],
            input=build_script(url, out_path),
            text=True,
            capture_output=True,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    if proc.returncode != 0:
        return False
    return out_path.exists() and out_path.stat().st_size > 0
