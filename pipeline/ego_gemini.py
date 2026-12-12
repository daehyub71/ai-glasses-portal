"""ego lite 로 Gemini 웹 앱에 요약을 맡기는 백엔드.

API 키를 쓰지 않는다. 로그인 · 사람 확인 화면이면 우회하지 않고 예외를 올린다
(그러면 summarize 가 다음 백엔드로 넘어간다).
"""

from __future__ import annotations

import json
import subprocess
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, Final

SCRIPT: Final[str] = "ego_gemini.mjs"
LIMIT_S: Final[int] = 150
TIMEOUT_S: Final[int] = 180


class GeminiWebError(Exception):
    """Gemini 웹 앱 호출 실패(로그인 · 사람 확인 · 시간 초과 · 빈 답 포함)."""


def gemini_backend() -> Callable[[str], str]:
    """프롬프트를 Gemini 웹 앱에 넣고 답 글을 읽는 함수를 돌려준다.

    Returns:
        프롬프트를 받아 답 글을 돌려주는 함수. 실패하면 GeminiWebError.
    """

    def call(prompt: str) -> str:
        source = (Path(__file__).parent / SCRIPT).read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory(prefix="gemini-ego-") as tmp:
            job_path = Path(tmp) / "job.json"
            out_path = Path(tmp) / "out.json"
            job: dict[str, Any] = {
                "prompt": prompt,
                "out": str(out_path),
                "limit_ms": LIMIT_S * 1000,
                "space": f"ai-glasses gemini {time.time_ns()}",
            }
            job_path.write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")
            try:
                subprocess.run(
                    ["ego-browser", "nodejs"],
                    input=source.replace("__JOB__", json.dumps(str(job_path)), 1),
                    capture_output=True,
                    text=True,
                    timeout=TIMEOUT_S,
                    check=False,
                )
            except (subprocess.TimeoutExpired, OSError) as exc:
                raise GeminiWebError(f"ego-browser 실행 실패: {type(exc).__name__}") from exc
            try:
                result = json.loads(out_path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise GeminiWebError("ego-browser 결과가 없다") from exc
        if not isinstance(result, dict):
            raise GeminiWebError("ego-browser 결과가 객체가 아니다")
        if result.get("blocked"):
            raise GeminiWebError(f"{result['blocked']} — 브라우저에서 직접 확인이 필요하다")
        if result.get("error"):
            raise GeminiWebError(f"Gemini 웹 앱 실패: {result['error']}")
        text = str(result.get("text") or "")
        if not text.strip():
            raise GeminiWebError("Gemini 웹 앱 답이 비었다")
        return text

    return call
