"""data/stores.json 좌표를 결정적 규칙으로 검사한다 (네이버 대조 없음).

실행: `venv/bin/python scripts/check_store_geo.py [--max-missing N]`

검사 (하나라도 어기면 FAIL, 종료 코드 1):
    1. 좌표가 수도권 범위 안(SCHEMA 의 위도 · 경도 범위).
    2. 같은 주소 매장끼리 좌표가 같다(주소 DB 한 건물에서 나온 값이므로).
    3. 좌표 없는 매장이 --max-missing 을 넘지 않는다(기본은 제한 없음).

결과는 출력만 하고 파일로 저장하지 않는다.
"""

import argparse
import json
import pathlib
import sys
from collections import defaultdict
from typing import Final

ROOT: Final[pathlib.Path] = pathlib.Path(__file__).resolve().parents[1]


def main() -> int:
    """매장 좌표를 검사해 요약을 출력한다.

    Returns:
        모두 통과하면 0, 하나라도 어기면 1.
    """
    sys.path.insert(0, str(ROOT))
    from pipeline.schema import LAT_RANGE, LNG_RANGE

    parser = argparse.ArgumentParser(description="매장 좌표 기계 검사")
    parser.add_argument(
        "--max-missing", type=int, default=None, help="좌표 없는 매장이 이 수를 넘으면 실패"
    )
    args = parser.parse_args()

    stores = json.loads((ROOT / "data" / "stores.json").read_text(encoding="utf-8"))
    out_of_range: list[str] = []
    by_address: dict[str, set[tuple[float, float]]] = defaultdict(set)
    missing: list[str] = []
    for store in stores:
        label = f"{store['chain']} · {store['name']} · {store['address_road']}"
        geo = store.get("geo")
        if not isinstance(geo, dict):
            missing.append(label)
            continue
        lat, lng = float(geo["lat"]), float(geo["lng"])
        if not (LAT_RANGE[0] <= lat <= LAT_RANGE[1] and LNG_RANGE[0] <= lng <= LNG_RANGE[1]):
            out_of_range.append(label)
        by_address[str(store["address_road"])].add((lat, lng))
    conflicts = sorted(addr for addr, points in by_address.items() if len(points) > 1)

    print(
        f"매장 {len(stores)} · 좌표 있음 {len(stores) - len(missing)} · 좌표 없음 {len(missing)} · "
        f"범위 밖 {len(out_of_range)} · 같은 주소 좌표 다름 {len(conflicts)}"
    )
    for label in out_of_range:
        print(f"  범위 밖: {label}")
    for addr in conflicts:
        print(f"  같은 주소 좌표 다름: {addr}")
    for label in missing:
        print(f"  좌표 없음: {label}")

    failed = bool(out_of_range or conflicts)
    if out_of_range or conflicts:
        print("FAIL 좌표 규칙 위반")
    if args.max_missing is not None and len(missing) > args.max_missing:
        print(f"FAIL 좌표 없음 {len(missing)} > 기준 {args.max_missing}")
        failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
