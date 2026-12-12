"""pipeline.geocode (공공 주소 DB 읽기 전용 조회) 단위 테스트. 임시 sqlite 를 쓴다."""

import pathlib
import sqlite3

import pytest

from pipeline.coords import wgs84_to_utmk
from pipeline.geocode import AddrDb
from pipeline.stores import JibunAddr, RoadAddr


def _make_db(path: pathlib.Path) -> None:
    """도로명 · 건물 좌표 표와 읍면동 표를 가진 임시 DB 를 만든다.

    구로구(11530)의 경인로 334 와 같은 이름 · 번호가 다른 시군구(11110)에도 있게 한다.
    """
    x, y = wgs84_to_utmk(126.8574, 37.4971)
    other_x, other_y = wgs84_to_utmk(126.9780, 37.5665)
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE road (sido TEXT, road TEXT, bon INTEGER, bu INTEGER, bmn TEXT)")
    conn.execute("CREATE TABLE bld (bmn TEXT PRIMARY KEY, x REAL, y REAL)")
    conn.execute("CREATE TABLE emd (sido TEXT, sgg TEXT, emd TEXT, ri TEXT, code TEXT)")
    conn.execute("INSERT INTO emd VALUES ('서울특별시', '구로구', '개봉동', '', '1153010200')")
    conn.execute("INSERT INTO emd VALUES ('서울특별시', '종로구', '청운동', '', '1111010100')")
    conn.execute("INSERT INTO road VALUES ('서울특별시', '경인로', 334, 0, '1153010200B')")
    conn.execute("INSERT INTO road VALUES ('서울특별시', '경인로', 334, 0, '1111010100B')")
    conn.execute("INSERT INTO bld VALUES ('1153010200B', ?, ?)", (x, y))
    conn.execute("INSERT INTO bld VALUES ('1111010100B', ?, ?)", (other_x, other_y))
    conn.commit()
    conn.close()


def _addr(road: str = "경인로", bon: int = 334, bu: int | None = None) -> RoadAddr:
    """테스트용 도로명 주소를 만든다."""
    return RoadAddr(
        sido="서울특별시",
        sgg="구로구",
        road=road,
        bon=bon,
        bu=bu,
        address_road=f"서울특별시 구로구 {road} {bon}",
    )


