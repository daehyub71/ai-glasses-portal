"""매장 레코드 만들기 · 주소 나누기 · 병합 · 확인 표식 합치기 (docs/SCHEMA.md 의 stores 절).

모든 함수는 순수 함수다. 네이버 응답의 mapx · mapy 는 여기서 다루지 않는다(좌표는 geocode 로만).
"""

import datetime
import hashlib
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from typing import Final

from pipeline.registry import Source

METRO_SIDOS: Final[frozenset[str]] = frozenset({"서울특별시", "경기도", "인천광역시"})

# 주소 맨 앞 시도 낱말 → 정식 이름(공식 매장 찾기 페이지의 줄임 표기 · 오타 포함)
SIDO_ALIASES: Final[Mapping[str, str]] = {
    "서울": "서울특별시",
    "서울시": "서울특별시",
    "서울시특별시": "서울특별시",
    "서울특별시": "서울특별시",
    "경기": "경기도",
    "경기도": "경기도",
    "인천": "인천광역시",
    "인천시": "인천광역시",
    "인천광역시": "인천광역시",
}

# 도로명 주소: 시도 · 시군구 · (읍면동) · 도로명(번길 포함) · 본번[-부번]. 뒤는 쉼표 또는 공백
_ROAD_PATTERN: Final = re.compile(
    r"^(?P<sido>서울특별시|경기도|인천광역시)\s+"
    r"(?P<sgg>\S+시\s+\S+구|\S+구|\S+시|\S+군)\s+"
    r"(?:(?P<eup>\S+[읍면동])\s+)?"
    r"(?P<road>\S+?(?:로|길)(?:\s?\d+(?:번)?길)?)\s*"
    r"(?P<bon>\d+)(?:-(?P<bu>\d+))?(?=[\s,]|$)"
)
# 지번 주소의 읍면동 · 리 · 본번[-부번]
_EMD_PATTERN: Final = re.compile(r"^\S+[동읍면가]$")
_RI_PATTERN: Final = re.compile(r"^\S+리$")
_JIBUN_NUMBER_PATTERN: Final = re.compile(r"^(\d+)(?:-(\d+))?(?:번지)?$")


def normalize_sido(text: str) -> str:
    """주소 맨 앞 시도 낱말을 정식 이름으로 바꾼다. 모르는 낱말이면 그대로 둔다.

    Args:
        text: 주소 문자열.

    Returns:
        앞뒤 공백을 뗀 문자열. 시도 낱말만 정식 이름으로 바뀐다.
    """
    stripped = text.strip()
    head, sep, rest = stripped.partition(" ")
    if head in SIDO_ALIASES:
        return f"{SIDO_ALIASES[head]}{sep}{rest}"
    return stripped


@dataclass(frozen=True)
class RoadAddr:
    """도로명 주소를 나눈 결과.

    Attributes:
        sido: 시도 이름(수도권 3개 중 하나).
        sgg: 시군구 이름. 구가 있으면 「수원시 영통구」처럼 함께.
        road: 도로명(번길 포함).
        bon: 건물 본번.
        bu: 건물 부번. 없으면 None.
        address_road: 시도부터 건물번호까지 이어 붙인 문자열.
    """

    sido: str
    sgg: str
    road: str
    bon: int
    bu: int | None
    address_road: str


@dataclass(frozen=True)
class Geo:
    """건물 좌표.

    Attributes:
        lat: 위도.
        lng: 경도.
        level: 좌표 정밀도. 지금은 building.
    """

    lat: float
    lng: float
    level: str


@dataclass(frozen=True)
class ProductStatus:
    """매장의 제품 한 칸(판매 확인 상태).

    Attributes:
        product_id: products.json 의 제품 id.
        status: checking · purchase_confirmed · trial_confirmed 중 하나.
        evidence_url: 확인 근거 주소. checking 이면 None 이다.
        checked_at: 확인 날짜(YYYY-MM-DD).
    """

    product_id: str
    status: str
    evidence_url: str | None
    checked_at: str


