"""국내 출시 제품의 가격 검색 링크 · 공식 가격 파일(data/price_links.json)을 만드는 CLI.

실행: `python -m pipeline.build_prices [--data data]`
같은 입력이면 같은 바이트를 쓴다 (정렬 · indent 1 · ensure_ascii False).
"""

import argparse
import json
import pathlib
import sys
from collections.abc import Mapping, Sequence
from typing import Final

from pipeline.prices import official_price_range, search_links, search_query

_OUTPUT_NAME: Final = "price_links.json"


def _read_json(path: pathlib.Path, default: object) -> object:
    """JSON 파일을 읽는다. 파일이 없으면 default 를 돌려준다.

    Args:
        path: 읽을 파일 경로.
        default: 파일이 없을 때 돌려줄 값.

    Returns:
        파싱한 값 또는 default.
    """
    if not path.is_file():
        return default
    data: object = json.loads(path.read_text(encoding="utf-8"))
    return data


def build_price_links(
    products: Sequence[Mapping[str, object]], overrides: Mapping[str, object]
) -> list[dict[str, object]]:
    """국내 출시 제품(kr_released)마다 검색 질의 · 링크 · 공식 가격을 모은다.

    Args:
        products: products.json 의 레코드 목록.
        overrides: 제품 id → 검색 질의 덮어쓰기.

    Returns:
        product_id 순으로 정렬된 {product_id, query, links, official} 목록.
    """
    released = [p for p in products if p.get("status") == "kr_released"]
    rows: list[dict[str, object]] = []
    for product in sorted(released, key=lambda p: str(p.get("id"))):
        rows.append(
            {
                "product_id": product.get("id"),
                "query": search_query(product, overrides),
                "links": search_links(product, overrides),
                "official": official_price_range(product),
            }
        )
    return rows


def main(argv: Sequence[str] | None = None) -> int:
    """자료 폴더의 제품 · 질의 파일을 읽어 price_links.json 을 쓴다.

    Args:
        argv: 인자 목록. None 이면 sys.argv[1:] 를 쓴다.

    Returns:
        성공하면 0, 입력 파일이 틀리면 1.
    """
    parser = argparse.ArgumentParser(description="가격 검색 링크 파일을 만든다.")
    parser.add_argument("--data", default="data", help="자료 디렉토리 (기본 data)")
    args = parser.parse_args(argv)
    data_dir = pathlib.Path(args.data)

    products = _read_json(data_dir / "products.json", None)
    if not isinstance(products, list):
        print("products.json 을 읽을 수 없다 (배열이어야 함)", file=sys.stderr)
        return 1
    overrides = _read_json(data_dir / "price_queries.json", {})
    if not isinstance(overrides, dict):
        print("price_queries.json 은 객체여야 한다", file=sys.stderr)
        return 1

    rows = build_price_links(
        [p for p in products if isinstance(p, dict)],
        overrides,
    )
    text = json.dumps(rows, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    output = data_dir / _OUTPUT_NAME
    output.write_text(text, encoding="utf-8")
    print(f"price_links {len(rows)} 줄 → {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