def test_geocode_lookup_returns_lat_lng(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "addr.sqlite"
    _make_db(db)
    with AddrDb(db) as addr_db:
        result = addr_db.lookup(_addr())
    assert result is not None
    lat, lng = result
    assert abs(lat - 37.4971) < 1e-4
    assert abs(lng - 126.8574) < 1e-4


def test_geocode_lookup_missing_road_returns_none(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "addr.sqlite"
    _make_db(db)
    with AddrDb(db) as addr_db:
        assert addr_db.lookup(_addr(road="없는로")) is None


def test_geocode_lookup_without_bu_uses_zero(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "addr.sqlite"
    _make_db(db)
    with AddrDb(db) as addr_db:
        assert addr_db.lookup(_addr(bu=None)) is not None
        assert addr_db.lookup(_addr(bu=1)) is None


def test_geocode_same_road_in_other_sigungu_picks_addressed_district(
    tmp_path: pathlib.Path,
) -> None:
    db = tmp_path / "addr.sqlite"
    _make_db(db)
    with AddrDb(db) as addr_db:
        result = addr_db.lookup(_addr())
    assert result is not None
    assert abs(result[0] - 37.4971) < 1e-4


def test_geocode_unknown_sigungu_returns_none(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "addr.sqlite"
    _make_db(db)
    with AddrDb(db) as addr_db:
        other = RoadAddr(
            "서울특별시", "없는구", "경인로", 334, None, "서울특별시 없는구 경인로 334"
        )
        assert addr_db.lookup(other) is None


def test_geocode_missing_db_raises_clear_error(tmp_path: pathlib.Path) -> None:
    with pytest.raises(FileNotFoundError, match="주소 DB"):
        AddrDb(tmp_path / "none.sqlite")


def test_geocode_db_is_opened_read_only(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "addr.sqlite"
    _make_db(db)
    with AddrDb(db) as addr_db, pytest.raises(sqlite3.OperationalError):
        addr_db._conn.execute("DELETE FROM road")


def _make_fallback_db(path: pathlib.Path) -> None:
    """시군구 이름이 옛 것이라 거름이 빗나가는 상황을 흉내 낸 임시 DB 를 만든다.

    경기도 부천시 원미구(4119210100) 아래 경인로 535 가 하나 있고, 같은 도로명 · 번호가
    수원시 팔달구(4111110100)에도 있다. 「부천시 소사구」는 읍면동 표에 없다.
    """
    x1, y1 = wgs84_to_utmk(126.78, 37.50)
    x2, y2 = wgs84_to_utmk(127.00, 37.27)
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE road (sido TEXT, road TEXT, bon INTEGER, bu INTEGER, bmn TEXT)")
    conn.execute("CREATE TABLE bld (bmn TEXT PRIMARY KEY, x REAL, y REAL)")
    conn.execute("CREATE TABLE emd (sido TEXT, sgg TEXT, emd TEXT, ri TEXT, code TEXT)")
    conn.execute("INSERT INTO emd VALUES ('경기도', '부천시 원미구', '중동', '', '4119210100')")
    conn.execute("INSERT INTO emd VALUES ('경기도', '수원시 팔달구', '인계동', '', '4111110100')")
    conn.execute("INSERT INTO road VALUES ('경기도', '경인로', 535, 0, '4119210100A')")
    conn.execute("INSERT INTO road VALUES ('경기도', '경인로', 535, 0, '4111110100A')")
    conn.execute("INSERT INTO bld VALUES ('4119210100A', ?, ?)", (x1, y1))
    conn.execute("INSERT INTO bld VALUES ('4111110100A', ?, ?)", (x2, y2))
    conn.commit()
    conn.close()


def _fallback_addr(sgg: str) -> RoadAddr:
    """경인로 535 주소를 주어진 시군구 이름으로 만든다."""
    return RoadAddr("경기도", sgg, "경인로", 535, None, f"경기도 {sgg} 경인로 535")


def test_geocode_fallback_unique_code_within_named_city(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "fb.sqlite"
    _make_fallback_db(db)
    with AddrDb(db) as addr_db:
        result = addr_db.lookup(_fallback_addr("부천시 소사구"))
    assert result is not None
    assert abs(result[0] - 37.50) < 1e-4


def test_geocode_fallback_without_city_name_and_two_codes_returns_none(
    tmp_path: pathlib.Path,
) -> None:
    db = tmp_path / "fb.sqlite"
    _make_fallback_db(db)
    with AddrDb(db) as addr_db:
        assert addr_db.lookup(_fallback_addr("소사구")) is None


def test_geocode_fallback_never_crosses_into_other_city(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "fb.sqlite"
    _make_fallback_db(db)
    with AddrDb(db) as addr_db:
        result = addr_db.lookup(_fallback_addr("수원시 소사구"))
    assert result is not None
    assert abs(result[0] - 37.27) < 1e-4


def test_geocode_known_sgg_missing_building_falls_back_within_city(
    tmp_path: pathlib.Path,
) -> None:
    """시군구 이름이 DB에 있어도 1차 조회가 실패하면 같은 시 안에서 대안 조회를 한다."""
    db = tmp_path / "fb2.sqlite"
    x, y = wgs84_to_utmk(126.78, 37.48)
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE road (sido TEXT, road TEXT, bon INTEGER, bu INTEGER, bmn TEXT)")
    conn.execute("CREATE TABLE bld (bmn TEXT PRIMARY KEY, x REAL, y REAL)")
    conn.execute("CREATE TABLE emd (sido TEXT, sgg TEXT, emd TEXT, ri TEXT, code TEXT)")
    conn.execute("INSERT INTO emd VALUES ('경기도', '부천시 원미구', '중동', '', '4119210100')")
    conn.execute("INSERT INTO road VALUES ('경기도', '석천로', 188, 0, '4119510100A')")
    conn.execute("INSERT INTO bld VALUES ('4119510100A', ?, ?)", (x, y))
    conn.commit()
    conn.close()
    addr = RoadAddr(
        "경기도", "부천시 원미구", "석천로", 188, None, "경기도 부천시 원미구 석천로 188"
    )
    with AddrDb(db) as addr_db:
        result = addr_db.lookup(addr)
    assert result is not None
    assert abs(result[0] - 37.48) < 1e-4


def test_geocode_fallback_city_prefix_accepts_unlisted_gu_code(tmp_path: pathlib.Path) -> None:
    """부천시 안의 옛 코드(41195, 읍면동 표에 구 이름 없음)도 같은 시(4119)로 본다."""
    db = tmp_path / "fb2.sqlite"
    x, y = wgs84_to_utmk(126.78, 37.48)
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE road (sido TEXT, road TEXT, bon INTEGER, bu INTEGER, bmn TEXT)")
    conn.execute("CREATE TABLE bld (bmn TEXT PRIMARY KEY, x REAL, y REAL)")
    conn.execute("CREATE TABLE emd (sido TEXT, sgg TEXT, emd TEXT, ri TEXT, code TEXT)")
    conn.execute("INSERT INTO emd VALUES ('경기도', '부천시 원미구', '중동', '', '4119210100')")
    conn.execute("INSERT INTO road VALUES ('경기도', '석천로', 188, 0, '4119510100A')")
    conn.execute("INSERT INTO bld VALUES ('4119510100A', ?, ?)", (x, y))
    conn.commit()
    conn.close()
    addr = RoadAddr(
        "경기도", "부천시 소사구", "석천로", 188, None, "경기도 부천시 소사구 석천로 188"
    )
    with AddrDb(db) as addr_db:
        result = addr_db.lookup(addr)
    assert result is not None
    assert abs(result[0] - 37.48) < 1e-4


def test_geocode_picks_building_nearest_to_median_point(tmp_path: pathlib.Path) -> None:
    """건물이 여럿이면 bmn 순서 첫 건물이 아니라 중앙값 점에 가장 가까운 건물을 쓴다."""
    db = tmp_path / "many.sqlite"
    pts = {"A1": (126.80, 37.40), "B1": (126.86, 37.50), "C1": (126.90, 37.60)}
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE road (sido TEXT, road TEXT, bon INTEGER, bu INTEGER, bmn TEXT)")
    conn.execute("CREATE TABLE bld (bmn TEXT PRIMARY KEY, x REAL, y REAL)")
    conn.execute("CREATE TABLE emd (sido TEXT, sgg TEXT, emd TEXT, ri TEXT, code TEXT)")
    conn.execute("INSERT INTO emd VALUES ('서울특별시', '구로구', '개봉동', '', '1153010200')")
    for bmn, (lng, lat) in pts.items():
        x, y = wgs84_to_utmk(lng, lat)
        conn.execute("INSERT INTO road VALUES ('서울특별시', '경인로', 334, 0, ?)", (bmn + "0",))
        conn.execute("INSERT INTO bld VALUES (?, ?, ?)", (bmn + "0", x, y))
    conn.commit()
    conn.close()
    # 코드 앞 5자리가 모두 같아야 하므로 bmn 을 1153010200 으로 시작하게 다시 쓴다
    conn = sqlite3.connect(db)
    conn.execute("UPDATE road SET bmn = '1153010200' || bmn")
    conn.execute("UPDATE bld SET bmn = '1153010200' || bmn")
    conn.commit()
    conn.close()
    with AddrDb(db) as addr_db:
        result = addr_db.lookup(_addr())
    assert result is not None
    assert abs(result[0] - 37.50) < 1e-4
    assert abs(result[1] - 126.86) < 1e-4


def _make_jibun_db(path: pathlib.Path) -> None:
    """지번 표(lot)와 읍면동 표를 가진 임시 DB 를 만든다.

    강남구 대치동 509 건물 하나, 여주시 능서면 명확리 123(산) 건물 하나.
    같은 이름 「중동」이 두 법정동 코드에 있고 건물은 한쪽에만 있게 한다.
    """
    x, y = wgs84_to_utmk(127.0565, 37.4995)
    ox, oy = wgs84_to_utmk(127.6, 37.3)
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE lot (code TEXT, san INTEGER, bon INTEGER, bu INTEGER, bmn TEXT)")
    conn.execute("CREATE TABLE bld (bmn TEXT PRIMARY KEY, x REAL, y REAL)")
    conn.execute("CREATE TABLE emd (sido TEXT, sgg TEXT, emd TEXT, ri TEXT, code TEXT)")
    conn.execute("INSERT INTO emd VALUES ('서울특별시', '강남구', '대치동', '', '1168010600')")
    conn.execute("INSERT INTO emd VALUES ('경기도', '여주시', '능서면', '명확리', '4167025033')")
    conn.execute("INSERT INTO emd VALUES ('경기도', '여주시', '능서면', '다른리', '4167025034')")
    conn.execute("INSERT INTO emd VALUES ('경기도', '수원시 팔달구', '중동', '', '4111110100')")
    conn.execute("INSERT INTO emd VALUES ('경기도', '수원시 팔달구', '중동', '', '4111110200')")
    conn.execute("INSERT INTO emd VALUES ('경기도', '화성시 만세구', '진안동', '', '4159025000')")
    conn.execute("INSERT INTO lot VALUES ('4159025000', 0, 508, 0, 'B508')")
    conn.execute("INSERT INTO bld VALUES ('B508', ?, ?)", (x, y))
    conn.execute("INSERT INTO lot VALUES ('1168010600', 0, 509, 0, 'B509')")
    conn.execute("INSERT INTO lot VALUES ('4167025033', 1, 123, 0, 'B123')")
    conn.execute("INSERT INTO lot VALUES ('4111110200', 0, 7, 0, 'B7')")
    conn.execute("INSERT INTO bld VALUES ('B509', ?, ?)", (x, y))
    conn.execute("INSERT INTO bld VALUES ('B123', ?, ?)", (ox, oy))
    conn.execute("INSERT INTO bld VALUES ('B7', ?, ?)", (ox, oy))
    conn.commit()
    conn.close()


def _jibun(
    sido: str = "서울특별시",
    sgg: str = "강남구",
    emd: str = "대치동",
    ri: str | None = None,
    san: bool = False,
    bon: int = 509,
    bu: int | None = None,
) -> JibunAddr:
    """테스트용 지번 주소를 만든다."""
    return JibunAddr(sido, sgg, emd, ri, san, bon, bu, "테스트 주소")


def test_geocode_jibun_lookup_returns_lat_lng(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "jb.sqlite"
    _make_jibun_db(db)
    with AddrDb(db) as addr_db:
        found = addr_db.lookup_jibun(_jibun())
    assert found is not None
    lat, lng = found
    assert abs(lat - 37.4995) < 1e-4 and abs(lng - 127.0565) < 1e-4


def test_geocode_jibun_missing_number_returns_none(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "jb.sqlite"
    _make_jibun_db(db)
    with AddrDb(db) as addr_db:
        assert addr_db.lookup_jibun(_jibun(bon=510)) is None
        assert addr_db.lookup_jibun(_jibun(bon=509, bu=1)) is None


def test_geocode_jibun_san_must_match(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "jb.sqlite"
    _make_jibun_db(db)
    with AddrDb(db) as addr_db:
        assert (
            addr_db.lookup_jibun(
                _jibun(sido="경기도", sgg="여주시", emd="능서면", ri="명확리", bon=123, san=False)
            )
            is None
        )
        found = addr_db.lookup_jibun(
            _jibun(sido="경기도", sgg="여주시", emd="능서면", ri="명확리", bon=123, san=True)
        )
    assert found is not None


def test_geocode_jibun_unknown_emd_or_sgg_returns_none(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "jb.sqlite"
    _make_jibun_db(db)
    with AddrDb(db) as addr_db:
        assert addr_db.lookup_jibun(_jibun(emd="없는동")) is None
        assert addr_db.lookup_jibun(_jibun(sgg="종로구")) is None


def test_geocode_jibun_ri_selects_only_that_ri(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "jb.sqlite"
    _make_jibun_db(db)
    with AddrDb(db) as addr_db:
        assert (
            addr_db.lookup_jibun(
                _jibun(sido="경기도", sgg="여주시", emd="능서면", ri="다른리", san=True, bon=123)
            )
            is None
        )


def test_geocode_jibun_ambiguous_codes_return_none(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "jb.sqlite"
    _make_jibun_db(db)
    # 「중동」의 두 번째 법정동 코드(…100)에도 7번지 건물을 넣어 모호하게 만든다
    conn = sqlite3.connect(db)
    conn.execute("INSERT INTO lot VALUES ('4111110100', 0, 7, 0, 'B7b')")
    conn.execute("INSERT INTO bld VALUES ('B7b', ?, ?)", (*wgs84_to_utmk(127.1, 37.3),))
    conn.commit()
    conn.close()
    with AddrDb(db) as addr_db:
        assert (
            addr_db.lookup_jibun(_jibun(sido="경기도", sgg="수원시 팔달구", emd="중동", bon=7))
            is None
        )


def test_geocode_jibun_city_only_sgg_finds_gu_code_in_same_city(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "jb.sqlite"
    _make_jibun_db(db)
    with AddrDb(db) as addr_db:
        # 「화성시 진안동」 → DB 의 「화성시 만세구」 안에서 찾는다
        found = addr_db.lookup_jibun(_jibun(sido="경기도", sgg="화성시", emd="진안동", bon=508))
        assert found is not None
        # 다른 시의 같은 동 이름으로는 찾지 않는다
        assert (
            addr_db.lookup_jibun(_jibun(sido="경기도", sgg="수원시", emd="진안동", bon=508)) is None
        )
