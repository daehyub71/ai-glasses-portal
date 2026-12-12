"""공공 주소 DB(읽기 전용)로 도로명 주소의 건물 좌표를 찾는다.

좌표는 이 모듈로만 붙인다(CLAUDE.md — 카카오 · 브이월드 결과 저장 금지).

규칙 요약:
    1. 시군구 이름이 DB(읍면동 표)에 있으면 그 시군구 안에서 찾는다.
    2. 못 찾으면 대안 조회: 같은 시도의 도로명 · 번호 건물 가운데, 「○○시 ○○구」면 그 시 안에서,
       찾은 건물의 법정동 코드 앞 5자리(시군구)가 한 가지뿐일 때만 쓴다. 둘 이상이면 None.
    3. 건물이 여럿이면 좌표 중앙값 점에 가장 가까운 건물을 쓴다(동률이면 bmn 작은 것).
       네이버 좌표는 고르는 데 쓰지 않는다.
"""

import pathlib
import sqlite3
import statistics
from typing import Final, Self

from pipeline.coords import utmk_to_wgs84
from pipeline.stores import JibunAddr, RoadAddr

# 시군구 이름 → 법정동 코드 앞 5자리(시군구 코드)
_SIGUNGU_SQL: Final = "SELECT DISTINCT substr(code, 1, 5) FROM emd WHERE sido=? AND sgg=?"
# 시(市) 이름 → 그 시에 속한 시군구 코드(「부천시」「부천시 원미구」 모두)
_CITY_CODES_SQL: Final = (
    "SELECT DISTINCT substr(code, 1, 5) FROM emd WHERE sido=? AND (sgg=? OR sgg LIKE ?)"
)
# 도로명 · 본번 · 부번이 맞는 건물 전부(좌표 있는 것만)
_BUILDINGS_SQL: Final = (
    "SELECT r.bmn, b.x, b.y FROM road r JOIN bld b ON b.bmn = r.bmn "
    "WHERE r.sido=? AND r.road=? AND r.bon=? AND r.bu=? ORDER BY r.bmn"
)

# 읍면동 이름 → 법정동 코드(리 없이 · 리 지정) — 지번 조회용
_EMD_CODES_SQL: Final = "SELECT DISTINCT code FROM emd WHERE sido=? AND sgg=? AND emd=?"
_EMD_RI_CODES_SQL: Final = "SELECT DISTINCT code FROM emd WHERE sido=? AND sgg=? AND emd=? AND ri=?"
# 시(市)만 적힌 지번 주소(「화성시 진안동」)는 구가 붙은 시군구(「화성시 동탄구」)에서 찾는다
_EMD_CITY_CODES_SQL: Final = "SELECT DISTINCT code FROM emd WHERE sido=? AND sgg LIKE ? AND emd=?"
_EMD_CITY_RI_CODES_SQL: Final = (
    "SELECT DISTINCT code FROM emd WHERE sido=? AND sgg LIKE ? AND emd=? AND ri=?"
)
# 법정동 코드 목록 안에서 산 여부 · 본번 · 부번이 맞는 건물(좌표 있는 것만). {codes} 자리에 ? 목록
_LOT_SQL_TEMPLATE: Final = (
    "SELECT l.code, b.bmn, b.x, b.y FROM lot l JOIN bld b ON b.bmn = l.bmn "
    "WHERE l.code IN ({codes}) AND l.san=? AND l.bon=? AND l.bu=? ORDER BY b.bmn"
)

Building = tuple[str, float, float]


def _pick_nearest_to_median(buildings: list[Building]) -> tuple[float, float] | None:
    """건물들의 x · y 중앙값 점에 가장 가까운 건물의 (x, y) 를 돌려준다.

    Args:
        buildings: (bmn, x, y) 목록. x · y 는 UTM-K 미터.

    Returns:
        (x, y) 또는 목록이 비었으면 None. 동률이면 bmn 이 작은 건물.
    """
    if not buildings:
        return None
    mid_x = statistics.median(b[1] for b in buildings)
    mid_y = statistics.median(b[2] for b in buildings)
    best = min(
        buildings,
        key=lambda b: ((b[1] - mid_x) ** 2 + (b[2] - mid_y) ** 2, b[0]),
    )
    return best[1], best[2]


def _to_lat_lng(xy: tuple[float, float]) -> tuple[float, float]:
    """UTM-K (x, y) 를 (lat, lng) 로 바꾼다."""
    lng, lat = utmk_to_wgs84(xy[0], xy[1])
    return lat, lng


