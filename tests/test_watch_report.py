"""watch.report (가격 추이 HTML) 단위 테스트."""

from pathlib import Path

from watch.report import build_trend_html, write_trend_html


def test_report_escapes_values() -> None:
    """상품 id · 날짜 등 문자열 값은 HTML 이스케이프된다."""
    html = build_trend_html({"<b>x</b>": {"official": [("2026-12-11", 500)]}})
    assert "<b>x</b>" not in html
    assert "&lt;b&gt;x&lt;/b&gt;" in html


def test_report_has_table_and_svg() -> None:
    """날짜–가격 표와 SVG 꺾은선을 담는다."""
    html = build_trend_html(
        {"p1": {"official": [("2026-12-10", 500), ("2026-12-11", 450)], "overseas": []}}
    )
    assert "<table" in html
    assert "2026-12-10" in html
    assert "450" in html
    assert "<svg" in html
    assert "<polyline" in html


def test_report_empty_history_message() -> None:
    """기록이 없으면 안내 문구를 넣는다."""
    html = build_trend_html({})
    assert "기록 없음" in html or "기록이 없습니다" in html


def test_write_trend_html_creates_file(tmp_path: Path) -> None:
    """write_trend_html 은 지정 경로에 파일을 만든다."""
    out = tmp_path / "price_trend.html"
    write_trend_html({"p1": {"official": [("2026-12-11", 1)]}}, out)
    assert out.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")
