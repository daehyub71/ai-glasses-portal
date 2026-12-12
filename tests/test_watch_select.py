"""watch.select (제품별 최저가 고르기) 단위 테스트."""

from watch.danawa import Listing, Offer
from watch.match import Rule
from watch.select import DroppedOffer, Pick, dropped_offers, lowest_by_product

RULES = [Rule(product_id="p1", all=("알파",), any=(), exclude=())]


def _listing(rank: int, name: str, *offers: Offer) -> Listing:
    """테스트용 상품 블록을 만든다."""
    return Listing(rank=rank, name=name, offers=tuple(offers))


def test_select_lowest_per_kind() -> None:
    """같은 제품의 여러 블록 중 kind 별 최저가를 고른다."""
    listings = [
        _listing(1, "알파 A", Offer("official", "", 500, 2), Offer("overseas", "", 300, 1)),
        _listing(2, "알파 B", Offer("official", "블랙", 450, 3)),
    ]
    result = lowest_by_product(listings, RULES)
    assert result["p1"]["official"] == Pick(price=450, name="알파 B", option="블랙", malls=3)
    assert result["p1"]["overseas"] == Pick(price=300, name="알파 A", option="", malls=1)


def test_select_tie_prefers_more_malls() -> None:
    """같은 가격이면 몰 수가 많은 쪽이다."""
    listings = [
        _listing(1, "알파 A", Offer("official", "", 500, 1)),
        _listing(2, "알파 B", Offer("official", "", 500, 4)),
    ]
    result = lowest_by_product(listings, RULES)
    assert result["p1"]["official"].name == "알파 B"


def test_select_unlabeled_kept_separately() -> None:
    """구분 없는 가격은 official 로 치지 않고 unlabeled 키에 둔다."""
    listings = [_listing(1, "알파 A", Offer("unlabeled", "", 400, 2))]
    result = lowest_by_product(listings, RULES)
    assert "official" not in result["p1"]
    assert result["p1"]["unlabeled"].price == 400


def test_select_skips_unmatched_products() -> None:
    """규칙에 없는 상품은 결과에 들어가지 않는다."""
    listings = [_listing(1, "전혀 다른 것", Offer("official", "", 100, 1))]
    assert lowest_by_product(listings, RULES) == {}


def test_select_floor_drops_implausibly_low_offer() -> None:
    """제품 최저 허용가보다 낮은 가격은 버리고 최저가로 치지 않는다."""
    listings = [
        _listing(1, "알파 A", Offer("official", "", 12340, 5)),
        _listing(2, "알파 B", Offer("official", "", 500, 2)),
    ]
    result = lowest_by_product(listings, RULES, floors={"p1": 200000})
    assert result == {}


def test_select_floor_keeps_value_equal_to_floor() -> None:
    """허용가와 같은 가격은 버리지 않는다(미만만 버림)."""
    listings = [_listing(1, "알파 A", Offer("official", "", 200000, 1))]
    result = lowest_by_product(listings, RULES, floors={"p1": 200000})
    assert result["p1"]["official"].price == 200000


def test_select_without_floor_keeps_everything() -> None:
    """floors 를 주지 않으면 기존처럼 모두 본다."""
    listings = [_listing(1, "알파 A", Offer("official", "", 12340, 5))]
    assert lowest_by_product(listings, RULES)["p1"]["official"].price == 12340


def test_dropped_offers_lists_name_and_price() -> None:
    """버린 값은 제품 id · kind · 이름 · 가격으로 따로 얻을 수 있다."""
    listings = [
        _listing(1, "알파 A", Offer("official", "", 12340, 5)),
        _listing(2, "알파 B", Offer("overseas", "", 300000, 1)),
    ]
    dropped = dropped_offers(listings, RULES, floors={"p1": 200000})
    assert dropped == [DroppedOffer(product_id="p1", kind="official", name="알파 A", price=12340)]
