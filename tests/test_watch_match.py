"""watch.match (제품 이름 규칙 대응) 단위 테스트."""

import json
from pathlib import Path
from typing import Any

import pytest

from watch.match import Rule, load_rules, match_product

RULES_PATH = Path(__file__).resolve().parents[1] / "watch" / "match_rules.json"


def _rules(*entries: dict[str, Any]) -> list[Rule]:
    """테스트용 규칙 목록을 만든다."""
    return [
        Rule(
            product_id=str(entry["product_id"]),
            all=tuple(entry["all"]),
            any=tuple(entry["any"]),
            exclude=tuple(entry["exclude"]),
        )
        for entry in entries
    ]


def test_match_requires_all_keywords() -> None:
    """all 의 낱말이 전부 있어야 일치한다."""
    rules = _rules({"product_id": "p", "all": ["가짜", "안경"], "any": [], "exclude": []})
    assert match_product("가짜 안경 X", rules) == "p"
    assert match_product("가짜 목걸이", rules) is None


def test_match_any_needs_one_when_present_and_empty_passes() -> None:
    """any 는 하나만 있으면 되고, 비어 있으면 통과한다."""
    rules = _rules({"product_id": "a", "all": [], "any": ["알파", "beta"], "exclude": []})
    assert match_product("BETA 모델", rules) == "a"
    assert match_product("감마 모델", rules) is None
    open_rules = _rules({"product_id": "b", "all": ["감마"], "any": [], "exclude": []})
    assert match_product("감마", open_rules) == "b"


def test_match_ignores_case_and_spaces() -> None:
    """소문자 · 공백 제거 비교를 한다."""
    rules = _rules({"product_id": "p", "all": ["Rokid"], "any": [], "exclude": []})
    assert match_product("R o k i d 글래스", rules) == "p"


def test_match_exclude_blocks() -> None:
    """exclude 낱말이 하나라도 있으면 일치하지 않는다."""
    rules = _rules({"product_id": "p", "all": ["로키드"], "any": [], "exclude": ["스타일"]})
    assert match_product("로키드 스타일", rules) is None
    assert match_product("로키드 글래스", rules) == "p"


def test_match_common_exclusions_apply_to_all_rules() -> None:
    """공통 제외어(클립 · 케이스 등)는 어떤 규칙에도 걸린다."""
    rules = _rules({"product_id": "p", "all": ["레이밴"], "any": [], "exclude": []})
    assert match_product("레이밴 케이스", rules) is None
    assert match_product("레이밴 교체 렌즈", rules) is None
    assert match_product("레이밴 교체렌즈", rules) is None
    assert match_product("레이밴 필름 보호", rules) is None
    assert match_product("레이밴 스트랩", rules) is None
    assert match_product("레이밴 클립", rules) is None
    assert match_product("레이밴 코받침", rules) is None


def test_match_first_rule_wins() -> None:
    """위에서부터 첫 일치 규칙을 고른다."""
    rules = _rules(
        {"product_id": "first", "all": ["메타"], "any": [], "exclude": []},
        {"product_id": "second", "all": ["메타"], "any": ["노바"], "exclude": []},
    )
    assert match_product("메타 노바", rules) == "first"


def test_match_none_when_no_rule() -> None:
    """어느 규칙에도 맞지 않으면 None 이다."""
    assert match_product("전혀 다른 물건", []) is None


def test_load_rules_reads_repo_file() -> None:
    """저장소의 규칙 파일이 읽히고 제품 id 8개를 가진다."""
    rules = load_rules(RULES_PATH)
    ids = [rule.product_id for rule in rules]
    assert ids == [
        "ray-ban-meta",
        "oakley-meta-vanguard",
        "oakley-meta-hstn",
        "even-g2",
        "rokid-glasses-style",
        "rokid-glasses",
        "meta-glasses",
        "samsung-gentle-monster",
    ]


def test_load_rules_repo_rokid_korean_spelling(tmp_path: Path) -> None:
    """저장소 규칙은 로키드 한글 표기도 Rokid 제품으로 받는다."""
    rules = load_rules(RULES_PATH)
    assert match_product("로키드 AI 글래스 2", rules) == "rokid-glasses"
    assert match_product("로키드 AI 스타일 에디션", rules) == "rokid-glasses-style"


def test_load_rules_rejects_bad_entry(tmp_path: Path) -> None:
    """product_id 가 없는 규칙은 오류다."""
    path = tmp_path / "rules.json"
    path.write_text(json.dumps([{"all": ["x"]}]), encoding="utf-8")
    with pytest.raises(ValueError):
        load_rules(path)


def test_match_eclipse_lens_is_not_clip_accessory() -> None:
    """이클립스(렌즈 색 이름)는 클립 액세서리 제외어에 걸리지 않는다."""
    rules = _rules({"product_id": "meta", "all": ["메타"], "any": ["카프리"], "exclude": []})
    assert match_product("메타 카프리 리사 에디션 이클립스/그레이 렌즈", rules) == "meta"
    assert match_product("메타 카프리 클립 액세서리", rules) is None


RULES_REPO = RULES_PATH


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("메타 레이밴 디스플레이 가상 모델", None),
        ("Rokid Max 2 AR 글래스", None),
        ("로키드 스테이션 2", None),
        ("젠틀몬스터 선글라스 가상 모델", None),
        ("오클리 하우스틴 OO9102 선글라스", None),
        ("이븐리얼리티스 R1 스마트링 (G2 호환)", None),
        ("레이밴 메타 가상 안경 그린", "ray-ban-meta"),
        ("Rokid AI 글래스", "rokid-glasses"),
        ("Rokid AI 글래스 스타일", "rokid-glasses-style"),
        ("삼성 인텔리전트 아이웨어 가상 모델", "samsung-gentle-monster"),
        ("오클리 메타 하우스틴 가상 모델", "oakley-meta-hstn"),
        ("이븐 G2 가상 안경", "even-g2"),
    ],
)
def test_match_repo_rules_wrong_and_right_cases(name: str, expected: str | None) -> None:
    """저장소 규칙: 다른 제품군은 None, 정상 제품은 제 id 로 맞는다."""
    assert match_product(name, load_rules(RULES_REPO)) == expected
