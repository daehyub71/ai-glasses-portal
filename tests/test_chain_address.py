"""pipeline.stores 주소 나누기(도로명 · 지번 · 줄임 시도) 단위 테스트."""

import pytest

from pipeline.stores import (
    JibunAddr,
    RoadAddr,
    normalize_sido,
    split_chain_address,
    split_jibun_address,
    split_road_address,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("경기 하남시 미사대로 750 스타필드 하남 1F", "경기도 하남시 미사대로 750"),
        ("서울시특별시 중구 남대문로 81, 롯데면세점 10F", "서울특별시 중구 남대문로 81"),
        ("서울시 송파구 올림픽로 300 롯데월드타워 쇼핑몰 1F", "서울특별시 송파구 올림픽로 300"),
        ("서울특별시 중구 소공로63, 신세계 백화점 신관 1F", "서울특별시 중구 소공로 63"),
        (
            "경기도 성남시 분당구 판교역로146번길 20, 현대백화점 1F",
            "경기도 성남시 분당구 판교역로146번길 20",
        ),
        ("서울시 강남구 압구정로 46길 50", "서울특별시 강남구 압구정로46길 50"),
        (
            "경기 수원시 권선구 서둔동 세화로 134번길 31",
            "경기도 수원시 권선구 서둔동 세화로134번길 31",
        ),
        (
            "경기 수원시 영통구 광교중앙로 124 갤러리아백화점 1F",
            "경기도 수원시 영통구 광교중앙로 124",
        ),
    ],
)
def test_chain_address_road_forms(text: str, expected: str) -> None:
    addr = split_road_address(text)
    assert isinstance(addr, RoadAddr)
    assert addr.address_road == expected


def test_chain_address_normalize_sido_only_touches_head() -> None:
    assert normalize_sido("서울 강남구 대치동 509") == "서울특별시 강남구 대치동 509"
    assert normalize_sido("강남 서울 기타") == "강남 서울 기타"


def test_chain_address_jibun_basic_with_floor_tail() -> None:
    addr = split_jibun_address("서울 강남구 대치동 509 하이마트사옥 지하 1층")
    assert addr == JibunAddr(
        sido="서울특별시",
        sgg="강남구",
        emd="대치동",
        ri=None,
        san=False,
        bon=509,
        bu=None,
        address="서울특별시 강남구 대치동 509",
    )


def test_chain_address_jibun_with_bu_and_two_word_sigungu() -> None:
    addr = split_jibun_address("경기 수원시 영통구 영통동 1025-3")
    assert addr is not None
    assert (addr.sgg, addr.emd, addr.bon, addr.bu) == ("수원시 영통구", "영통동", 1025, 3)
    assert addr.address == "경기도 수원시 영통구 영통동 1025-3"


def test_chain_address_jibun_with_ri() -> None:
    addr = split_jibun_address("경기 여주시 능서면 명확리 123")
    assert addr is not None
    assert (addr.emd, addr.ri, addr.bon) == ("능서면", "명확리", 123)
    assert addr.address == "경기도 여주시 능서면 명확리 123"


def test_chain_address_jibun_san_marker() -> None:
    addr = split_jibun_address("인천 중구 운서동 산 12-3")
    assert addr is not None
    assert addr.san is True
    assert (addr.bon, addr.bu) == (12, 3)
    assert addr.address == "인천광역시 중구 운서동 산 12-3"


def test_chain_address_jibun_gaga_dong_with_road_like_name() -> None:
    addr = split_jibun_address("서울 용산구 한강로3가 40-999 용산역 아이파크몰 리빙파크 4층")
    assert addr is not None
    assert addr.emd == "한강로3가"
    assert (addr.bon, addr.bu) == (40, 999)


@pytest.mark.parametrize(
    "text",
    ["서울 강남구 대치동", "부산 해운대구 우동 1", "서울 강남구", "", "서울 강남구 대치동 가나다"],
)
def test_chain_address_jibun_rejects_bad_forms(text: str) -> None:
    assert split_jibun_address(text) is None


def test_chain_address_road_rejects_jibun_like_text() -> None:
    assert split_road_address("서울 용산구 한강로3가 40-999") is None


def test_chain_address_split_prefers_kind_then_falls_back() -> None:
    jibun_first = split_chain_address("서울 강남구 대치동 509", "jibun")
    assert isinstance(jibun_first, JibunAddr)
    road_text = "서울특별시 중구 소공로63, 신세계"
    assert isinstance(split_chain_address(road_text, "road"), RoadAddr)
    # 지번 표기인데 도로명 꼴로만 맞는 줄은 도로명으로 받는다
    assert isinstance(split_chain_address(road_text, "jibun"), RoadAddr)
    # 어느 쪽으로도 안 맞으면 None
    assert split_chain_address("서울 강남구", "road") is None
