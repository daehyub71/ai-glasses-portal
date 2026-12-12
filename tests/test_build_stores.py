"""pipeline.build_stores (원본 → 매장 → 좌표 → 공식 목록 → 표식) 단위 테스트.

임시 원본 디렉토리와 가짜 좌표 조회를 쓴다.
"""

import datetime
import json
import pathlib

from pipeline.build_stores import build_stores, latest_raw_file
from pipeline.registry import Source
from pipeline.stores import Geo, JibunAddr, store_id

KR = frozenset({"ray-ban-meta"})
LOCATOR = "https://example.com/stores"
BASIS = "https://www.meta.com/kr/ai-glasses/"


def _source(raw_file: str = "fake-mart_stores") -> Source:
    """테스트용 체인 정의(official_chain)."""
    return Source(
        id="fake-mart",
        name="가짜마트",
        kind="official_chain",
        products=("ray-ban-meta",),
        basis_url=BASIS,
        basis_note="테스트",
        raw_file=raw_file,
        locator_url=LOCATOR,
    )


def _write_raw(raw: pathlib.Path, name: str, rows: list[dict[str, object]]) -> None:
    """원본 파일 하나를 쓴다."""
    raw.mkdir(parents=True, exist_ok=True)
    (raw / name).write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")


def _road_row(
    name: str = "가짜마트 테스트점", address: str = "서울특별시 테스트구 가짜로 1"
) -> dict[str, object]:
    return {
        "name": name,
        "address": address,
        "region": "서울특별시",
        "address_kind": "road",
        "source_url": LOCATOR,
    }


def _jibun_row(
    name: str = "지번점", address: str = "서울 강남구 대치동 509 가짜빌딩"
) -> dict[str, object]:
    return {
        "name": name,
        "address": address,
        "region": "서울특별시",
        "address_kind": "jibun",
        "source_url": LOCATOR,
    }


def _no_road(_address: str) -> tuple[float, float] | None:
    return None


def _no_jibun(_addr: JibunAddr) -> tuple[float, float] | None:
    return None


def _road_at(_address: str) -> tuple[float, float] | None:
    return (37.5, 127.0)


def _jibun_at(_addr: JibunAddr) -> tuple[float, float] | None:
    return (37.49, 127.05)


def test_build_latest_raw_file_picks_newest_date(tmp_path: pathlib.Path) -> None:
    _write_raw(tmp_path, "fake-mart_stores_2026-12-01.json", [])
    _write_raw(tmp_path, "fake-mart_stores_2026-12-11.json", [])
    _write_raw(tmp_path, "fake-mart_stores_2026-11-30.json", [])
    _write_raw(tmp_path, "other_stores_2026-12-20.json", [])
    found = latest_raw_file(tmp_path, "fake-mart_stores")
    assert found is not None
    assert found[0].name == "fake-mart_stores_2026-12-11.json"
    assert found[1] == datetime.date(2026, 12, 11)


def test_build_latest_raw_file_missing_returns_none(tmp_path: pathlib.Path) -> None:
    assert latest_raw_file(tmp_path, "fake-mart_stores") is None
    assert latest_raw_file(tmp_path / "없는디렉토리", "fake-mart_stores") is None


def test_build_chain_store_fields_and_checking_status(tmp_path: pathlib.Path) -> None:
    _write_raw(tmp_path, "fake-mart_stores_2026-12-11.json", [_road_row()])
    stores, errors, report = build_stores([_source()], tmp_path, KR, _road_at, _no_jibun, [])
    assert errors == []
    assert report == {"fake-mart": (1, 1)}
    (store,) = stores
    assert store.name == "가짜마트 테스트점"
    assert store.chain == "fake-mart"
    assert store.address_road == "서울특별시 테스트구 가짜로 1"
    assert store.sido == "서울특별시" and store.sgg == "테스트구"
    assert store.origin == "chain_list"
    assert store.source_url == LOCATOR
    assert store.checked_at == "2026-12-11"
    (cell,) = store.products
    assert (cell.product_id, cell.status, cell.evidence_url, cell.checked_at) == (
        "ray-ban-meta",
        "checking",
        BASIS,
        "2026-12-11",
    )
    assert store.geo == Geo(lat=37.5, lng=127.0, level="building")


def test_build_chain_status_from_source_overrides_checking(tmp_path: pathlib.Path) -> None:
    confirmed = Source(
        id="fake-mart",
        name="가짜마트",
        kind="official_chain",
        products=("ray-ban-meta",),
        basis_url=BASIS,
        basis_note="테스트",
        raw_file="fake-mart_stores",
        locator_url=LOCATOR,
        status="trial_confirmed",
    )
    _write_raw(tmp_path, "fake-mart_stores_2026-12-11.json", [_road_row()])
    stores, errors, _report = build_stores([confirmed], tmp_path, KR, _road_at, _no_jibun, [])
    assert errors == []
    (cell,) = stores[0].products
    assert (cell.status, cell.evidence_url) == ("trial_confirmed", BASIS)


