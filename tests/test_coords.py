"""pipeline.coords (UTM-K ↔ WGS84) 단위 테스트."""

import math

from pipeline.coords import distance_m, utmk_to_wgs84, wgs84_to_utmk


def test_coords_round_trip_within_one_millimeter() -> None:
    lng, lat = 126.9784, 37.5665
    x, y = wgs84_to_utmk(lng, lat)
    back_lng, back_lat = utmk_to_wgs84(x, y)
    assert math.isclose(back_lng, lng, abs_tol=1e-8)
    assert math.isclose(back_lat, lat, abs_tol=1e-8)


def test_coords_utmk_origin_is_center_meridian_and_base_latitude() -> None:
    lng, lat = utmk_to_wgs84(1000000.0, 2000000.0)
    assert math.isclose(lng, 127.5, abs_tol=1e-6)
    assert math.isclose(lat, 38.0, abs_tol=1e-6)


def test_coords_returns_lng_then_lat_for_seoul() -> None:
    # 서울 시청 부근 UTM-K 값(대략): 동쪽 약 953,000 m, 북쪽 약 1,952,000 m
    lng, lat = utmk_to_wgs84(953000.0, 1952000.0)
    assert 126.8 < lng < 127.1
    assert 37.3 < lat < 37.7


def test_coords_distance_m_zero_for_same_point() -> None:
    assert distance_m(37.5, 127.0, 37.5, 127.0) == 0.0


def test_coords_distance_m_about_one_km_per_hundredth_degree_lat() -> None:
    # 위도 0.01 도 ≈ 1,112 m
    assert abs(distance_m(37.50, 127.0, 37.51, 127.0) - 1112.0) < 5.0
