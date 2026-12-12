"""매장 목록(data/stores.json)을 만든다: 체인 공식 매장 원본 → 매장 → 좌표 → 공식 목록 → 표식.

실행: `venv/bin/python -m pipeline.build_stores [--raw-dir DIR] [--addr-db PATH] [--out PATH]`

API 를 새로 부르지 않는다. 원본(저장소 밖, ego lite 로 모은 체인 매장 목록)과 주소 DB 만 읽는다.
원본 파일은 `<raw_file>_<날짜>.json` 가운데 날짜가 가장 최근인 것을 쓴다.
같은 입력이면 결과 파일이 바이트 같다.
"""

import argparse
import datetime
import json
import pathlib
import re
from collections import Counter
from collections.abc import Callable
from typing import Final

from pipeline.geocode import AddrDb
from pipeline.registry import Source, load_sources
from pipeline.schema import LAT_RANGE, LNG_RANGE
from pipeline.stores import (
    Geo,
    JibunAddr,
    Store,
    apply_lists,
    apply_marks,
    make_chain_store,
    merge_stores,
    split_chain_address,
    split_road_address,
)

ROOT: Final[pathlib.Path] = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_RAW_DIR: Final[pathlib.Path] = (
    pathlib.Path.home() / ".cache/ai-glasses-portal/raw/official_stores"
)
DEFAULT_ADDR_DB: Final[pathlib.Path] = (
    pathlib.Path.home() / ".cache/sudogwon-onbid/addr_index.sqlite"
)

Lookup = Callable[[str], tuple[float, float] | None]
JibunLookup = Callable[[JibunAddr], tuple[float, float] | None]


def latest_raw_file(
    raw_dir: pathlib.Path, prefix: str
) -> tuple[pathlib.Path, datetime.date] | None:
    """`<prefix>_<날짜>.json` 가운데 날짜가 가장 최근인 파일과 그 날짜를 돌려준다.

    Args:
        raw_dir: 원본 디렉토리.
        prefix: 파일 이름 접두어(예: lotte-himart_stores).

    Returns:
        (경로, 날짜) 또는 파일이 없으면 None.
    """
    pattern = re.compile(rf"^{re.escape(prefix)}_(\d{{4}}-\d{{2}}-\d{{2}})\.json$")
    if not raw_dir.is_dir():
        return None
    best: tuple[str, pathlib.Path] | None = None
    for path in sorted(raw_dir.iterdir()):
        match = pattern.match(path.name)
        if match is not None and (best is None or match.group(1) > best[0]):
            best = (match.group(1), path)
    if best is None:
        return None
    return best[1], datetime.date.fromisoformat(best[0])


def _locate_road(address_road: str, lookup: Lookup) -> Geo | None:
    """도로명 주소 문자열로 건물 좌표를 찾는다. 범위를 벗어나거나 못 찾으면 None.

    Args:
        address_road: 도로명 주소(건물번호까지).
        lookup: 도로명 주소 문자열 → (lat, lng) 조회 함수.

    Returns:
        건물 좌표(level building), 또는 None.
    """
    return _in_range(lookup(address_road))


def _locate_jibun(addr: JibunAddr, lookup: JibunLookup) -> Geo | None:
    """지번 주소로 건물 좌표를 찾는다. 범위를 벗어나거나 못 찾으면 None.

    Args:
        addr: 지번 주소.
        lookup: 지번 주소 → (lat, lng) 조회 함수.

    Returns:
        건물 좌표(level building), 또는 None.
    """
    return _in_range(lookup(addr))


def _in_range(found: tuple[float, float] | None) -> Geo | None:
    """(lat, lng) 를 수도권 범위 검사 뒤 Geo 로 바꾼다."""
    if found is None:
        return None
    lat, lng = found
    if not (LAT_RANGE[0] <= lat <= LAT_RANGE[1] and LNG_RANGE[0] <= lng <= LNG_RANGE[1]):
        return None
    return Geo(lat=lat, lng=lng, level="building")


