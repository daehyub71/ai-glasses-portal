"""상품 이름을 제품 id 로 맞춘다(규칙 파일 기반)."""

import json
from dataclasses import dataclass
from pathlib import Path

# 제외어 검사 전에 걸러낼 렌즈 색 이름(이클립스 ↔ 클립 오탐)
FALSE_POSITIVE_WORDS: tuple[str, ...] = ("이클립스",)
COMMON_EXCLUDES: tuple[str, ...] = (
    "클립",
    "교체 렌즈",
    "교체렌즈",
    "케이스",
    "필름",
    "코받침",
    "스트랩",
)


@dataclass(frozen=True)
class Rule:
    """제품 이름 규칙 하나.

    Attributes:
        product_id: 제품 id.
        all: 모두 들어 있어야 하는 낱말.
        any: 하나라도 들어 있어야 하는 낱말(비면 통과).
        exclude: 하나라도 들어 있으면 안 되는 낱말.
    """

    product_id: str
    all: tuple[str, ...]
    any: tuple[str, ...]
    exclude: tuple[str, ...]


def _norm(text: str) -> str:
    """소문자로 바꾸고 공백을 뺀다.

    Args:
        text: 원문.

    Returns:
        비교용 문자열.
    """
    return "".join(text.split()).lower()


def load_rules(path: Path) -> list[Rule]:
    """규칙 JSON 파일을 읽는다.

    Args:
        path: 규칙 파일 경로.

    Returns:
        파일 순서대로의 Rule 목록.

    Raises:
        ValueError: 규칙 형식이 잘못된 경우.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("규칙 파일은 목록이어야 합니다")
    rules: list[Rule] = []
    for entry in data:
        if not isinstance(entry, dict) or not isinstance(entry.get("product_id"), str):
            raise ValueError("product_id 가 없는 규칙이 있습니다")
        rules.append(
            Rule(
                product_id=entry["product_id"],
                all=tuple(entry.get("all", [])),
                any=tuple(entry.get("any", [])),
                exclude=tuple(entry.get("exclude", [])),
            )
        )
    return rules


def match_product(name: str, rules: list[Rule]) -> str | None:
    """상품 이름이 맞는 제품 id 를 돌려준다. 위에서부터 첫 일치.

    Args:
        name: 상품 이름.
        rules: 규칙 목록.

    Returns:
        제품 id, 맞는 규칙이 없으면 None.
    """
    text = _norm(name)
    for word in FALSE_POSITIVE_WORDS:
        text = text.replace(_norm(word), "")
    if any(_norm(word) in text for word in COMMON_EXCLUDES):
        return None
    for rule in rules:
        if not all(_norm(word) in text for word in rule.all):
            continue
        if rule.any and not any(_norm(word) in text for word in rule.any):
            continue
        if any(_norm(word) in text for word in rule.exclude):
            continue
        return rule.product_id
    return None