@dataclass(frozen=True)
class Store:
    """매장 한 곳. stores.json 한 항목과 같은 칸을 가진다.

    Attributes:
        id: 「<chain>-<주소 sha1 앞 8자>」.
        name: 매장 이름(태그 뗀 것).
        chain: 체인 id.
        address_road: 도로명 주소(건물번호까지).
        sido: 시도 이름.
        sgg: 시군구 이름.
        geo: 좌표. 아직 못 붙였으면 None.
        products: 제품 칸 목록.
        hours: 영업 시간. 출처에 없으면 None.
        origin: chain_list 또는 report_confirmed.
        source_url: 체인이 판매처라는 근거 주소.
        checked_at: 확인 날짜(YYYY-MM-DD).
    """

    id: str
    name: str
    chain: str
    address_road: str
    sido: str
    sgg: str
    geo: Geo | None
    products: tuple[ProductStatus, ...]
    hours: str | None
    origin: str
    source_url: str
    checked_at: str

    def to_dict(self) -> dict[str, object]:
        """stores.json 한 항목의 딕셔너리로 바꾼다.

        Returns:
            칸 이름 순서가 SCHEMA.md 와 같은 딕셔너리.
        """
        geo = (
            None
            if self.geo is None
            else {
                "lat": self.geo.lat,
                "lng": self.geo.lng,
                "level": self.geo.level,
            }
        )
        products = [
            {
                "product_id": p.product_id,
                "status": p.status,
                "evidence_url": p.evidence_url,
                "checked_at": p.checked_at,
            }
            for p in self.products
        ]
        return {
            "id": self.id,
            "name": self.name,
            "chain": self.chain,
            "address_road": self.address_road,
            "sido": self.sido,
            "sgg": self.sgg,
            "geo": geo,
            "products": products,
            "hours": self.hours,
            "origin": self.origin,
            "source_url": self.source_url,
            "checked_at": self.checked_at,
        }


@dataclass(frozen=True)
class JibunAddr:
    """지번 주소를 나눈 결과.

    Attributes:
        sido: 시도 이름(수도권 3개 중 하나).
        sgg: 시군구 이름. 구가 있으면 「수원시 영통구」처럼 함께.
        emd: 읍면동 이름(「대치동」「한강로3가」「능서면」).
        ri: 리 이름. 없으면 None.
        san: 산 지번 여부.
        bon: 본번.
        bu: 부번. 없으면 None.
        address: 시도부터 지번까지 이어 붙인 문자열(「서울특별시 강남구 대치동 509」).
    """

    sido: str
    sgg: str
    emd: str
    ri: str | None
    san: bool
    bon: int
    bu: int | None
    address: str


def split_road_address(text: str) -> RoadAddr | None:
    """도로명 주소에서 시도 · 시군구 · 도로명 · 건물번호를 떼어 낸다.

    줄임 시도(「서울」「경기」「서울시」)는 정식 이름으로 바꾼다. 뒤에 붙은 상호 · 층 · 호는
    버린다. 수도권 3개 시도가 아니거나 건물번호가 없으면 None.

    Args:
        text: 도로명 주소 (예: 「서울특별시 구로구 경인로 334 롯데하이마트 개봉점」).

    Returns:
        나눈 결과. 맞지 않는 꼴이면 None.
    """
    match = _ROAD_PATTERN.match(normalize_sido(text))
    if match is None:
        return None
    sido = match.group("sido")
    if sido not in METRO_SIDOS:
        return None
    bon = int(match.group("bon"))
    bu_text = match.group("bu")
    bu = int(bu_text) if bu_text is not None else None
    number = f"{bon}" if bu is None else f"{bon}-{bu}"
    sgg = match.group("sgg")
    eup = match.group("eup")
    eup_part = f"{eup} " if eup else ""
    road = re.sub(r"\s+", "", match.group("road"))
    return RoadAddr(
        sido=sido,
        sgg=sgg,
        road=road,
        bon=bon,
        bu=bu,
        address_road=f"{sido} {sgg} {eup_part}{road} {number}",
    )


def split_jibun_address(text: str) -> JibunAddr | None:
    """지번 주소에서 시도 · 시군구 · 읍면동 · 리 · 산 여부 · 본번[-부번]을 떼어 낸다.

    쉼표 뒤(상호 · 층 · 호)는 버린다. 시군구가 「수원시 영통구」처럼 두 낱말이면 함께 쓴다.

    Args:
        text: 지번 주소 (예: 「서울 강남구 대치동 509 하이마트사옥 지하 1층」).

    Returns:
        나눈 결과. 시도가 수도권이 아니거나 읍면동 · 본번이 없으면 None.
    """
    tokens = normalize_sido(text.split(",")[0]).split()
    if len(tokens) < 3 or tokens[0] not in METRO_SIDOS:
        return None
    sido = tokens[0]
    if tokens[1].endswith("시") and tokens[2].endswith("구"):
        sgg = f"{tokens[1]} {tokens[2]}"
        index = 3
    elif tokens[1].endswith(("구", "시", "군")):
        sgg = tokens[1]
        index = 2
    else:
        return None
    if index >= len(tokens) or _EMD_PATTERN.match(tokens[index]) is None:
        return None
    emd = tokens[index]
    index += 1
    ri: str | None = None
    if index < len(tokens) and _RI_PATTERN.match(tokens[index]):
        ri = tokens[index]
        index += 1
    san = False
    if index < len(tokens) and tokens[index] == "산":
        san = True
        index += 1
    if index >= len(tokens):
        return None
    number = _JIBUN_NUMBER_PATTERN.match(tokens[index])
    if number is None:
        return None
    bon = int(number.group(1))
    bu = int(number.group(2)) if number.group(2) is not None else None
    parts = [sido, sgg, emd] + ([ri] if ri else []) + (["산"] if san else [])
    tail = f"{bon}" if bu is None else f"{bon}-{bu}"
    return JibunAddr(
        sido=sido,
        sgg=sgg,
        emd=emd,
        ri=ri,
        san=san,
        bon=bon,
        bu=bu,
        address=f"{' '.join(parts)} {tail}",
    )


