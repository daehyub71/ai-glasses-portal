"""ego-browser 로 유튜브 검색 결과 화면을 사람 속도로 읽어 파일로 남긴다."""

import json
import subprocess
from pathlib import Path
from typing import Any

EGO_TIMEOUT_SECONDS = 120
TASK_NAME = "AI 안경 영상 검색"
SEARCH_URL = "https://www.youtube.com/results?search_query="
PAGE_WAIT_MS = 5000
SCROLL_WAIT_MS = 1500
SCROLL_PIXELS = 2500

# 화면에서 영상 · 쇼츠 칸을 읽는 스크립트(실측 코드 그대로).
_READ_JS = (
    "\n"
    "const vids = [...document.querySelectorAll('ytd-video-renderer')].map(v => {\n"
    "  const a = v.querySelector('a#video-title');\n"
    "  const meta = [...v.querySelectorAll('#metadata-line span')]"
    ".map(s => s.innerText.trim());\n"
    "  return { href: a ? a.getAttribute('href') : null, "
    "title: a ? a.getAttribute('title') : null,\n"
    "    channel: ((v.querySelector('ytd-channel-name a')||{}).innerText||'').trim(),\n"
    "    channelHref: (v.querySelector('ytd-channel-name a')\n"
    "      ||{getAttribute(){return null}}).getAttribute('href'),\n"
    "    meta, length: ((v.querySelector('ytd-thumbnail-overlay-time-status-renderer, '\n"
    "      + '.badge-shape-wiz__text, badge-shape')||{}).innerText||'').trim() };\n"
    "});\n"
    "const shorts = [...document.querySelectorAll('a[href^=\"/shorts/\"]')].map(a => "
    "[a.getAttribute('href'), (a.getAttribute('title')||a.innerText||'').trim()]);\n"
    "return { vids, shorts };\n"
)


class EgoError(RuntimeError):
    """ego-browser 실행이 실패했을 때 발생한다."""


def build_script(query: str, out_path: Path, scrolls: int = 3) -> str:
    """유튜브 검색 화면을 읽어 out_path 에 쓰는 ego-browser 스크립트를 만든다.

    Args:
        query: 검색어(따옴표 · 줄바꿈 가능 — JSON 문자열 리터럴로 넣는다).
        out_path: 결과 JSON 을 쓸 절대 경로.
        scrolls: 아래로 내리는 횟수.

    Returns:
        스크립트 본문.
    """
    query_literal = json.dumps(query, ensure_ascii=False)
    out_literal = json.dumps(str(out_path), ensure_ascii=False)
    return (
        'const { writeFile } = await import("node:fs/promises");\n'
        f"const task = await taskSpace({json.dumps(TASK_NAME, ensure_ascii=False)});\n"
        'const page = task.page("p1");\n'
        f"const query = {query_literal};\n"
        f'await page.goto("{SEARCH_URL}" + encodeURIComponent(query));\n'
        f"await page.waitForTimeout({PAGE_WAIT_MS});\n"
        f"for (let i = 0; i < {scrolls}; i++) {{\n"
        f"  await page.mouse.wheel(0, {SCROLL_PIXELS});\n"
        f"  await page.waitForTimeout({SCROLL_WAIT_MS});\n"
        "}\n"
        f"const result = await page.evaluate(() => {{{_READ_JS}}});\n"
        f"await writeFile({out_literal}, JSON.stringify({{ query, vids: result.vids, "
        'shorts: result.shorts }, null, 1), "utf8");\n'
        "await task.finish({ keep: [] });\n"
    )


def _check_result(out_path: Path) -> dict[str, Any]:
    """결과 파일을 읽고 영상이 있는지 확인한다."""
    try:
        data = json.loads(out_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise EgoError(f"결과 파일을 읽을 수 없다: {exc}") from exc
    if not isinstance(data, dict) or not data.get("vids"):
        raise EgoError("검색 결과 영상이 0개다(권한 · 로그인 창 가능성)")
    return data


def search(query: str, out_path: Path, scrolls: int = 3) -> None:
    """유튜브 검색 결과를 브라우저로 읽어 out_path 에 JSON 으로 저장한다.

    Args:
        query: 검색어.
        out_path: 저장할 절대 경로.
        scrolls: 아래로 내리는 횟수.

    Raises:
        EgoError: 실행 실패 · 종료 코드 오류 · 파일 없음 · 영상 0개.
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.unlink(missing_ok=True)
    try:
        proc = subprocess.run(
            ["ego-browser", "nodejs"],
            input=build_script(query, out_path, scrolls),
            text=True,
            capture_output=True,
            check=False,
            timeout=EGO_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise EgoError(f"ego-browser 실행 실패: {exc}") from exc
    if proc.returncode != 0:
        raise EgoError(f"ego-browser 종료 코드 {proc.returncode}")
    if not out_path.exists():
        raise EgoError("결과 파일이 생기지 않았다")
    try:
        _check_result(out_path)
    except EgoError:
        out_path.unlink(missing_ok=True)
        raise
