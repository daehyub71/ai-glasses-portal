"""직구 규칙 · 예상 비용 파일의 칸 규칙 검사 테스트 (schema · checks 연결)."""

import copy
import json
import pathlib
import shutil
from typing import Any

from pipeline.build_import_costs import build_import_costs
from pipeline.checks import check_data_dir
from pipeline.schema import check_import_costs, check_import_rules
from tests.test_import_cost import RULES

ROOT = pathlib.Path(__file__).resolve().parent.parent
REAL_RULES: dict[str, Any] = json.loads(
    (ROOT / "data" / "import_rules.json").read_text(encoding="utf-8")
)
FIXTURE_DIR = pathlib.Path(__file__).parent / "fixtures" / "data_ok"
PRODUCTS: list[dict[str, Any]] = [
    {
        "id": "b-glasses",
        "status": "overseas_only",
        "prices": [
            {
                "model": "기본",
                "list_price": 299,
                "sale_price": None,
                "currency": "USD",
                "source_url": "https://example.com/p",
                "checked_at": "2026-12-11",
            }
        ],
    }
]


def _rows() -> list[dict[str, Any]]:
    """표본 규칙으로 만든 정상 예상 비용 행."""
    return build_import_costs(PRODUCTS, RULES)


def test_schema_import_real_rules_pass() -> None:
    assert check_import_rules(REAL_RULES) == []


def test_schema_import_rules_fx_krw_must_be_positive() -> None:
    obj = copy.deepcopy(RULES)
    obj["fx"][0]["krw"] = 0
    assert any("krw" in e for e in check_import_rules(obj))


def test_schema_import_rules_fx_date_must_be_real() -> None:
    obj = copy.deepcopy(RULES)
    obj["fx"][0]["as_of"] = "2026-02-30"
    assert any("as_of" in e for e in check_import_rules(obj))


def test_schema_import_rules_duplicate_rule_id_is_error() -> None:
    obj = copy.deepcopy(REAL_RULES)
    obj["rules"].append(copy.deepcopy(obj["rules"][0]))
    assert any("중복" in e for e in check_import_rules(obj))


def test_schema_import_rules_grade_must_be_known() -> None:
    obj = copy.deepcopy(REAL_RULES)
    obj["rules"][0]["grade"] = "maybe"
    assert check_import_rules(obj) != []


def test_schema_import_rules_source_url_must_be_https() -> None:
    obj = copy.deepcopy(REAL_RULES)
    obj["rules"][0]["source_url"] = "http://www.law.go.kr/x"
    assert check_import_rules(obj) != []


def test_schema_import_scenario_rate_range() -> None:
    obj = copy.deepcopy(REAL_RULES)
    obj["duty_scenarios"][1]["rate"] = 1.5
    assert any("rate" in e for e in check_import_rules(obj))


def test_schema_import_costs_real_build_passes() -> None:
    assert check_import_costs(_rows(), PRODUCTS, RULES) == []


def test_schema_import_costs_total_mismatch_is_error() -> None:
    rows = _rows()
    rows[0]["estimates"][1]["total"] += 1
    errors = check_import_costs(rows, PRODUCTS, RULES)
    assert any("total" in e for e in errors)


def test_schema_import_costs_unknown_rule_id_is_error() -> None:
    rows = _rows()
    rows[0]["rule_ids"].append("no_such_rule")
    assert any("rule_ids" in e for e in check_import_costs(rows, PRODUCTS, RULES))


def test_schema_import_costs_product_must_be_overseas_only() -> None:
    products = copy.deepcopy(PRODUCTS)
    products[0]["status"] = "kr_released"
    assert any("overseas_only" in e for e in check_import_costs(_rows(), products, RULES))


def test_schema_import_costs_price_must_match_products() -> None:
    rows = _rows()
    rows[0]["price"] = 300
    assert any("price" in e for e in check_import_costs(rows, PRODUCTS, RULES))


def test_schema_import_costs_forbidden_key_is_rejected_by_banned_check() -> None:
    rows = _rows()
    rows[0]["lowest_price"] = 1
    # 금지 칸은 checks 의 자동 수집 가격 검사가 잡는다 (칸 허용 목록에도 없다)
    assert any("lowest_price" in e for e in check_import_costs(rows, PRODUCTS, RULES))


def test_checks_data_dir_without_import_files_is_unchanged(tmp_path: pathlib.Path) -> None:
    target = tmp_path / "data"
    shutil.copytree(FIXTURE_DIR, target)
    assert not any("import_" in e for e in check_data_dir(target))


def test_checks_data_dir_reports_broken_import_costs(tmp_path: pathlib.Path) -> None:
    target = tmp_path / "data"
    shutil.copytree(FIXTURE_DIR, target)
    (target / "import_rules.json").write_text(json.dumps(REAL_RULES, ensure_ascii=False))
    rows = build_import_costs(PRODUCTS, REAL_RULES)
    rows[0]["estimates"][0]["duty"] = 999
    (target / "import_costs.json").write_text(json.dumps(rows, ensure_ascii=False))
    errors = check_data_dir(target)
    assert any(e.startswith("import_costs.json:") for e in errors)


def test_checks_real_data_dir_has_no_import_errors() -> None:
    errors = check_data_dir(ROOT / "data")
    assert not any(e.startswith(("import_rules.json", "import_costs.json")) for e in errors)
