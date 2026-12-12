"""주간 단서 수집 CLI — 언론사 RSS 항목 → 확인 전 단서 목록.

결과는 저장소 밖에만 쓴다: `~/.cache/ai-glasses-portal/leads/<날짜>.json` 과 사람이 읽는
`<날짜>.md`. 원본 피드는 `build_news` 와 같은 `~/.cache/ai-glasses-portal/raw/rss/<날짜>/` 를 쓴다
(같은 날이면 다시 받지 않는다). 블로그 검색은 쓰지 않는다(2026-12-11 네이버 약관).

묶음(`outlook` · `events` · `features`)은 `data/lead_queries.json` 의 질의 낱말로 정한다. 세 묶음에
모두 든 낱말은 빼고, 제목에 가장 많이 든 묶음으로 간다. 어느 묶음에도 안 맞는 항목은 버린다.

사용: `venv/bin/python -m pipeline.build_leads [--today YYYY-MM-DD] [--data data]`
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, Final

from pipeline.leads import Lead, known_urls, rank, to_lead
from pipeline.match import load_aliases
from pipeline.news import KST
from pipeline.rss import FeedError, fetch_feed, load_feed, parse_feed

ROOT: Final[Path] = Path(__file__).resolve().parents[1]
CACHE: Final[Path] = Path.home() / ".cache" / "ai-glasses-portal"
FEEDS_PATH: Final[Path] = ROOT / "sources" / "news_feeds.json"
KIND_NAMES: Final[dict[str, str]] = {
    "outlook": "출시 예정 · 국내 출시 동향",
    "events": "행사 · 체험",
    "features": "기능 · 한국어 지원",
}
WARNING: Final[str] = "**확인 전 단서 — 공식 발표 · 보도자료로 대조한 뒤에만 자료에 반영**"
WORD_RE: Final[re.Pattern[str]] = re.compile(r"[0-9A-Za-z가-힣]+")

Fetch = Callable[[str], bytes]


def kind_terms(queries: dict[str, list[str]]) -> dict[str, set[str]]:
    """묶음별 판별 낱말. 세 묶음에 모두 든 낱말(AI · 안경 등)은 뺀다.

    Args:
        queries: 묶음 이름 → 질의 목록.

    Returns:
        묶음 이름 → 낱말 집합(소문자, 2자 이상).
    """
    words: dict[str, set[str]] = {}
    for kind, items in queries.items():
        found: set[str] = set()
        for query in items:
            found.update(w.lower() for w in WORD_RE.findall(query) if len(w) >= 2)
        words[kind] = found
    common = set.intersection(*words.values()) if words else set()
    return {kind: found - common for kind, found in words.items()}


def classify(title: str, terms: dict[str, set[str]]) -> str | None:
    """제목에 가장 많이 든 묶음 이름. 하나도 안 맞으면 None(앞에 적힌 묶음이 이긴다).

    Args:
        title: 기사 제목.
        terms: `kind_terms` 의 결과.

    Returns:
        묶음 이름 또는 None.
    """
    lowered = title.lower()
    best: str | None = None
    best_score = 0
    for kind, found in terms.items():
        score = sum(1 for word in found if word in lowered)
        if score > best_score:
            best, best_score = kind, score
    return best


def _cell(text: str) -> str:
    """표 칸에 넣을 수 있게 줄바꿈과 세로선을 바꾼다."""
    return " ".join(text.replace("|", "/").split())


def render_md(today: str, grouped: dict[str, list[Lead]], kinds: list[str]) -> str:
    """사람이 읽는 단서 목록(md)을 만든다.

    Args:
        today: 기준일.
        grouped: 묶음 이름 → 단서 목록.
        kinds: 보여 줄 묶음 순서.

    Returns:
        마크다운 문자열.
    """
    lines = [f"# 확인 전 단서 ({today})", "", WARNING, ""]
    for kind in kinds:
        lines.append(f"## {KIND_NAMES.get(kind, kind)} (`{kind}`)")
        lines.append("")
        leads = grouped.get(kind, [])
        if not leads:
            lines.append("(단서 없음)")
            lines.append("")
            continue
        lines.append("| 날짜 | 출처 구분 | 제목 | 신호 | 링크 |")
        lines.append("|---|---|---|---|---|")
        for lead in leads:
            origin = ("뉴스" if lead["source"] == "news" else "블로그") + " · " + lead["publisher"]
            lines.append(
                f"| {lead['published_at']} | {_cell(origin)} | {_cell(lead['title'])} | "
                f"{_cell(', '.join(lead['signals']))} | {_cell(lead['url'])} |"
            )
        lines.append("")
    return "\n".join(lines)


def build_leads(
    *,
    data_dir: Path,
    today: str,
    queries: dict[str, list[str]],
    feeds: list[dict[str, Any]],
    raw_dir: Path,
    out_dir: Path,
    fetch: Fetch | None,
    sleep: Callable[[float], None] = time.sleep,
    out: Callable[[str], None] = print,
) -> int:
    """피드별 항목을 모아 묶음별 단서 목록을 쓴다.

    Args:
        data_dir: data 폴더(별칭 · 이미 아는 자료).
        today: 기준일(YYYY-MM-DD).
        queries: 묶음 이름 → 질의 목록.
        feeds: 피드 목록(`sources/news_feeds.json`).
        raw_dir: 이 날짜의 피드 원본 폴더.
        out_dir: 단서 파일을 쓸 폴더(저장소 밖).
        fetch: 주소 → 바이트 함수. None 이면 저장된 원본만 쓴다.
        sleep: 피드 사이 대기 함수.
        out: 출력 함수.

    Returns:
        종료 코드(0 성공, 1 실패 — 피드가 하나도 읽히지 않으면 단서 파일을 쓰지 않는다).
    """
    aliases = load_aliases(data_dir / "product_aliases.json")
    known = known_urls(data_dir)
    terms = kind_terms(queries)
    leads: list[Lead] = []
    ok = 0
    for feed in feeds:
        try:
            xml = load_feed(str(feed["id"]), str(feed["feed_url"]), raw_dir, fetch, sleep)
        except FeedError as exc:
            out(f"피드 실패: {feed['id']} — {exc}")
            continue
        ok += 1
        for item in parse_feed(xml):
            kind = classify(item["title"], terms)
            if kind is None:
                continue
            lead = to_lead(
                {"title": item["title"], "originallink": item["link"], "pubDate": item["pub_date"]},
                kind,
                aliases,
            )
            if lead is not None:
                lead["publisher"] = str(feed["outlet"])
                leads.append(lead)
    if ok == 0:
        out("모든 피드 실패 — 단서 파일은 쓰지 않음")
        return 1
    grouped = rank(leads, known, today)
    out_dir.mkdir(parents=True, exist_ok=True)
    kinds = list(queries)
    json_path = out_dir / f"{today}.json"
    md_path = out_dir / f"{today}.md"
    json_path.write_text(
        json.dumps({kind: grouped.get(kind, []) for kind in kinds}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    md_path.write_text(render_md(today, grouped, kinds), encoding="utf-8")
    counts = " · ".join(f"{kind} {len(grouped.get(kind, []))}" for kind in kinds)
    out(f"leads {counts} → {md_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI 진입점.

    Args:
        argv: 인자 목록(없으면 sys.argv).

    Returns:
        종료 코드.
    """
    parser = argparse.ArgumentParser(description="확인 전 단서 수집 (언론사 RSS)")
    parser.add_argument("--today", default=None, help="기준일 YYYY-MM-DD (기본: 오늘 KST)")
    parser.add_argument("--data", default="data", help="data 폴더")
    args = parser.parse_args(argv)

    today = args.today or datetime.datetime.now(KST).date().isoformat()
    data_dir = Path(args.data)
    if not data_dir.is_absolute():
        data_dir = ROOT / data_dir
    queries: dict[str, list[str]] = json.loads(
        (data_dir / "lead_queries.json").read_text(encoding="utf-8")
    )
    feeds: list[dict[str, Any]] = json.loads(FEEDS_PATH.read_text(encoding="utf-8"))
    return build_leads(
        data_dir=data_dir,
        today=today,
        queries=queries,
        feeds=feeds,
        raw_dir=CACHE / "raw" / "rss" / today,
        out_dir=CACHE / "leads",
        fetch=fetch_feed,
        out=lambda line: print(line, file=sys.stdout),
    )


if __name__ == "__main__":
    raise SystemExit(main())
