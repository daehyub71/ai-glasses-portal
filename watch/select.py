"""제품별 kind 별 최저가를 고른다. 제품별 허용가보다 낮은 이상 값은 버린다."""

from dataclasses import dataclass

from watch.danawa import Listing
from watch.match import Rule, match_product


@dataclass(frozen=True)
class Pick:
    """선택된 최저가 한 건.

    Attributes:
        price: 가격(원).
        name: 상품 이름.
        option: 옵션.
        malls: 판매 몰 수.
    """

    price: int
    name: str
    option: str
    malls: int


@dataclass(frozen=True)
class DroppedOffer:
    """이상 값으로 버린 가격 한 건.

    Attributes:
        product_id: 제품 id.
        kind: official · overseas · unlabeled.
        name: 상품 이름.
        price: 버린 가격(원).
    """

    product_id: str
    kind: str
    name: str
    price: int


def _rank_key(pick: Pick) -> tuple[int, int]:
    """최저가 비교 키: 가격 오름차순, 같으면 몰 수 내림차순.

    Args:
        pick: 비교할 Pick.

    Returns:
        정렬 키.
    """
    return (pick.price, -pick.malls)


def _split(
    listings: list[Listing],
    rules: list[Rule],
    floors: dict[str, int] | None,
) -> tuple[dict[str, dict[str, Pick]], list[DroppedOffer]]:
    """최저가 표와 버린 값 목록을 함께 만든다.

    Args:
        listings: 파싱된 상품 블록 목록.
        rules: 제품 이름 규칙.
        floors: 제품 id → 최저 허용가(원). None 이면 거르지 않는다.

    Returns:
        (제품 id → kind → Pick, 버린 값 목록).
    """
    lowest: dict[str, dict[str, Pick]] = {}
    dropped: list[DroppedOffer] = []
    for item in listings:
        product_id = match_product(item.name, rules)
        if product_id is None:
            continue
        slot = lowest.setdefault(product_id, {})
        floor = floors.get(product_id) if floors else None
        for offer in item.offers:
            if floor is not None and offer.price < floor:
                dropped.append(
                    DroppedOffer(
                        product_id=product_id, kind=offer.kind, name=item.name, price=offer.price
                    )
                )
                continue
            candidate = Pick(
                price=offer.price, name=item.name, option=offer.option, malls=offer.malls
            )
            current = slot.get(offer.kind)
            if current is None or _rank_key(candidate) < _rank_key(current):
                slot[offer.kind] = candidate
    return {pid: kinds for pid, kinds in lowest.items() if kinds}, dropped


def lowest_by_product(
    listings: list[Listing],
    rules: list[Rule],
    floors: dict[str, int] | None = None,
) -> dict[str, dict[str, Pick]]:
    """제품 id → kind → 최저가를 만든다. 같은 가격이면 몰 수가 많은 쪽.

    Args:
        listings: 파싱된 상품 블록 목록.
        rules: 제품 이름 규칙.
        floors: 제품 id → 최저 허용가(원). 이보다 낮은 가격은 버린다.

    Returns:
        제품 id 별, kind(official · overseas · unlabeled) 별 Pick.
    """
    return _split(listings, rules, floors)[0]


def dropped_offers(
    listings: list[Listing],
    rules: list[Rule],
    floors: dict[str, int] | None,
) -> list[DroppedOffer]:
    """허용가보다 낮아 버린 가격 목록을 돌려준다.

    Args:
        listings: 파싱된 상품 블록 목록.
        rules: 제품 이름 규칙.
        floors: 제품 id → 최저 허용가(원).

    Returns:
        버린 DroppedOffer 목록.
    """
    return _split(listings, rules, floors)[1]
