"""매장 제보 관리의 순수 함수 — D1 질의 문장과 제보 → 매장 후보 변환.

실제 DB 호출은 `scripts/reports_admin.py` 가 맡는다. 이 모듈은 아무것도 부르지 않는다.
제보자가 찍은 자리(pin)는 후보에 옮기지 않는다 — 좌표는 공공 주소 DB 로만 붙인다(N8).
"""

import json
import re
import unicodedata
from collections.abc import Mapping
from typing import Final

from pipeline.stores import split_road_address, store_id

LIST_LIMIT: Final[int] = 100
REPORT_CHAIN: Final[str] = "report"
# 제보 방문 결과 → 매장 제품 상태(SCHEMA stores.json 의 값). 나머지는 후보가 되지 않는다.
ACTION_STATUS: Final[dict[str, str]] = {
    "tried": "trial_confirmed",
    "bought": "purchase_confirmed",
}
# 주소 맨 앞 시도 이름: 짧은 꼴과 정식 꼴 모두 받는다.
SIDO_FULL: Final[dict[str, str]] = {
    "서울": "서울특별시",
    "서울특별시": "서울특별시",
    "경기": "경기도",
    "경기도": "경기도",
    "인천": "인천광역시",
    "인천광역시": "인천광역시",
}

_FLOOR_OR_ROOM: Final[re.Pattern[str]] = re.compile(r"^\d+(층|호|동)$")
# 「판교역로 146번길」처럼 길 이름과 번길이 떨어진 꼴은 붙여서 나눈 뒤 다시 띄운다.
_BEON_GIL_GAP: Final[re.Pattern[str]] = re.compile(r"(로|길)\s+(\d+번길)")
_BEON_GIL_JOIN: Final[re.Pattern[str]] = re.compile(r"(로|길)(\d+번길)")
_SELECT_COLUMNS: Final[str] = (
    "id, store_name, address, product_ids, action, visited_on, memo, status, created_at"
)


# 확인 처리 대상 상태: 확인 전 · 확인 대기. 숨긴 줄은 되살리지 않는다.
_CONFIRMABLE: Final[str] = "AND status IN ('unverified','pending')"
# 줄바꿈 · 탭 · 줄 · 문단 구분은 공백으로 바꾼다(지우면 글자가 붙는다).
_LINE_BREAKS: Final[re.Pattern[str]] = re.compile(r"[\t\n\r\v\f\u2028\u2029]")


def clean_text(value: str) -> str:
    """이름 · 주소를 정리한다: NFKC → 줄바꿈류를 공백으로 → 서식(Cf) · 조절(Cc) 글자 제거
    → 공백 정리.

    웹 쪽 `cleanText` 와 같은 뜻이다(제보 검사와 저장이 같은 값을 쓴다).

    Args:
        value: 원문 글.

    Returns:
        정리된 글.
    """
    normalized = _LINE_BREAKS.sub(" ", unicodedata.normalize("NFKC", value))
    kept = "".join(ch for ch in normalized if unicodedata.category(ch) not in ("Cf", "Cc"))
    return " ".join(kept.split())


def _checked_id(report_id: object) -> int:
    """제보 번호를 양의 정수로 검사한다. 문자열 · 실수 · 불린은 거부한다.

    Args:
        report_id: 사용자가 준 번호.

    Returns:
        검사를 통과한 정수.

    Raises:
        ValueError: 정수가 아니거나 0 이하이면.
    """
    if isinstance(report_id, bool) or not isinstance(report_id, int):
        raise ValueError("제보 번호는 정수여야 한다")
    if report_id <= 0:
        raise ValueError("제보 번호는 1 이상이어야 한다")
    return report_id


