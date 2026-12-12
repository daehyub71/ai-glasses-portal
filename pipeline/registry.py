"""판매처 체인 정의(sources/<id>/source.json)를 읽고 칸을 검사한다 (docs/SCHEMA.md)."""

import json
import pathlib
from dataclasses import dataclass
from typing import Final

REQUIRED_KEYS: Final[tuple[str, ...]] = (
    "id",
    "name",
    "kind",
    "products",
    "basis_url",
    "basis_note",
)
# official_chain(체인 공식 매장 찾기 — ego lite 수집분) 에만 필요한 칸
CHAIN_KEYS: Final[tuple[str, ...]] = ("raw_file", "locator_url")
KINDS: Final[frozenset[str]] = frozenset({"official_chain", "official_list"})


@dataclass(frozen=True)
class Source:
    """판매처 체인 정의 한 건.

    Attributes:
        id: 체인 id. 폴더 이름과 같다.
        name: 체인 표시 이름.
        kind: 수집 방식. official_chain(체인 공식 매장 찾기) 또는 official_list(제조사 목록).
        products: 이 체인이 판매하는 제품 id 목록.
        basis_url: 체인이 판매처라는 근거 주소(제품 칸의 evidence_url).
        basis_note: 근거 설명.
        raw_file: 원본 파일 이름 접두어(예: lotte-himart_stores). official_chain 만 쓴다.
        locator_url: 체인 매장 찾기 주소(매장의 source_url). official_chain 만 쓴다.
        status: 체인 전체 판매 상태(선택). 있으면 체인 매장의 제품 칸에 그대로 쓴다
            (LIST_STATUSES 중 하나). 없으면 checking. official_chain 만 쓴다.
    """

    id: str
    name: str
    kind: str
    products: tuple[str, ...]
    basis_url: str
    basis_note: str
    raw_file: str = ""
    locator_url: str = ""
    status: str = ""


def _parse(folder: str, data: dict[str, object]) -> Source:
    """JSON 객체 하나를 Source 로 바꾼다.

    Args:
        folder: 이 정의가 든 폴더 이름.
        data: source.json 을 읽은 객체.

    Returns:
        검사를 통과한 Source.

    Raises:
        ValueError: 필수 칸이 없거나, 형식이 틀리거나, id 가 폴더 이름과 다르거나,
            kind 를 모를 때.
    """
    for key in REQUIRED_KEYS:
        if key not in data:
            raise ValueError(f"{folder}/source.json: {key} 칸이 없다")
    kind_value = data["kind"]
    if not isinstance(kind_value, str) or kind_value not in KINDS:
        raise ValueError(f"{folder}/source.json: kind {kind_value!r} 는 알 수 없다")
    if kind_value == "official_chain":
        for key in CHAIN_KEYS:
            if key not in data:
                raise ValueError(f"{folder}/source.json: {key} 칸이 없다")

    def text(key: str) -> str:
        if key not in data:
            return ""
        value = data[key]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{folder}/source.json: {key} 는 비어 있지 않은 문자열이어야 한다")
        return value

    def words(key: str) -> tuple[str, ...]:
        if key not in data:
            return ()
        value = data[key]
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise ValueError(f"{folder}/source.json: {key} 는 문자열 목록이어야 한다")
        return tuple(value)

    source_id = text("id")
    if source_id != folder:
        raise ValueError(f"{folder}/source.json: id({source_id})가 폴더 이름과 다르다")
    status = text("status")
    # schema 는 stores 를 가져오므로(순환), 값 검사는 함수 안에서 가져온다.
    from pipeline.schema import LIST_STATUSES

    if status and status not in LIST_STATUSES:
        raise ValueError(f"{folder}/source.json: status {status!r} 는 허용 값 중 하나여야 한다")
    return Source(
        id=source_id,
        name=text("name"),
        kind=text("kind"),
        products=words("products"),
        basis_url=text("basis_url"),
        basis_note=text("basis_note"),
        raw_file=text("raw_file"),
        locator_url=text("locator_url"),
        status=status,
    )


def load_sources(root: pathlib.Path) -> list[Source]:
    """저장소 루트의 sources/ 아래 모든 체인 정의를 읽는다.

    Args:
        root: 저장소 루트 경로. 그 아래 sources/ 를 본다.

    Returns:
        id 순으로 정렬된 Source 목록.

    Raises:
        ValueError: 어떤 source.json 이 칸 규칙을 어길 때.
    """
    sources: list[Source] = []
    for folder in sorted((root / "sources").iterdir()):
        path = folder / "source.json"
        if not folder.is_dir() or not path.is_file():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"{folder.name}/source.json: 객체가 아니다")
        sources.append(_parse(folder.name, data))
    return sorted(sources, key=lambda s: s.id)
