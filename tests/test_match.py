"""pipeline.match — 제품 · 주제 찾기."""

import pathlib

from pipeline.match import is_on_topic, load_aliases, match_products

_ROOT = pathlib.Path(__file__).resolve().parents[1]
ALIASES = load_aliases(_ROOT / "data" / "product_aliases.json")


def test_match_finds_product_with_spacing_and_spelling_variants() -> None:
    assert match_products("레이벤 메타 일주일 후기", ALIASES) == ["ray-ban-meta"]
    assert match_products("Ray-Ban Meta review", ALIASES) == ["ray-ban-meta"]


def test_match_separates_display_model() -> None:
    assert match_products("메타 레이밴 디스플레이 후기", ALIASES) == ["meta-ray-ban-display"]


def test_match_returns_several_products() -> None:
    found = match_products("이븐 G2 대 로키드 AI 글래스 비교", ALIASES)
    assert found == ["even-g2", "rokid-glasses"]


def test_match_excludes_other_rokid_lines() -> None:
    assert match_products("Rokid Max 2 AR 글래스", ALIASES) == []


def test_match_returns_empty_for_unrelated_text() -> None:
    assert match_products("치과 전시회의 3D 안경", ALIASES) == []


def test_topic_needs_contiguous_keyword() -> None:
    assert is_on_topic("삼성, AI 안경 출시", ALIASES)
    assert is_on_topic("스마트 글래스 시장 전망", ALIASES)
    assert not is_on_topic("AI 확산과 3D 안경", ALIASES)


def test_match_loose_groups_only_when_asked() -> None:
    title = "삼성 AI 안경, 화면 없이 음성만으로 통역"
    assert match_products(title, ALIASES) == []
    assert match_products(title, ALIASES, loose=True) == ["samsung-gentle-monster"]