class AddrDb:
    """주소 DB 를 읽기 전용으로 여는 조회기.

    Attributes:
        _conn: 읽기 전용 sqlite 연결.
    """

    def __init__(self, path: pathlib.Path) -> None:
        """DB 파일을 읽기 전용으로 연다.

        Args:
            path: addr_index.sqlite 경로.

        Raises:
            FileNotFoundError: DB 파일이 없을 때.
        """
        if not path.is_file():
            raise FileNotFoundError(f"주소 DB 가 없다: {path} (sudogwon-onbid 캐시를 먼저 만든다)")
        self._conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)

    def _buildings(self, road_addr: RoadAddr) -> list[Building]:
        """도로명 · 번호가 맞는 건물을 모두 돌려준다(같은 시도 안)."""
        rows = self._conn.execute(
            _BUILDINGS_SQL, (road_addr.sido, road_addr.road, road_addr.bon, road_addr.bu or 0)
        ).fetchall()
        return [(str(r[0]), float(r[1]), float(r[2])) for r in rows]

    def lookup(self, road_addr: RoadAddr) -> tuple[float, float] | None:
        """도로명 주소의 건물 좌표를 (위도, 경도)로 돌려준다.

        Args:
            road_addr: 시도 · 시군구 · 도로명 · 건물번호를 가진 주소.

        Returns:
            (lat, lng) 튜플. 찾지 못하면 None (추정하지 않는다).
        """
        codes = {
            code
            for (code,) in self._conn.execute(
                _SIGUNGU_SQL, (road_addr.sido, road_addr.sgg)
            ).fetchall()
        }
        if codes:
            inside = [b for b in self._buildings(road_addr) if b[0][:5] in codes]
            found = _pick_nearest_to_median(inside)
            if found is not None:
                return _to_lat_lng(found)
        # 1차 조회가 실패하면 대안 조회(같은 시도 · 시군구 하나로만 풀릴 때)
        return self._fallback(road_addr)

    def _fallback(self, road_addr: RoadAddr) -> tuple[float, float] | None:
        """시군구 이름이 DB에 없을 때의 대안 조회.

        「○○시」가 DB에 있으면 그 시의 코드 앞 4자리로 먼저 좁힌다(구 코드가 읍면동 표에 없어도
        같은 시다). 남은 건물의 시군구 코드가 하나뿐일 때만 좌표를 쓴다.

        Args:
            road_addr: 도로명 주소.

        Returns:
            (lat, lng) 또는 None.
        """
        buildings = self._buildings(road_addr)
        city = road_addr.sgg.split(" ")[0]
        if city.endswith("시"):
            city_codes = {
                code
                for (code,) in self._conn.execute(
                    _CITY_CODES_SQL, (road_addr.sido, city, city + " %")
                ).fetchall()
            }
            prefixes = {code[:4] for code in city_codes}
            if prefixes:
                buildings = [b for b in buildings if b[0][:4] in prefixes]
        if len({b[0][:5] for b in buildings}) != 1:
            return None
        found = _pick_nearest_to_median(buildings)
        return None if found is None else _to_lat_lng(found)

    def lookup_jibun(self, addr: JibunAddr) -> tuple[float, float] | None:
        """지번 주소의 건물 좌표를 (위도, 경도)로 돌려준다.

        시도 · 시군구 · 읍면동(리) 이름으로 법정동 코드를 찾고, 그 코드 안에서 산 여부 · 본번 ·
        부번이 맞는 건물을 본다. 건물이 법정동 코드 둘 이상에 걸치면 어디인지 모르므로 None.

        Args:
            addr: 시도 · 시군구 · 읍면동 · 리 · 산 · 본번 · 부번을 가진 지번 주소.

        Returns:
            (lat, lng) 튜플. 찾지 못하거나 모호하면 None.
        """
        codes = self._emd_codes(addr)
        if not codes:
            return None
        placeholders = ",".join("?" for _ in codes)
        lot_rows = self._conn.execute(
            _LOT_SQL_TEMPLATE.format(codes=placeholders),
            (*codes, int(addr.san), addr.bon, addr.bu or 0),
        ).fetchall()
        if len({str(row[0]) for row in lot_rows}) != 1:
            return None
        buildings = [(str(row[1]), float(row[2]), float(row[3])) for row in lot_rows]
        found = _pick_nearest_to_median(buildings)
        return None if found is None else _to_lat_lng(found)

    def _emd_codes(self, addr: JibunAddr) -> list[str]:
        """지번 주소의 읍면동(리)이 속한 법정동 코드 목록(정렬).

        시군구 이름이 그대로 맞지 않고 시(市)만 적힌 주소이면, 그 시 안의 구 가운데서 찾는다.
        다른 시는 보지 않는다.

        Args:
            addr: 지번 주소.

        Returns:
            법정동 코드 목록. 없으면 빈 목록.
        """
        if addr.ri is None:
            exact: tuple[str, tuple[object, ...]] = (
                _EMD_CODES_SQL,
                (addr.sido, addr.sgg, addr.emd),
            )
            city: tuple[str, tuple[object, ...]] = (
                _EMD_CITY_CODES_SQL,
                (addr.sido, f"{addr.sgg} %", addr.emd),
            )
        else:
            exact = (_EMD_RI_CODES_SQL, (addr.sido, addr.sgg, addr.emd, addr.ri))
            city = (
                _EMD_CITY_RI_CODES_SQL,
                (addr.sido, f"{addr.sgg} %", addr.emd, addr.ri),
            )
        rows = self._conn.execute(*exact).fetchall()
        if not rows and addr.sgg.endswith("시") and " " not in addr.sgg:
            rows = self._conn.execute(*city).fetchall()
        return sorted({str(row[0]) for row in rows})

    def close(self) -> None:
        """DB 연결을 닫는다."""
        self._conn.close()

    def __enter__(self) -> Self:
        """with 블록에 들어갈 때 자기 자신을 돌려준다."""
        return self

    def __exit__(self, *exc_info: object) -> None:
        """with 블록을 나갈 때 연결을 닫는다."""
        self.close()