def locate(address_road: str, lookup: Lookup) -> Geo | None:
    """도로명 주소로 공공 주소 DB 좌표를 찾는다. 공식 목록 줄의 좌표에 쓴다.

    Args:
        address_road: 도로명 주소(건물번호까지).
        lookup: 도로명 주소 문자열 → (lat, lng) 조회 함수.

    Returns:
        건물 좌표, 또는 None.
    """
    return _locate_road(address_road, lookup)


def make_lookup(addr_db: AddrDb) -> Lookup:
    """AddrDb 를 도로명 주소 문자열 조회 함수로 감싼다."""

    def lookup(address_road: str) -> tuple[float, float] | None:
        addr = split_road_address(address_road)
        if addr is None:
            return None
        return addr_db.lookup(addr)

    return lookup


def make_jibun_lookup(addr_db: AddrDb) -> JibunLookup:
    """AddrDb 를 지번 주소 조회 함수로 감싼다."""
    return addr_db.lookup_jibun


def load_chain_entries(path: pathlib.Path) -> list[dict[str, object]]:
    """원본 JSON 배열(체인 매장 목록)을 읽는다. 객체가 아닌 항목은 버린다.

    Args:
        path: 원본 파일 경로.

    Returns:
        매장 줄 객체 목록(파일 순서 그대로).

    Raises:
        ValueError: 최상위가 배열이 아닐 때.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{path.name}: 최상위가 배열이 아니다")
    return [d for d in data if isinstance(d, dict)]


def build_chain_stores(
    source: Source,
    entries: list[dict[str, object]],
    checked_at: datetime.date,
    kr_product_ids: frozenset[str],
    lookup_road: Lookup,
    lookup_jibun: JibunLookup,
) -> tuple[list[Store], list[str]]:
    """체인 한 곳의 원본 줄을 매장으로 바꾼다. 주소를 못 나누면 오류로 남긴다.

    주소 종류(address_kind)가 jibun 이면 지번을 먼저 나누고 좌표도 지번으로 찾는다.
    그 밖이면 도로명을 먼저 본다.

    Args:
        source: 체인 정의(official_chain).
        entries: 원본 줄 목록(name · address · address_kind).
        checked_at: 원본 날짜(확인 날짜).
        kr_product_ids: 국내 출시 제품 id 집합.
        lookup_road: 도로명 좌표 조회.
        lookup_jibun: 지번 좌표 조회.

    Returns:
        (매장 목록, 오류 목록).
    """
    stores: list[Store] = []
    errors: list[str] = []
    for entry in entries:
        name = str(entry.get("name", "")).strip()
        address = str(entry.get("address", "")).strip()
        kind = str(entry.get("address_kind", ""))
        addr = split_chain_address(address, kind)
        if addr is None:
            errors.append(f"{source.id} · {name}: 주소를 나누지 못했다 ({address})")
            continue
        if isinstance(addr, JibunAddr):
            geo = _locate_jibun(addr, lookup_jibun)
        else:
            geo = _locate_road(addr.address_road, lookup_road)
        store = make_chain_store(name, addr, source, checked_at, kr_product_ids, geo)
        if store is None:
            errors.append(f"{source.id} · {name}: 판매 제품 칸이 없다")
            continue
        stores.append(store)
    return stores, errors


def build_stores(
    sources: list[Source],
    raw_dir: pathlib.Path,
    kr_product_ids: frozenset[str],
    lookup_road: Lookup,
    lookup_jibun: JibunLookup,
    marks: list[dict[str, object]],
    lists: list[dict[str, object]] | None = None,
) -> tuple[list[Store], list[str], dict[str, tuple[int, int]]]:
    """체인별 원본을 읽어 매장 목록을 만든다. 공식 목록을 합친 뒤 표식을 적용한다.

    official_chain 체인만 원본을 읽는다. 원본 파일이 없으면 오류다.

    Args:
        sources: 체인 정의 목록.
        raw_dir: 원본 디렉토리(저장소 밖).
        kr_product_ids: 국내 출시 제품 id 집합.
        lookup_road: 도로명 좌표 조회.
        lookup_jibun: 지번 좌표 조회.
        marks: 확인 표식 목록.
        lists: 공식 매장 목록 줄(store_lists.json). None 이면 합치지 않는다.

    Returns:
        (정렬된 매장 목록, 오류 목록, 체인별 (원본 줄 수, 매장 수) 사전).
    """
    chain_sources = [s for s in sources if s.kind == "official_chain"]
    all_stores: list[Store] = []
    errors: list[str] = []
    report: dict[str, tuple[int, int]] = {}
    for source in chain_sources:
        found = latest_raw_file(raw_dir, source.raw_file)
        if found is None:
            errors.append(
                f"{source.id}: 원본 파일이 없다 ({raw_dir}/{source.raw_file}_<날짜>.json)"
            )
            continue
        path, checked_at = found
        entries = load_chain_entries(path)
        stores, chain_errors = build_chain_stores(
            source, entries, checked_at, kr_product_ids, lookup_road, lookup_jibun
        )
        errors.extend(chain_errors)
        report[source.id] = (len(entries), len(stores))
        all_stores.extend(stores)
    merged = merge_stores(all_stores, {s.id: s.name for s in chain_sources})
    list_errors: list[str] = []
    if lists:
        merged, list_errors = apply_lists(
            merged, lists, lambda addr: _locate_road(addr, lookup_road)
        )
    final, mark_errors = apply_marks(merged, marks)
    return final, errors + list_errors + mark_errors, report


def _load_json_array(path: pathlib.Path) -> list[dict[str, object]]:
    """JSON 배열 파일을 읽는다. 없으면 빈 목록."""
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{path.name}: 최상위가 배열이 아니다")
    return [d for d in data if isinstance(d, dict)]


def main(argv: list[str] | None = None) -> int:
    """명령줄에서 data/stores.json 을 만든다.

    Args:
        argv: 인자 목록. None 이면 sys.argv[1:].

    Returns:
        성공 0, 오류 1.
    """
    parser = argparse.ArgumentParser(description="매장 목록 만들기 (원본 → 좌표 → 표식)")
    parser.add_argument("--raw-dir", type=pathlib.Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--addr-db", type=pathlib.Path, default=DEFAULT_ADDR_DB)
    parser.add_argument("--out", type=pathlib.Path, default=ROOT / "data" / "stores.json")
    args = parser.parse_args(argv)

    products = _load_json_array(ROOT / "data" / "products.json")
    kr_ids = frozenset(
        str(p["id"]) for p in products if p.get("status") == "kr_released" and "id" in p
    )
    marks = _load_json_array(ROOT / "data" / "store_marks.json")
    lists = _load_json_array(ROOT / "data" / "store_lists.json")
    sources = load_sources(ROOT)

    with AddrDb(args.addr_db) as addr_db:
        stores, errors, report = build_stores(
            sources,
            args.raw_dir,
            kr_ids,
            make_lookup(addr_db),
            make_jibun_lookup(addr_db),
            marks,
            lists,
        )
    if errors:
        for line in errors:
            print(line)
        return 1

    args.out.parent.mkdir(parents=True, exist_ok=True)
    payload = [s.to_dict() for s in stores]
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    per_chain = Counter(s.chain for s in stores)
    located_count = sum(1 for s in stores if s.geo is not None)
    parts = [f"{sid} {raw}→{per_chain.get(sid, 0)}" for sid, (raw, _kept) in sorted(report.items())]
    new_from_lists = sum(1 for s in stores if s.origin == "official_list")
    print(
        f"OK stores {len(stores)} · {' · '.join(parts)} · geo {located_count}/{len(stores)}"
        f" · lists +새 매장 {new_from_lists} · 표식 {len(marks)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
