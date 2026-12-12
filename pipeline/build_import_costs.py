"""해외 전용 제품의 직구 예상 비용 파일(data/import_costs.json)을 만드는 CLI.

실행: `python -m pipeline.build_import_costs [--data data]`
입력은 products.json(overseas_only 의 가격 줄)과 import_rules.json 이다.
같은 입력이면 같은 바이트를 쓴다 (정렬 · indent 1 · ensure_ascii False).
"""

import argparse
import json
import pathlib
import sys
from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any, Final

from pipeline.import_cost import estimate

_OUTPUT_NAME: Final = "import_costs.json"
_SKIP_REASON: Final = "환율 없음"
_RULE_IDS: Final[tuple[str, ...]] = (
    "customs_fx",
    "customs_value",
    "duty_free_small",
    "vat_base_import",
    "vat_rate",
)


def _read_json(path: pathlib.Path) -> object:
    """JSON 파일을 읽는다.

    Args:
        path: 읽을 파일 경로.

    Returns:
        파싱한 값.
    """
    data: object = json.loads(path.read_text(encoding="utf-8"))
    return data


def _price_line(line: Mapping[str, Any]) -> tuple[Decimal, str]:
    """가격 줄 하나에서 계산에 쓸 가격(할인가 우선, 없으면 정가)과 통화를 고른다.

    Args:
        line: products.json 의 prices 항목.

    Returns:
        (가격을 Decimal 로 바꾼 값, 통화 코드). 정수로 버리지 않는다.
    """
    price = line["sale_price"] if line.get("sale_price") is not None else line["list_price"]
    return Decimal(str(price)), str(line["currency"])


def build_import_costs(
    products: Sequence[Mapping[str, Any]], rules: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """해외 전용 제품의 가격 줄마다 관세율 경우별 예상 비용을 계산한다.

    환율이 없는 통화의 줄은 estimates 를 비우고 skipped 로 표시한다.

    Args:
        products: products.json 의 레코드 목록.
        rules: import_rules.json 객체.

    Returns:
        product_id 순으로 정렬된 예상 비용 줄 목록 (제품 안은 가격 줄 순서).
    """
    fx_rows = {str(f["currency"]): f for f in rules.get("fx", [])}
    scenarios = list(rules.get("duty_scenarios", []))
    overseas = sorted(
        (p for p in products if p.get("status") == "overseas_only"),
        key=lambda p: str(p.get("id")),
    )
    rows: list[dict[str, Any]] = []
    for product in overseas:
        for line in product.get("prices", []):
            price, currency = _price_line(line)
            row: dict[str, Any] = {
                "product_id": product.get("id"),
                "model": line.get("model"),
                "price": int(price) if price == price.to_integral_value() else float(price),
                "currency": currency,
                "fx": None,
                "shipping_assumed": 0,
                "estimates": [],
                "rule_ids": [],
            }
            fx_row = fx_rows.get(currency)
            if fx_row is None:
                row["skipped"] = _SKIP_REASON
                rows.append(row)
                continue
            row["fx"] = {"krw": fx_row["krw"], "as_of": fx_row["as_of"]}
            used_exempt = False
            estimates: list[dict[str, Any]] = []
            for scenario in scenarios:
                result = estimate(price, Decimal(0), currency, rules, scenario)
                used_exempt = used_exempt or result.exempt
                estimates.append(
                    {
                        "scenario_id": result.scenario_id,
                        "label": scenario["label"],
                        "duty": result.duty,
                        "vat": result.vat,
                        "total": result.total,
                        "exempt": result.exempt,
                    }
                )
            row["estimates"] = estimates
            row["rule_ids"] = list(_RULE_IDS) + (["vat_exempt_small"] if used_exempt else [])
            rows.append(row)
    return rows


def main(argv: Sequence[str] | None = None) -> int:
    """자료 폴더의 products.json · import_rules.json 을 읽어 import_costs.json 을 쓴다.

    Args:
        argv: 인자 목록. None 이면 sys.argv[1:] 를 쓴다.

    Returns:
        성공하면 0, 입력 파일이 틀리면 1.
    """
    parser = argparse.ArgumentParser(description="직구 예상 비용 파일을 만든다.")
    parser.add_argument("--data", default="data", help="자료 디렉토리 (기본 data)")
    args = parser.parse_args(argv)
    data_dir = pathlib.Path(args.data)

    products = _read_json(data_dir / "products.json")
    if not isinstance(products, list):
        print("products.json 을 읽을 수 없다 (배열이어야 함)", file=sys.stderr)
        return 1
    rules = _read_json(data_dir / "import_rules.json")
    if not isinstance(rules, dict):
        print("import_rules.json 을 읽을 수 없다 (객체여야 함)", file=sys.stderr)
        return 1

    rows = build_import_costs([p for p in products if isinstance(p, dict)], rules)
    text = json.dumps(rows, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    output = data_dir / _OUTPUT_NAME
    output.write_text(text, encoding="utf-8")
    print(f"import_costs {len(rows)} 줄 → {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
