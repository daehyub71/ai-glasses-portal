"""pipeline.build_prices CLI 단위 테스트 (data/price_links.json 생성 · 결정성)."""

import json
import pathlib

import pytest

from pipeline.build_prices import main

PRODUCTS: list[dict[str, object]] = [
    {
        "id": "zeta-glasses",
        "name_ko": "제타 글래스 (프로)",
        "status": "kr_released",
        "prices": [{"model": "기본", "list_price": 500000, "sale_price": None, "currency": "KRW"}],
    },
    {
        "id": "alpha-glasses",
        "name_ko": "알파 글래스",
        "status": "kr_released",
        "prices": [
            {"model": "기본", "list_price": 300000, "sale_price": 280000, "currency": "KRW"}
        ],
    },
    {
        "id": "upcoming-glasses",
        "name_ko": "예정 글래스",
        "status": "upcoming",
        "prices": [],
    },
]


def _write_data(tmp_path: pathlib.Path, queries: object | None) -> pathlib.Path:
    """제품 파일(과 선택적으로 질의 파일)을 임시 자료 폴더에 쓴다."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "products.json").write_text(json.dumps(PRODUCTS, ensure_ascii=False), "utf-8")
    if queries is not None:
        (data_dir / "price_queries.json").write_text(json.dumps(queries), "utf-8")
    return data_dir


def test_build_prices_writes_only_kr_released_sorted(tmp_path: pathlib.Path) -> None:
    data_dir = _write_data(tmp_path, {})
    assert main(["--data", str(data_dir)]) == 0
    rows = json.loads((data_dir / "price_links.json").read_text("utf-8"))
    assert [row["product_id"] for row in rows] == ["alpha-glasses", "zeta-glasses"]
    assert set(rows[0]) == {"product_id", "query", "links", "official"}
    assert rows[0]["official"] == {
        "min": 300000,
        "max": 300000,
        "sale_min": 280000,
        "currency": "KRW",
    }


def test_build_prices_applies_query_overrides(tmp_path: pathlib.Path) -> None:
    data_dir = _write_data(tmp_path, {"zeta-glasses": "제타 프로"})
    assert main(["--data", str(data_dir)]) == 0
    rows = json.loads((data_dir / "price_links.json").read_text("utf-8"))
    zeta = next(row for row in rows if row["product_id"] == "zeta-glasses")
    assert zeta["query"] == "제타 프로"


def test_build_prices_is_deterministic(tmp_path: pathlib.Path) -> None:
    data_dir = _write_data(tmp_path, {})
    main(["--data", str(data_dir)])
    first = (data_dir / "price_links.json").read_bytes()
    main(["--data", str(data_dir)])
    assert (data_dir / "price_links.json").read_bytes() == first


def test_build_prices_missing_products_returns_one(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--data", str(tmp_path)]) == 1
    assert "products.json" in capsys.readouterr().err