def split_chain_address(text: str, kind: str) -> RoadAddr | JibunAddr | None:
    """공식 매장 찾기의 주소를 나눈다. kind 가 jibun 이면 지번을 먼저 본다.

    Args:
        text: 매장 주소 문자열.
        kind: 주소 종류 표기(jibun 이면 지번 우선, 그 밖이면 도로명 우선).

    Returns:
        RoadAddr 또는 JibunAddr. 둘 다 아니면 None.
    """
    if kind == "jibun":
        return split_jibun_address(text) or split_road_address(text)
    return split_road_address(text) or split_jibun_address(text)


def store_id(chain: str, address_road: str) -> str:
    """체인과 도로명 주소로 안정적인 매장 id 를 만든다.

    Args:
        chain: 체인 id.
        address_road: 도로명 주소(건물번호까지).

    Returns:
        「<chain>-<정규화 주소 sha1 앞 8자>」.
    """
    normalized = " ".join(address_road.split())
    digest = hashlib.sha1(normalized.encode("utf-8")).hexdigest()[:8]
    return f"{chain}-{digest}"


def make_chain_store(
    name: str,
    addr: RoadAddr | JibunAddr,
    source: Source,
    checked_at: datetime.date,
    product_ids: frozenset[str],
    geo: Geo | None,
) -> Store | None:
    """공식 매장 찾기 한 줄을 매장 레코드로 바꾼다. 판매 제품이 하나도 없으면 None.

    제품 칸 상태는 체인 정의의 status 가 있으면 그 값, 없으면 checking(취급 확인 중)이다.
    근거 주소는 체인의 basis_url 이다.
    매장 주소 칸은 도로명이면 도로명, 지번이면 지번 문자열이다.

    Args:
        name: 매장 이름(공식 목록에 적힌 그대로).
        addr: 나눈 주소.
        source: 체인 정의(official_chain).
        checked_at: 목록을 받은 날짜.
        product_ids: 국내 출시(kr_released) 제품 id 집합.
        geo: 공공 주소 DB 좌표 또는 None.

    Returns:
        매장 레코드. 판매 제품이 없으면 None.
    """
    address = addr.address_road if isinstance(addr, RoadAddr) else addr.address
    products = tuple(
        ProductStatus(pid, source.status or "checking", source.basis_url, checked_at.isoformat())
        for pid in source.products
        if pid in product_ids
    )
    if not products:
        return None
    return Store(
        id=store_id(source.id, address),
        name=name.strip(),
        chain=source.id,
        address_road=address,
        sido=addr.sido,
        sgg=addr.sgg,
        geo=geo,
        products=products,
        hours=None,
        origin="chain_list",
        source_url=source.locator_url,
        checked_at=checked_at.isoformat(),
    )


def merge_stores(stores: list[Store], chain_names: Mapping[str, str] | None = None) -> list[Store]:
    """같은 체인 · 같은 도로명 주소의 매장을 하나로 합친다.

    이름 우선순위: 체인 이름으로 시작하는 이름 → 짧은 이름 → 가나다. 입력 순서와 무관하게
    결과가 같다. 제품 칸은 제품 id 기준으로 합친다.

    Args:
        stores: 합칠 매장 목록.
        chain_names: 체인 id → 체인 표시 이름. None 이면 시작 여부는 보지 않는다.

    Returns:
        (체인, 주소) 순으로 정렬된 매장 목록.
    """
    names = chain_names or {}

    def name_rank(s: Store) -> tuple[bool, int, str]:
        chain_name = names.get(s.chain, "")
        not_prefixed = not (chain_name and s.name.startswith(chain_name))
        return (not_prefixed, len(s.name), s.name)

    ordered = sorted(stores, key=lambda s: (s.chain, s.address_road, name_rank(s)))
    merged: dict[tuple[str, str], Store] = {}
    for store in ordered:
        key = (store.chain, store.address_road)
        if key not in merged:
            merged[key] = store
            continue
        first = merged[key]
        known = {p.product_id for p in first.products}
        extra = tuple(p for p in store.products if p.product_id not in known)
        merged[key] = replace(first, products=first.products + extra)
    return [merged[key] for key in sorted(merged)]


