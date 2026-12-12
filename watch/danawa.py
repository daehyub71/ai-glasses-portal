"""다나와 카테고리 화면 글(document.body.innerText)을 상품 블록으로 나눈다."""

import re
from dataclasses import dataclass
from typing import Literal

Kind = Literal["official", "overseas", "unlabeled"]

_RANK_RE = re.compile(r"^(\d{1,3})(?=[A-Za-z가-힣\[])(.+)$")
_MALL_RE = re.compile(r"^\d+몰$")
_PRICE_RE = re.compile(r"^\d{1,3}(?:,\d{3})*$")
_NEW_SUFFIX_RE = re.compile(r"\s*NEW$")
_AD_MARK = "광고상품이며"
# 두 번째 이후 블록의 순위 줄 앞 줄은 이 표식으로 시작해야 한다(설명 줄 오탐 방지).
# 「원」 한 줄은 광고 상품의 가격 줄(몰 줄 없음)이 끝난 자리다 — 그 바로 뒤 순위 줄은 새 블록.
_BLOCK_MARKERS: tuple[str, ...] = ("VS상품비교에 추가", "New 새로워진")
_SPONSORED_END = "원"
# 순위 줄 허용 간격: 직전 순위 이상 · 직전 + 이 값 이하(중복 · 건너뜀 허용, 설명 줄 오탐 방지)
MAX_RANK_GAP = 3


@dataclass(frozen=True)
class Offer:
    """상품 한 가격 묶음(정식 · 해외구매 · 구분 없음).

    Attributes:
        kind: 구분. 줄이 없으면 unlabeled.
        option: 구분 줄의 `, ` 뒤 옵션. 없으면 빈 문자열.
        price: 가격(원).
        malls: 판매 몰 수.
    """

    kind: Kind
    option: str
    price: int
    malls: int


@dataclass(frozen=True)
class Listing:
    """순위가 붙은 상품 블록 하나.

    Attributes:
        rank: 화면 순위.
        name: 상품 이름(끝의 NEW 는 뺀다).
        offers: 가격 묶음 목록.
    """

    rank: int
    name: str
    offers: tuple[Offer, ...]


def _offer_at(lines: list[str], index: int) -> Offer:
    """가격 숫자 줄 위치에서 가격 묶음을 만든다.

    Args:
        lines: 화면 글 줄 목록.
        index: 가격 숫자 줄의 위치.

    Returns:
        구분 · 옵션 · 가격 · 몰 수가 담긴 Offer.
    """
    price = int(lines[index].replace(",", ""))
    malls = int(lines[index + 2][:-1])
    kind: Kind = "unlabeled"
    option = ""
    prev = lines[index - 1] if index > 0 else ""
    head, _, rest = prev.partition(",")
    if head.strip() in ("정품", "해외구매"):
        kind = "official" if head.strip() == "정품" else "overseas"
        option = rest.strip()
    return Offer(kind=kind, option=option, price=price, malls=malls)


def _starts_block(rank: int, last_rank: int, lines: list[str], index: int) -> bool:
    """이 순위 줄이 새 상품 블록의 시작인지 본다.

    첫 블록은 순위 1 이어야 한다. 그 뒤는 직전 순위 이상 · 직전 + MAX_RANK_GAP 이하이고,
    바로 앞의 비어 있지 않은 줄이 블록 표식(VS상품비교에 추가 · New 새로워진)으로 시작해야 한다.

    Args:
        rank: 순위 줄의 순위.
        last_rank: 직전에 받아들인 순위(없으면 0).
        lines: 화면 글 줄 목록(앞뒤 공백 제거).
        index: 순위 줄의 위치.

    Returns:
        새 블록이면 True.
    """
    if last_rank == 0:
        return rank == 1
    if not (last_rank <= rank <= last_rank + MAX_RANK_GAP):
        return False
    previous = next((lines[i] for i in range(index - 1, -1, -1) if lines[i]), "")
    return previous == _SPONSORED_END or previous.startswith(_BLOCK_MARKERS)


def parse_category_text(text: str) -> list[Listing]:
    """화면 글에서 순위가 붙은 상품 블록을 뽑는다.

    순위 없는 광고 상품은 버리고, 가격 묶음(숫자 줄 + `원` + `N몰`)만 블록에 붙인다.

    Args:
        text: 브라우저로 읽은 화면 글 전문.

    Returns:
        순위 순서대로 정렬된 Listing 목록. 블록이 하나도 없으면 빈 목록.
    """
    lines = [line.strip() for line in text.splitlines()]
    blocks: list[tuple[int, str, list[Offer]]] = []
    current: list[Offer] | None = None
    last_rank = 0
    index = 0
    while index < len(lines):
        line = lines[index]
        found = None if _MALL_RE.match(line) else _RANK_RE.match(line)
        name = _NEW_SUFFIX_RE.sub("", found.group(2)).strip() if found else ""
        if line.startswith(_AD_MARK):
            current = None
        elif (
            found
            and _starts_block(int(found.group(1)), last_rank, lines, index)
            and len(name) >= 2
        ):
            last_rank = int(found.group(1))
            current = []
            blocks.append((last_rank, name, current))
        elif (
            current is not None
            and _PRICE_RE.match(line)
            and index + 2 < len(lines)
            and lines[index + 1] == "원"
            and _MALL_RE.match(lines[index + 2])
        ):
            current.append(_offer_at(lines, index))
            index += 3
            continue
        index += 1
    return [Listing(rank=rank, name=name, offers=tuple(offers)) for rank, name, offers in blocks]
