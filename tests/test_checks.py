"""pipeline.checks 단위 테스트 (require_sources · check_data_dir · main)."""

import json
import pathlib
import shutil

import pytest

from pipeline.checks import check_data_dir, check_no_collected_prices, main, require_sources


def test_checks_valid_records_return_no_errors() -> None:
    records: list[dict[str, object]] = [
        {"id": "a1", "source_url": "https://example.com/a", "checked_at": "2026-12-11"},
        {"id": "a2", "source_url": "http://example.com/b", "checked_at": "2026-01-02"},
    ]
    assert require_sources(records) == []


def test_checks_missing_source_url_reports_error() -> None:
    records: list[dict[str, object]] = [
        {"id": "x1", "checked_at": "2026-12-11"},
    ]
    errors = require_sources(records)
    assert len(errors) == 1
    assert "x1" in errors[0]
    assert "source_url" in errors[0]


def test_checks_non_http_source_url_reports_error() -> None:
    records: list[dict[str, object]] = [
        {"id": "x2", "source_url": "ftp://example.com/file", "checked_at": "2026-12-11"},
        {"id": "x3", "source_url": "", "checked_at": "2026-12-11"},
    ]
    errors = require_sources(records)
    assert len(errors) == 2
    assert all("source_url" in e for e in errors)


def test_checks_wrong_checked_at_format_reports_error() -> None:
    records: list[dict[str, object]] = [
        {"id": "y1", "source_url": "https://example.com", "checked_at": "2026/12/11"},
        {"id": "y2", "source_url": "https://example.com", "checked_at": "2026-12-1"},
        {"id": "y3", "source_url": "https://example.com"},
    ]
    errors = require_sources(records)
    assert len(errors) == 3
    assert all("checked_at" in e for e in errors)


def test_checks_empty_list_returns_no_errors() -> None:
    assert require_sources([]) == []


# --- 자료 디렉토리 검사 (check_data_dir · main) ---

FIXTURE_DIR = pathlib.Path(__file__).resolve().parent / "fixtures" / "data_ok"


def _copy_fixture(tmp_path: pathlib.Path) -> pathlib.Path:
    """정상 표본을 임시 폴더로 복사해 그 경로를 돌려준다."""
    target = tmp_path / "data"
    shutil.copytree(FIXTURE_DIR, target)
    return target


def _read_json(path: pathlib.Path) -> list[dict[str, object]]:
    """JSON 배열 파일을 읽는다."""
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    assert isinstance(data, list)
    return data


def _write_json(path: pathlib.Path, data: object) -> None:
    """JSON 파일을 쓴다."""
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def test_checks_data_dir_fixture_passes() -> None:
    assert check_data_dir(FIXTURE_DIR) == []


def test_checks_data_dir_missing_file_reports_error(tmp_path: pathlib.Path) -> None:
    data_dir = _copy_fixture(tmp_path)
    (data_dir / "outlook.json").unlink()
    errors = check_data_dir(data_dir)
    assert "outlook.json: 없음" in errors


def test_checks_data_dir_broken_json_reports_error(tmp_path: pathlib.Path) -> None:
    data_dir = _copy_fixture(tmp_path)
    (data_dir / "products.json").write_text("[{", encoding="utf-8")
    errors = check_data_dir(data_dir)
    assert any(e.startswith("products.json: ") and "JSON" in e for e in errors)


def test_checks_data_dir_top_level_object_reports_error(tmp_path: pathlib.Path) -> None:
    data_dir = _copy_fixture(tmp_path)
    _write_json(data_dir / "outlook.json", {"id": "x"})
    errors = check_data_dir(data_dir)
    assert any(e.startswith("outlook.json: ") and "배열" in e for e in errors)


def test_checks_data_dir_prefixes_file_name_on_rule_error(tmp_path: pathlib.Path) -> None:
    data_dir = _copy_fixture(tmp_path)
    features = _read_json(data_dir / "features_kr.json")
    features[0]["product_id"] = "ghost"
    _write_json(data_dir / "features_kr.json", features)
    errors = check_data_dir(data_dir)
    assert errors
    assert all(e.startswith("features_kr.json: ") for e in errors)


def test_checks_main_ok_prints_counts(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(FIXTURE_DIR)]) == 0
    assert "OK products 2 · features 3 · outlook 1" in capsys.readouterr().out


def test_checks_main_error_prints_lines_and_returns_one(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data_dir = _copy_fixture(tmp_path)
    (data_dir / "features_kr.json").unlink()
    assert main([str(data_dir)]) == 1
    out = capsys.readouterr().out
    assert "features_kr.json: 없음" in out
    assert "OK products" not in out


def test_checks_banned_keys_are_case_and_separator_insensitive(tmp_path: pathlib.Path) -> None:
    """칸 이름을 소문자로 바꾸고 _ · - 를 뺀 뒤 금지 목록과 비교한다."""
    for name, key in [
        ("a.json", "Lowest_Price"),
        ("b.json", "lowestPrice"),
        ("c.json", "danawa-price"),
        ("d.json", "enuriPrice"),
        ("e.json", "price_low"),
    ]:
        (tmp_path / name).write_text(json.dumps([{key: 1}]), encoding="utf-8")
    errors = check_no_collected_prices(tmp_path)
    assert len(errors) == 5


def test_checks_comparison_site_url_in_any_file_is_rejected(tmp_path: pathlib.Path) -> None:
    """출처 URL 칸(source_url · url · evidence_url · basis_url · official_url)이 비교면 오류."""
    (tmp_path / "price_history.json").write_text(
        json.dumps([{"evidence_url": "https://prod.danawa.com/list/?cate=1"}]), encoding="utf-8"
    )
    (tmp_path / "products.json").write_text(
        json.dumps([{"id": "x", "official_url": "https://www.enuri.com/x"}]), encoding="utf-8"
    )
    errors = check_no_collected_prices(tmp_path)
    assert any("price_history.json" in e for e in errors)
    assert any("products.json" in e for e in errors)


def test_checks_price_links_url_stays_exempt(tmp_path: pathlib.Path) -> None:
    """price_links.json 의 url 은 링크라서 예외다."""
    (tmp_path / "price_links.json").write_text(
        json.dumps([{"url": "https://prod.danawa.com/list/?cate=1"}]), encoding="utf-8"
    )
    assert check_no_collected_prices(tmp_path) == []
