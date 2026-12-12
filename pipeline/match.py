"""글(기사 제목 · 영상 제목)에서 제품과 주제를 찾는다(별칭 파일 기반)."""

import json
from pathlib import Path
from typing import NotRequired, TypedDict


class ProductAlias(TypedDict):
    """제품 하나의 별칭 규칙."""

    groups: list[list[str]]
    exclude: list[str]
    loose_groups: NotRequired[list[list[str]]]


class Aliases(TypedDict):
    """별칭 파일 전체."""

    topic: list[str]
    products: dict[str, ProductAlias]


def normalize(text: str) -> str:
    """비교용으로 소문자로 바꾸고 공백을 뺀다.

    Args:
        text: 원문.

    Returns:
        공백 없는 소문자 문자열.
    """
    return "".join(text.split()).lower()


def load_aliases(path: Path) -> Aliases:
    """별칭 파일(`data/product_aliases.json`)을 읽는다.

    Args:
        path: 파일 경로.

    Returns:
        별칭 자료.
    """
    data: Aliases = json.loads(path.read_text(encoding="utf-8"))
    return data


def match_products(text: str, aliases: Aliases, loose: bool = False) -> list[str]:
    """글에 나온 제품 id 를 별칭 파일 순서대로 돌려준다.

    한 묶음(group)의 낱말이 전부 들어 있으면 그 제품이다. 제외어가 하나라도
    있으면 그 제품은 뺀다.

    Args:
        text: 제목 등 원문.
        aliases: 별칭 자료.
        loose: 느슨한 묶음(`loose_groups`)도 쓸지. 기사 제목처럼 해시태그 · 비교 나열이
            없는 글에만 켠다(영상 제목에서는 다른 제품에 잘못 붙었다).

    Returns:
        제품 id 목록(중복 없음).
    """
    norm = normalize(text)
    found: list[str] = []
    for product_id, rule in aliases["products"].items():
        if any(normalize(word) in norm for word in rule["exclude"]):
            continue
        groups = rule["groups"] + (rule.get("loose_groups", []) if loose else [])
        if any(all(normalize(word) in norm for word in group) for group in groups):
            found.append(product_id)
    return found


def is_on_topic(text: str, aliases: Aliases) -> bool:
    """글이 AI 안경 주제 낱말을 담고 있는지 본다.

    Args:
        text: 제목 등 원문.
        aliases: 별칭 자료.

    Returns:
        주제 낱말이 하나라도 있으면 True.
    """
    norm = normalize(text)
    return any(normalize(word) in norm for word in aliases["topic"])
