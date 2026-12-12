"""pipeline.checks — 뉴스 · 영상 · 별칭 · 질의 파일 검사 연결."""

import json
import pathlib
import shutil

from pipeline.checks import check_data_dir, check_product_aliases, check_query_file, main

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def _copy_base(target: pathlib.Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    for name in ("products.json", "features_kr.json", "outlook.json"):
        shutil.copy(DATA / name, target / name)


def test_check_product_aliases_accepts_real_file() -> None:
    aliases = json.loads((DATA / "product_aliases.json").read_text("utf-8"))
    products = json.loads((DATA / "products.json").read_text("utf-8"))
    assert check_product_aliases(aliases, products) == []


def test_check_product_aliases_flags_unknown_product_and_empty_topic() -> None:
    products = [{"id": "even-g2"}]
    bad = {"topic": [], "products": {"nope": {"groups": [["a"]], "exclude": []}}}
    errors = check_product_aliases(bad, products)
    assert any("nope" in e for e in errors)
    assert any("topic" in e for e in errors)


def test_check_product_aliases_flags_bad_groups() -> None:
    products = [{"id": "even-g2"}]
    bad = {"topic": ["ai안경"], "products": {"even-g2": {"groups": [[""]], "exclude": []}}}
    assert check_product_aliases(bad, products)


def test_check_query_file_accepts_list_and_bundle() -> None:
    assert check_query_file(["AI 안경", "스마트 안경"]) == []
    assert check_query_file({"outlook": ["AI 안경 출시"], "events": ["AI 안경 팝업"]}) == []


def test_check_query_file_rejects_empty_and_duplicates() -> None:
    assert check_query_file([]) != []
    assert check_query_file(["AI 안경", "AI 안경"]) != []
    assert check_query_file({"outlook": []}) != []
    assert check_query_file(["", "x"]) != []


def test_check_data_dir_reports_bad_news_row(tmp_path: pathlib.Path) -> None:
    _copy_base(tmp_path)
    (tmp_path / "news.json").write_text(
        json.dumps([{"id": "bad", "description": "본문"}]), encoding="utf-8"
    )
    errors = check_data_dir(tmp_path)
    assert any(e.startswith("news.json") for e in errors)


def test_check_data_dir_reports_bad_query_file(tmp_path: pathlib.Path) -> None:
    _copy_base(tmp_path)
    (tmp_path / "lead_queries.json").write_text(json.dumps({"outlook": []}), encoding="utf-8")
    assert any(e.startswith("lead_queries.json") for e in check_data_dir(tmp_path))


def test_main_summary_line_includes_news_and_videos(tmp_path: pathlib.Path, capsys: object) -> None:
    _copy_base(tmp_path)
    (tmp_path / "news.json").write_text("[]", encoding="utf-8")
    (tmp_path / "videos.json").write_text("[]", encoding="utf-8")
    assert main([str(tmp_path)]) == 0
    out = capsys.readouterr().out  # type: ignore[attr-defined]
    assert "news 0" in out and "videos 0" in out
