"""네이버 API HUB 공용 설정 — 인증서 · 시간 제한 · 요청 함수 타입.

2026-12-11 뉴스 · 블로그 검색 호출은 제거했다(네이버 검색 API 약관: 저장 · 가공 · AI 입력 금지 →
뉴스는 언론사 RSS, 단서는 같은 RSS). 검색어 트렌드(`hub_api.py`)만 이 모듈을 쓴다.
"""

from __future__ import annotations

import ssl
import urllib.request
from collections.abc import Callable
from typing import Final

CERT_FILE: Final[str] = "/etc/ssl/cert.pem"
TIMEOUT_S: Final[float] = 15.0

# (요청, 제한 시간, SSL 설정) -> 응답 본문 바이트
Opener = Callable[[urllib.request.Request, float, ssl.SSLContext], bytes]


def _default_opener(req: urllib.request.Request, timeout: float, context: ssl.SSLContext) -> bytes:
    """실제 네트워크로 요청한다."""
    with urllib.request.urlopen(req, timeout=timeout, context=context) as resp:
        body: bytes = resp.read()
    return body

