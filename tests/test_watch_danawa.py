"""watch.danawa (화면 글 파싱) 단위 테스트."""

from pathlib import Path

from watch.danawa import Listing, Offer, parse_category_text

FIXTURE = Path(__file__).parent / "fixtures" / "watch" / "danawa_sample.txt"


def test_danawa_parse_sample_listing_count() -> None:
    """광고 상품(순위 없음)은 버리고 순위 블록 3개만 나온다."""
    listings = parse_category_text(FIXTURE.read_text(encoding="utf-8"))
    assert [item.rank for item in listings] == [1, 2, 3]


def test_danawa_parse_strips_new_suffix_and_rank() -> None:
    """이름 앞 순위 숫자와 끝 NEW 를 뗀다."""
    listings = parse_category_text(FIXTURE.read_text(encoding="utf-8"))
    assert listings[0].name == "가상 브랜드 웨이페어러 3세대 매트블랙/투명"
    assert listings[1].name == "가상 이븐 G2 AI글래스 A타입"
    assert listings[2].name == "가상 젠틀 아이웨어 샘플"


def test_danawa_parse_offer_kinds_and_options() -> None:
    """정품 · 해외구매 구분, 뒤 옵션, 몰 수를 읽는다."""
    listings = parse_category_text(FIXTURE.read_text(encoding="utf-8"))
    first = listings[0]
    assert first.offers == (
        Offer(kind="official", option="", price=681500, malls=7),
        Offer(kind="overseas", option="라지", price=1234500, malls=2),
    )
    second = listings[1]
    assert second.offers == (Offer(kind="official", option="스탠다드", price=523700, malls=4),)


def test_danawa_parse_unlabeled_offer() -> None:
    """구분 줄이 없는 가격 묶음은 unlabeled 다."""
    listings = parse_category_text(FIXTURE.read_text(encoding="utf-8"))
    assert listings[2].offers == (Offer(kind="unlabeled", option="", price=977000, malls=1),)


def test_danawa_parse_ignores_advertisement_block_prices() -> None:
    """순위 없는 광고 상품의 가격은 어떤 상품에도 붙지 않는다."""
    listings = parse_category_text(FIXTURE.read_text(encoding="utf-8"))
    prices = [offer.price for item in listings for offer in item.offers]
    assert 111000 not in prices


def test_danawa_parse_empty_when_no_block() -> None:
    """순위 블록이 하나도 없으면 빈 목록이다(화면이 바뀐 경우)."""
    assert parse_category_text("아무 관계 없는 문장\n원\n3몰\n") == []


def test_danawa_parse_listing_type() -> None:
    """반환 타입은 Listing 이다."""
    listings = parse_category_text(FIXTURE.read_text(encoding="utf-8"))
    assert all(isinstance(item, Listing) for item in listings)


def test_danawa_parse_rejects_non_sequential_rank_lines() -> None:
    """설명 줄의 숫자+글자는 순위가 아니다. 직전 순위 이상 · 3칸 안만 받는다."""
    text = (
        "1가상 알파 글래스\n"
        "정품\n1,000\n원\n1몰\nVS상품비교에 추가\n"
        "2가상 베타 글래스\n"
        "정품\n2,000\n원\n2몰\nVS상품비교에 추가\n"
        "1세대보다 2배 늘어난 사용 시간\n"
        "9세대 늘어난 사용 시간\n"
        "3개\n"
        "VS상품비교에 추가\n"
        "3가상 감마 글래스\n"
        "정품\n3,000\n원\n3몰\n"
    )
    listings = parse_category_text(text)
    assert [item.name for item in listings] == [
        "가상 알파 글래스",
        "가상 베타 글래스",
        "가상 감마 글래스",
    ]
    assert listings[1].offers == (Offer(kind="official", option="", price=2000, malls=2),)
    assert listings[2].offers == (Offer(kind="official", option="", price=3000, malls=3),)


def test_danawa_parse_keeps_duplicate_and_skipped_ranks() -> None:
    """화면의 중복 · 건너뛴 순위는 그대로 블록이 된다."""
    text = (
        "1가상 알파\n정품\n1,000\n원\n1몰\nVS상품비교에 추가\n"
        "1가상 베타\n정품\n2,000\n원\n2몰\nVS상품비교에 추가\n"
        "4가상 감마\nVS상품비교에 추가\n"
    )
    assert [item.rank for item in parse_category_text(text)] == [1, 1, 4]


def test_danawa_parse_one_char_name_is_not_a_block() -> None:
    """이름이 한 글자뿐인 줄은 블록이 아니다."""
    assert parse_category_text("1개\n정품\n1,000\n원\n1몰\n") == []


MARKERS = Path(__file__).parent / "fixtures" / "watch" / "danawa_markers.txt"


def test_danawa_parse_new_block_needs_marker_before_rank_line() -> None:
    """순위 줄은 바로 앞 줄이 VS상품비교에 추가 · New 새로워진일 때만 새 블록이다.

    설명 줄(1세대보다 2배 늘어난 ..., 3K 동영상 촬영 가능)은 블록 안에 남고 가격을 가져가지 않는다.
    """
    listings = parse_category_text(MARKERS.read_text(encoding="utf-8"))
    assert [item.rank for item in listings] == [1, 2, 3]
    assert listings[0].offers == (
        Offer(kind="unlabeled", option="", price=555000, malls=2),
        Offer(kind="overseas", option="라지", price=640000, malls=1),
    )
    assert listings[1].offers == (Offer(kind="official", option="", price=777000, malls=4),)


def test_danawa_parse_rank_without_marker_is_not_a_block() -> None:
    """앞 줄에 표식이 없는 순위 줄은 블록이 아니다(순위 범위 조건과 별개로)."""
    text = (
        "1가상 알파\n정품\n1,000\n원\n1몰\nVS상품비교에 추가\n"
        "관심\n2가상 베타\n정품\n2,000\n원\n2몰\nVS상품비교에 추가\n"
    )
    listings = parse_category_text(text)
    assert [item.name for item in listings] == ["가상 알파"]
    assert listings[0].offers == (
        Offer(kind="official", option="", price=1000, malls=1),
        Offer(kind="official", option="", price=2000, malls=2),
    )


def test_danawa_parse_block_after_sponsored_price_line_counts() -> None:
    """광고 상품의 가격 줄(…원, 몰 줄 없음) 바로 뒤의 순위 줄도 새 블록이다."""
    text = (
        "1가상 알파 글래스\n정품\n1,000\n원\n1몰\nVS상품비교에 추가\n"
        "광고\n830,000\n원\n"
        "2가상 베타 글래스\n정품\n2,000\n원\n2몰\nVS상품비교에 추가\n"
    )
    listings = parse_category_text(text)
    assert [item.name for item in listings] == ["가상 알파 글래스", "가상 베타 글래스"]
    assert listings[1].offers == (Offer(kind="official", option="", price=2000, malls=2),)