def apply_marks(
    stores: list[Store], marks: list[dict[str, object]]
) -> tuple[list[Store], list[str]]:
    """확인 표식을 (매장 id, 제품 id)가 맞는 제품 칸에 덮어쓴다.

    Args:
        stores: 매장 목록.
        marks: store_marks.json 항목 목록.

    Returns:
        (표식이 반영된 매장 목록, 오류 목록). 없는 매장 · 없는 제품은 오류다.
    """
    by_id = {s.id: s for s in stores}
    errors: list[str] = []
    for mark in marks:
        sid = str(mark.get("store_id", ""))
        pid = str(mark.get("product_id", ""))
        store = by_id.get(sid)
        if store is None:
            errors.append(f"{sid}/{pid}: store_id 가 매장 목록에 없다")
            continue
        if not any(p.product_id == pid for p in store.products):
            errors.append(f"{sid}/{pid}: 그 매장에 없는 product_id")
            continue
        evidence = mark.get("evidence_url")
        new_products = tuple(
            ProductStatus(
                p.product_id,
                str(mark.get("status", p.status)),
                evidence if isinstance(evidence, str) else None,
                str(mark.get("checked_at", p.checked_at)),
            )
            if p.product_id == pid
            else p
            for p in store.products
        )
        by_id[sid] = replace(store, products=new_products)
    return [by_id[s.id] for s in stores], errors


def apply_lists(
    stores: list[Store],
    entries: list[dict[str, object]],
    geocode: Callable[[str], Geo | None],
) -> tuple[list[Store], list[str]]:
    """제조사 공식 매장 목록 줄(store_lists.json)을 매장 목록에 합친다.

    줄마다 주소를 도로명 · 건물번호로 정규화한 뒤 매장 id 를 만든다. 같은 id 매장이 있으면
    그 매장의 같은 제품 칸(없으면 새 칸)에 상태 · 근거 · 날짜를 쓴다(이름 · origin 은 그대로).
    없으면 새 매장을 만든다(origin 은 official_list, 좌표는 geocode 로만).

    Args:
        stores: 네이버 등으로 만든 기존 매장 목록.
        entries: store_lists.json 줄 목록.
        geocode: 도로명 주소 → 공공 주소 DB 좌표. 못 찾으면 None.

    Returns:
        (정렬된 매장 목록, 오류 목록). 주소 정규화 실패 · 같은 (체인, 주소, 제품) 중복은
        오류로 남기고 그 줄은 건너뛴다.
    """
    by_id: dict[str, Store] = {s.id: s for s in stores}
    seen: set[tuple[str, str, str]] = set()
    errors: list[str] = []
    for entry in entries:
        chain = str(entry.get("chain", ""))
        name = str(entry.get("name", ""))
        label = f"{chain} · {name}"
        address = entry.get("address")
        addr = split_road_address(address) if isinstance(address, str) else None
        if addr is None:
            errors.append(f"{label}: 주소 정규화 실패 ({address!r})")
            continue
        product_id = str(entry.get("product_id", ""))
        key = (chain, addr.address_road, product_id)
        if key in seen:
            errors.append(f"{label}: 같은 체인 · 주소 · 제품이 중복으로 나왔다 ({product_id})")
            continue
        seen.add(key)
        status = ProductStatus(
            product_id=product_id,
            status=str(entry.get("status", "")),
            evidence_url=str(entry.get("evidence_url", "")),
            checked_at=str(entry.get("checked_at", "")),
        )
        sid = store_id(chain, addr.address_road)
        current = by_id.get(sid)
        if current is None:
            by_id[sid] = Store(
                id=sid,
                name=name,
                chain=chain,
                address_road=addr.address_road,
                sido=addr.sido,
                sgg=addr.sgg,
                geo=geocode(addr.address_road),
                products=(status,),
                hours=None,
                origin="official_list",
                source_url=status.evidence_url or "",
                checked_at=status.checked_at,
            )
            continue
        if any(p.product_id == product_id for p in current.products):
            cells = tuple(status if p.product_id == product_id else p for p in current.products)
        else:
            cells = current.products + (status,)
        by_id[sid] = replace(current, products=cells)
    return sorted(by_id.values(), key=lambda s: (s.chain, s.address_road)), errors
