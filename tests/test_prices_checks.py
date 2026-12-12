"""자동 수집 가격 금지 검사 단위 테스트 (check_no_collected_prices · 자료 디렉토리 연결)."""

import json
import pathlib
import shutil

from pipeline.checks import check_data_dir, check_no_collected_prices

FIXTURE_DIR = pathlib.Path(__file__).parent / "fixtures" / "data_ok"


def _copy_fixture(tmp_path: pathlib.Path) -> pathlib.Path:
    """정상 표본을 임시 폴더로 복사해 그 경로를 돌려준다."""
    target = tmp_path / "data"
    shutil.copytree(FIXTURE_DIR, target)
    return target


def _rewrite(path: pathlib.Path, mutate: object) -> None:
    """JSON 파일을 읽어 mutate(data) 를 적용한 뒤 다시 쓴다."""
    data = json.loads(path.read_text(encoding="utf-8"))
    mutate(data)  # type: ignore[operator]
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def test_prices_checks_clean_fixture_has_no_errors(tmp_path: pathlib.Path) -> None:
    assert check_no_collected_prices(_copy_fixture(tmp_path)) == []


def test_prices_checks_banned_key_anywhere_is_error(tmp_path: pathlib.Path) -> None:
    data_dir = _copy_fixture(tmp_path)

    def add(data: list[dict[str, object]]) -> None:
        data[0]["specs"] = {"nested": {"lowest_price": 1}}  # type: ignore[index]

    _rewrite(data_dir / "products.json", add)
    errors = check_no_collected_prices(data_dir)
    assert any("products.json" in e and "lowest_price" in e for e in errors)


def test_prices_checks_banned_key_in_any_data_file_is_error(tmp_path: pathlib.Path) -> None:
    data_dir = _copy_fixture(tmp_path)
    (data_dir / "store_lists.json").write_text(
        json.dumps([{"chain": "x", "malls": 3}], ensure_ascii=False), encoding="utf-8"
    )
    errors = check_no_collected_prices(data_dir)
    assert any("store_lists.json" in e and "malls" in e for e in errors)


def test_prices_checks_price_source_url_on_comparison_site_is_error(tmp_path: pathlib.Path) -> None:
    data_dir = _copy_fixture(tmp_path)

    def point(data: list[dict[str, object]]) -> None:
        data[0]["prices"][0]["source_url"] = "https://search.danawa.com/dsearch.php?query=x"  # type: ignore[index]

    _rewrite(data_dir / "products.json", point)
    errors = check_no_collected_prices(data_dir)
    assert any("products.json" in e and "danawa.com" in e for e in errors)


def test_prices_checks_history_and_offline_comparison_site_is_error(tmp_path: pathlib.Path) -> None:
    data_dir = _copy_fixture(tmp_path)
    row = {"product_id": "x", "source_url": "https://shopping.naver.com/item/1"}
    (data_dir / "price_history.json").write_text(json.dumps([row]), encoding="utf-8")
    row2 = {"store_id": "y", "source_url": "https://www.enuri.com/a"}
    (data_dir / "offline_prices.json").write_text(json.dumps([row2]), encoding="utf-8")
    errors = check_no_collected_prices(data_dir)
    assert any("price_history.json" in e and "shopping.naver.com" in e for e in errors)
    assert any("offline_prices.json" in e and "enuri.com" in e for e in errors)


def test_prices_checks_coupang_source_is_allowed(tmp_path: pathlib.Path) -> None:
    data_dir = _copy_fixture(tmp_path)
    row = {"product_id": "x", "source_url": "https://www.coupang.com/vp/products/1"}
    (data_dir / "price_history.json").write_text(json.dumps([row]), encoding="utf-8")
    assert check_no_collected_prices(data_dir) == []


def test_prices_checks_price_links_url_is_exempt(tmp_path: pathlib.Path) -> None:
    data_dir = _copy_fixture(tmp_path)
    rows = [
        {
            "product_id": "x",
            "query": "q",
            "links": [{"site": "danawa", "label": "l", "url": "https://search.danawa.com/a"}],
            "official": None,
        }
    ]
    (data_dir / "price_links.json").write_text(json.dumps(rows), encoding="utf-8")
    assert check_no_collected_prices(data_dir) == []


def test_prices_checks_data_dir_reports_banned_source(tmp_path: pathlib.Path) -> None:
    data_dir = _copy_fixture(tmp_path)
    row = {"product_id": "x", "source_url": "https://www.enuri.com/a"}
    (data_dir / "price_history.json").write_text(json.dumps([row]), encoding="utf-8")
    assert any("enuri.com" in e for e in check_data_dir(data_dir))
