"""NAVER API HUB 검색어 트렌드 호출(opener 주입).

키 값은 로그나 예외 메시지에 넣지 않는다. HTTP 오류는 상태 코드만 남긴다.
"""

from __future__ import annotations

import json
import ssl
import urllib.error
import urllib.request
from typing import Any, Final

from pipeline.naver_api import CERT_FILE, TIMEOUT_S, Opener, _default_opener

SEARCH_TREND_URL: Final[str] = "https://naverapihub.apigw.ntruss.com/search-trend/v1/search"
MAX_GROUPS: Final[int] = 5
MAX_KEYWORDS: Final[int] = 20


class HubApiError(Exception):
    """NAVER API HUB 호출 실패. 상태 코드만 가진다."""

    def __init__(self, status: int) -> None:
        """HTTP 상태 코드를 받는다.

        Args:
            status: HTTP 상태 코드(연결 실패면 0).
        """
        super().__init__(f"NAVER API HUB 실패 (HTTP {status})")
        self.status = status


def search_trend(
    client_id: str,
    client_secret: str,
    start: str,
    end: str,
    groups: list[dict[str, Any]],
    *,
    time_unit: str = "week",
    opener: Opener | None = None,
) -> dict[str, Any]:
    """검색어 트렌드 한 묶음을 호출한다.

    Args:
        client_id: NAVER API HUB 키 ID.
        client_secret: NAVER API HUB 키 시크릿.
        start: 시작 날짜(YYYY-MM-DD).
        end: 끝 날짜(YYYY-MM-DD).
        groups: `[{"groupName": ..., "keywords": [...]}]`. 그룹 최대 5개, 그룹당 검색어 최대 20개.
        time_unit: 집계 단위(`week` 등).
        opener: 요청 함수(테스트에서는 가짜 함수를 넣는다).

    Returns:
        응답 JSON(객체).

    Raises:
        ValueError: 그룹 또는 검색어 개수가 한도를 넘을 때.
        HubApiError: HTTP 오류 또는 연결 실패.
    """
    if len(groups) > MAX_GROUPS:
        raise ValueError(f"검색어 그룹은 최대 {MAX_GROUPS}개다 (입력 {len(groups)}개)")
    for group in groups:
        count = len(group["keywords"])
        if count > MAX_KEYWORDS:
            raise ValueError(f"그룹당 검색어는 최대 {MAX_KEYWORDS}개다 (입력 {count}개)")
    body = {
        "startDate": start,
        "endDate": end,
        "timeUnit": time_unit,
        "keywordGroups": groups,
    }
    req = urllib.request.Request(
        SEARCH_TREND_URL,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        method="POST",
    )
    req.add_header("X-NCP-APIGW-API-KEY-ID", client_id)
    req.add_header("X-NCP-APIGW-API-KEY", client_secret)
    req.add_header("Content-Type", "application/json")
    context = ssl.create_default_context(cafile=CERT_FILE)
    send = opener or _default_opener
    try:
        raw = send(req, TIMEOUT_S, context)
    except urllib.error.HTTPError as exc:
        raise HubApiError(exc.code) from None
    except (urllib.error.URLError, OSError):
        raise HubApiError(0) from None
    data: dict[str, Any] = json.loads(raw.decode("utf-8"))
    return data
