"""M4 독립 검증 지적 — 단서 신호 「까지」 · 표 칸 · 별칭 검사 항목."""

import pathlib

from pipeline.build_leads import render_md
from pipeline.checks import check_product_aliases
from pipeline.leads import Lead, signals

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_signals_until_only_after_number_and_day_or_month() -> None:
    assert "3월까지" in signals("3월까지 출시 예정")
    assert "까지" not in signals("레이밴 까지 체험")


def test_render_md_escapes_url_cell() -> None:
    lead: Lead = {
        "id": "lead-x",
        "kind": "outlook",
        "source": "news",
        "title": "AI 안경 출시",
        "url": "https://a.example/x|y",
        "publisher": "a",
        "published_at": "2026-12-10",
        "product_ids": [],
        "signals": ["출시"],
    }
    md = render_md("2026-12-11", {"outlook": [lead]}, ["outlook"])
    assert "x|y" not in md and "x/y" in md


def test_aliases_companies_and_loose_groups_rules() -> None:
    products = [{"id": "even-g2"}]
    base = {"topic": ["ai안경"], "products": {"even-g2": {"groups": [["이븐"]], "exclude": []}}}
    assert check_product_aliases({**base, "companies": ["구글", "삼성"]}, products) == []
    assert check_product_aliases({**base, "companies": ["구글", ""]}, products)
    assert check_product_aliases(
        {
            **base,
            "products": {
                "even-g2": {"groups": [["이븐"]], "exclude": [""], "loose_groups": [[""]]}
            },
        },
        products,
    )
