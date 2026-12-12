"""제품별 kind 별 가격 추이를 HTML 한 장으로 만든다."""

import html
from pathlib import Path

from watch.alerts import KIND_LABELS

WIDTH = 640
HEIGHT = 160
PAD = 20


def _sparkline(points: list[tuple[str, int]]) -> str:
    """날짜–가격 목록을 인라인 SVG 꺾은선으로 만든다.

    Args:
        points: (날짜, 가격) 목록(날짜순).

    Returns:
        <svg> 문자열.
    """
    values = [price for _, price in points]
    low, high = min(values), max(values)
    count = len(points)
    coords: list[str] = []
    for index, price in enumerate(values):
        x = WIDTH / 2 if count == 1 else PAD + index * (WIDTH - 2 * PAD) / (count - 1)
        if high == low:
            y = HEIGHT / 2
        else:
            y = HEIGHT - PAD - (price - low) / (high - low) * (HEIGHT - 2 * PAD)
        coords.append(f"{x:.1f},{y:.1f}")
    return (
        f'<svg width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img">'
        f'<polyline fill="none" stroke="#2563eb" stroke-width="2" '
        f'points="{" ".join(coords)}"/>'
        f'<text x="{PAD}" y="14" font-size="12">{html.escape(f"{high:,}원")}</text>'
        f'<text x="{PAD}" y="{HEIGHT - 4}" font-size="12">{html.escape(f"{low:,}원")}</text>'
        "</svg>"
    )


def build_trend_html(history: dict[str, dict[str, list[tuple[str, int]]]]) -> str:
    """가격 추이 HTML 문서를 만든다. 값은 모두 이스케이프한다.

    Args:
        history: 제품 id → kind → (날짜, 가격) 목록.

    Returns:
        HTML 문자열.
    """
    sections: list[str] = []
    for product_id, kinds in history.items():
        sections.append(f"<h2>{html.escape(product_id)}</h2>")
        for kind, points in kinds.items():
            label = html.escape(KIND_LABELS.get(kind, kind))
            sections.append(f"<h3>{label}</h3>")
            if not points:
                sections.append("<p>기록 없음</p>")
                continue
            rows = "".join(
                f"<tr><td>{html.escape(date)}</td><td>{price:,}원</td></tr>"
                for date, price in points
            )
            sections.append(
                "<table><thead><tr><th>날짜</th><th>가격</th></tr></thead>"
                f"<tbody>{rows}</tbody></table>"
            )
            sections.append(_sparkline(points))
    body = "".join(sections) if sections else "<p>기록 없음</p>"
    return (
        "<!DOCTYPE html>\n<html lang=\"ko\">\n<head><meta charset=\"utf-8\">"
        "<title>가격 추이</title>"
        "<style>body{font-family:sans-serif;margin:24px}table{border-collapse:collapse}"
        "td,th{border:1px solid #ccc;padding:4px 8px}</style></head>\n"
        f"<body><h1>가격 추이</h1>{body}</body>\n</html>\n"
    )


def write_trend_html(
    history: dict[str, dict[str, list[tuple[str, int]]]], path: Path
) -> None:
    """추이 HTML 을 지정 경로(개인 폴더)에 저장한다.

    Args:
        history: build_trend_html 과 같은 입력.
        path: 저장 경로.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(build_trend_html(history), encoding="utf-8")