def test_build_uses_only_newest_raw_file(tmp_path: pathlib.Path) -> None:
    _write_raw(
        tmp_path,
        "fake-mart_stores_2026-12-01.json",
        [_road_row(name="옛 매장", address="서울특별시 테스트구 옛로 1")],
    )
    _write_raw(tmp_path, "fake-mart_stores_2026-12-11.json", [_road_row()])
    stores, _errors, _report = build_stores([_source()], tmp_path, KR, _no_road, _no_jibun, [])
    assert [s.name for s in stores] == ["가짜마트 테스트점"]


def test_build_jibun_row_uses_jibun_lookup_and_address(tmp_path: pathlib.Path) -> None:
    _write_raw(tmp_path, "fake-mart_stores_2026-12-11.json", [_jibun_row()])
    stores, errors, _ = build_stores([_source()], tmp_path, KR, _no_road, _jibun_at, [])
    assert errors == []
    (store,) = stores
    assert store.address_road == "서울특별시 강남구 대치동 509"
    assert store.id == store_id("fake-mart", "서울특별시 강남구 대치동 509")
    assert store.geo == Geo(lat=37.49, lng=127.05, level="building")


def test_build_row_without_coordinate_keeps_null_geo(tmp_path: pathlib.Path) -> None:
    _write_raw(tmp_path, "fake-mart_stores_2026-12-11.json", [_road_row(), _jibun_row()])
    stores, _errors, _ = build_stores([_source()], tmp_path, KR, _no_road, _no_jibun, [])
    assert [s.geo for s in stores] == [None, None]


def test_build_merges_same_address_rows(tmp_path: pathlib.Path) -> None:
    _write_raw(
        tmp_path,
        "fake-mart_stores_2026-12-11.json",
        [_road_row(name="가짜마트 A"), _road_row(name="가짜마트 테스트점")],
    )
    stores, _errors, report = build_stores([_source()], tmp_path, KR, _road_at, _no_jibun, [])
    assert report["fake-mart"] == (2, 2)
    assert len(stores) == 1


def test_build_unparsable_address_is_reported(tmp_path: pathlib.Path) -> None:
    bad = _road_row(name="주소없음", address="어딘가 이상한 곳")
    _write_raw(tmp_path, "fake-mart_stores_2026-12-11.json", [bad, _road_row()])
    stores, errors, _ = build_stores([_source()], tmp_path, KR, _road_at, _no_jibun, [])
    assert len(stores) == 1
    assert len(errors) == 1 and "주소를 나누지 못했다" in errors[0]


def test_build_missing_raw_file_is_error(tmp_path: pathlib.Path) -> None:
    stores, errors, report = build_stores([_source()], tmp_path, KR, _road_at, _no_jibun, [])
    assert stores == [] and report == {}
    assert len(errors) == 1 and "원본 파일이 없다" in errors[0]


def test_build_is_deterministic(tmp_path: pathlib.Path) -> None:
    rows = [
        _road_row(name="나 점", address="서울특별시 테스트구 나로 2"),
        _road_row(name="가 점", address="서울특별시 테스트구 가로 1"),
    ]
    _write_raw(tmp_path, "fake-mart_stores_2026-12-11.json", rows)
    first, _, _ = build_stores([_source()], tmp_path, KR, _road_at, _no_jibun, [])
    second, _, _ = build_stores([_source()], tmp_path, KR, _road_at, _no_jibun, [])
    assert [s.to_dict() for s in first] == [s.to_dict() for s in second]
    assert [s.address_road for s in first] == sorted(s.address_road for s in first)


def test_build_official_list_sources_are_not_read(tmp_path: pathlib.Path) -> None:
    listed = Source(
        id="kyobo",
        name="교보문고",
        kind="official_list",
        products=("ray-ban-meta",),
        basis_url=BASIS,
        basis_note="테스트",
    )
    stores, errors, report = build_stores([listed], tmp_path, KR, _no_road, _no_jibun, [])
    assert stores == [] and errors == [] and report == {}


def test_build_marks_unknown_store_is_error(tmp_path: pathlib.Path) -> None:
    _write_raw(tmp_path, "fake-mart_stores_2026-12-11.json", [_road_row()])
    marks = [
        {
            "store_id": "fake-mart-00000000",
            "product_id": "ray-ban-meta",
            "status": "trial_confirmed",
            "evidence_url": "https://example.com/t",
            "checked_at": "2026-12-11",
        }
    ]
    _stores, errors, _ = build_stores([_source()], tmp_path, KR, _road_at, _no_jibun, marks)
    assert any("store_id 가 매장 목록에 없다" in e for e in errors)


def test_build_marks_apply_to_matching_store(tmp_path: pathlib.Path) -> None:
    _write_raw(tmp_path, "fake-mart_stores_2026-12-11.json", [_road_row()])
    sid = store_id("fake-mart", "서울특별시 테스트구 가짜로 1")
    marks = [
        {
            "store_id": sid,
            "product_id": "ray-ban-meta",
            "status": "trial_confirmed",
            "evidence_url": "https://example.com/t",
            "checked_at": "2026-12-11",
        }
    ]
    stores, errors, _ = build_stores([_source()], tmp_path, KR, _road_at, _no_jibun, marks)
    assert errors == []
    assert stores[0].products[0].status == "trial_confirmed"
    assert stores[0].products[0].evidence_url == "https://example.com/t"