def build_sql(action: str, report_id: int | None = None) -> str:
    """관리 동작 하나의 SQL 문장을 만든다.

    숫자는 `_checked_id` 로 정수 검사를 거친 뒤에만 문장에 들어간다(wrangler --command 는
    bind 를 받지 않으므로 여기서 검사한다). 문장에 사용자 글자는 들어가지 않는다.
    확인 · 확인 처리는 확인 전(`unverified`, `pending`) 줄에만 걸린다 — 숨긴 줄을 되살리지 않는다.
    `promote` 는 찍은 자리(pin)를 버린다(D19: 좌표는 공공 주소 DB 로만 붙인다).

    Args:
        action: `list` · `get` · `hide` · `confirm` · `promote`.
        report_id: `get` · `hide` · `confirm` · `promote` 의 제보 번호.

    Returns:
        실행할 SQL 한 문장.

    Raises:
        ValueError: 모르는 동작이거나 번호가 맞지 않을 때.
    """
    if action == "list":
        return (
            f"SELECT {_SELECT_COLUMNS} FROM reports "
            f"ORDER BY created_at DESC, id DESC LIMIT {LIST_LIMIT}"
        )
    if action not in ("get", "hide", "confirm", "promote"):
        raise ValueError(f"모르는 동작: {action}")
    number = _checked_id(report_id)
    if action == "get":
        return f"SELECT {_SELECT_COLUMNS} FROM reports WHERE id = {number}"
    if action == "hide":
        return f"UPDATE reports SET status = 'hidden' WHERE id = {number}"
    if action == "confirm":
        return f"UPDATE reports SET status = 'confirmed' WHERE id = {number} {_CONFIRMABLE}"
    return (
        "UPDATE reports SET status = 'confirmed', pin_lat = NULL, pin_lng = NULL "
        f"WHERE id = {number} {_CONFIRMABLE}"
    )


def _address_tokens(address: str) -> list[str]:
    """주소를 낱말로 나누고 층 · 호 · 우편번호 · 괄호 앞까지만 남긴다."""
    kept: list[str] = []
    for token in address.split():
        if token == "우" or token.startswith("(") or _FLOOR_OR_ROOM.match(token):
            break
        kept.append(token)
    return kept


def _as_list(value: object) -> list[object]:
    """목록이면 그대로, 아니면 빈 목록."""
    return list(value) if isinstance(value, list) else []


def to_store_candidate(report: Mapping[str, object], today: str) -> dict[str, object]:
    """승인 전 제보 한 건을 stores.json 모양의 매장 후보로 바꾼다.

    체험(tried) → `trial_confirmed`, 구매(bought) → `purchase_confirmed`. `geo` 는 None
    (제보자가 찍은 자리는 버린다). `evidence_url` · `source_url` 은 None — 사람이 근거를
    채운 뒤에만 자료에 넣는다.

    Args:
        report: DB 한 줄(`store_name`, `address`, `product_ids`, `action`).
        today: 확인 날짜(KST, YYYY-MM-DD).

    Returns:
        매장 후보 사전.

    Raises:
        ValueError: 체험 · 구매가 아니거나, 주소가 수도권 도로명 꼴이 아닐 때.
    """
    action = str(report.get("action", ""))
    status = ACTION_STATUS.get(action)
    if status is None:
        raise ValueError("체험 · 구매 제보만 매장 후보가 된다")

    tokens = _address_tokens(clean_text(str(report.get("address", ""))))
    if len(tokens) < 3 or tokens[0] not in SIDO_FULL:
        raise ValueError("수도권 도로명 주소가 아니다")
    joined = _BEON_GIL_GAP.sub(r"\1\2", " ".join([SIDO_FULL[tokens[0]], *tokens[1:]]))
    road = split_road_address(joined)
    if road is None:
        raise ValueError("도로명 주소(건물번호까지)를 나누지 못했다")
    address_road = _BEON_GIL_JOIN.sub(r"\1 \2", road.address_road)

    raw_ids = report.get("product_ids", [])
    # DB 는 JSON 글로, 테스트 · 호출자는 목록으로 줄 수 있다.
    id_list: list[object] = json.loads(raw_ids) if isinstance(raw_ids, str) else _as_list(raw_ids)
    product_ids = [str(x) for x in id_list]
    products: list[dict[str, object]] = [
        {"product_id": pid, "status": status, "evidence_url": None, "checked_at": today}
        for pid in product_ids
    ]
    return {
        "id": store_id(REPORT_CHAIN, address_road),
        "name": clean_text(str(report.get("store_name", ""))),
        "chain": REPORT_CHAIN,
        "address_road": address_road,
        "sido": road.sido,
        "sgg": road.sgg,
        "geo": None,
        "products": products,
        "hours": None,
        "origin": "report_confirmed",
        "source_url": None,
        "checked_at": today,
    }
