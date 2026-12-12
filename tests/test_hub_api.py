"""pipeline.hub_api — NAVER API HUB 검색어 트렌드 호출(opener 주입)."""

import json
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlparse

import pytest

from pipeline.hub_api import HubApiError, search_trend


def _groups(count: int, keywords: int = 2) -> list[dict[str, Any]]:
    """테스트용 검색어 그룹을 만든다(지어낸 이름)."""
    return [
        {"groupName": f"g{i}", "keywords": [f"k{i}-{j}" for j in range(keywords)]}
        for i in range(count)
    ]


def test_search_trend_builds_request_and_returns_json() -> None:
    seen: list[urllib.request.Request] = []

    def opener(req: urllib.request.Request, timeout: float, context: object) -> bytes:
        seen.append(req)
        assert timeout == 15
        return b'{"results": []}'

    result = search_trend("cid", "csec", "2025-12-13", "2026-12-11", _groups(2), opener=opener)
    assert result == {"results": []}
    req = seen[0]
    parsed = urlparse(req.full_url)
    assert parsed.netloc == "naverapihub.apigw.ntruss.com"
    assert parsed.path == "/search-trend/v1/search"
    assert req.get_method() == "POST"
    assert req.get_header("X-ncp-apigw-api-key-id") == "cid"
    assert req.get_header("X-ncp-apigw-api-key") == "csec"
    assert req.get_header("Content-type") == "application/json"
    assert json.loads(req.data or b"") == {
        "startDate": "2025-12-13",
        "endDate": "2026-12-11",
        "timeUnit": "week",
        "keywordGroups": _groups(2),
    }


def test_search_trend_rejects_more_than_five_groups() -> None:
    def opener(req: urllib.request.Request, timeout: float, context: object) -> bytes:
        raise AssertionError("호출되면 안 된다")

    with pytest.raises(ValueError):
        search_trend("cid", "csec", "2025-12-13", "2026-12-11", _groups(6), opener=opener)


def test_search_trend_rejects_more_than_twenty_keywords() -> None:
    def opener(req: urllib.request.Request, timeout: float, context: object) -> bytes:
        raise AssertionError("호출되면 안 된다")

    with pytest.raises(ValueError):
        search_trend(
            "cid", "csec", "2025-12-13", "2026-12-11", _groups(1, keywords=21), opener=opener
        )


def test_search_trend_http_error_hides_keys() -> None:
    def opener(req: urllib.request.Request, timeout: float, context: object) -> bytes:
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, None)

    with pytest.raises(HubApiError) as info:
        search_trend(
            "cid-secret-value", "csec-value", "2025-12-13", "2026-12-11", _groups(1), opener=opener
        )
    assert info.value.status == 403
    assert "cid-secret-value" not in str(info.value)
    assert "csec-value" not in str(info.value)


def test_search_trend_connection_error_has_status_zero() -> None:
    def opener(req: urllib.request.Request, timeout: float, context: object) -> bytes:
        raise urllib.error.URLError("연결 실패")

    with pytest.raises(HubApiError) as info:
        search_trend("cid", "csec", "2025-12-13", "2026-12-11", _groups(1), opener=opener)
    assert info.value.status == 0
