"""뉴스 수집 CLI — 언론사 RSS 피드 → 줄 만들기 → 합치기 → 요약 → `data/news.json`.

사용: `venv/bin/python -m pipeline.build_news [--no-summary] [--max-summaries 40]
[--today YYYY-MM-DD] [--offline CACHE_DIR]`.
피드 목록은 `sources/news_feeds.json`. 원본 응답은 저장소 밖
`~/.cache/ai-glasses-portal/raw/rss/<날짜>/<피드 id>.xml` 에 두고, 같은 날 파일이
있으면 다시 받지 않는다.
네이버 검색 줄(origin 없음)은 이번 실행에서 모두 버린다. 피드가 하나도 읽히지 않으면
`news.json` 을 건드리지 않고 종료 코드 1.

요약 대상은 피드의 `summary_allowed` 가 참인 언론사 줄뿐이다.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
import time
from collections import Counter
from collections.abc import Callable, Collection, Mapping
from pathlib import Path
from typing import Any, Final

from pipeline.ego_gemini import gemini_backend
from pipeline.env import load_env
from pipeline.match import Aliases, load_aliases, match_products, normalize
from pipeline.news import KST, PHOTO_PREFIXES, check_news, merge_news, to_news
from pipeline.rss import FeedError, fetch_feed, load_feed, parse_feed
from pipeline.summarize import Backend, check_summary, haiku_backend, summarize

ROOT: Final[Path] = Path(__file__).resolve().parents[1]
FEEDS_PATH: Final[Path] = ROOT / "sources" / "news_feeds.json"
RAW_ROOT: Final[Path] = Path.home() / ".cache" / "ai-glasses-portal" / "raw" / "rss"

Fetch = Callable[[str], bytes]


def load_feeds(path: Path) -> list[dict[str, Any]]:
    """피드 목록(`sources/news_feeds.json`)을 읽는다.

    Args:
        path: 피드 목록 파일.

    Returns:
        피드 항목 목록.
    """
    feeds: list[dict[str, Any]] = json.loads(path.read_text("utf-8"))
    return feeds


def known_names(products: list[dict[str, Any]], aliases: Aliases) -> set[str]:
    """요약 검사에 쓸 제조사 · 제품 이름 낱말(2자 이상)."""
    names: set[str] = set()
    topic_words = {normalize(word) for word in aliases["topic"]}
    for product in products:
        for field in ("name_ko", "name_en", "maker"):
            for word in re.split(r"[\s/()×·,]+", str(product.get(field, ""))):
                if len(word) >= 2:
                    names.add(word)
    for rule in aliases["products"].values():
        for group in rule["groups"]:
            for word in group:
                if len(word) >= 2:
                    names.add(word)
    return {name for name in names if normalize(name) not in topic_words}


def _feed_rows(
    xml: bytes, outlet: str, aliases: Aliases, today: str
) -> list[tuple[dict[str, Any], str]]:
    """피드 본문 → (뉴스 줄, 설명) 목록. 관련 없는 항목은 뺀다."""
    found: list[tuple[dict[str, Any], str]] = []
    for item in parse_feed(xml):
        row = to_news(
            {"title": item["title"], "originallink": item["link"], "pubDate": item["pub_date"]},
            aliases,
            today,
        )
        if row is None:
            continue
        row["publisher"] = outlet
        row["origin"] = "rss"
        found.append((row, item["description"]))
    return found


def _cached_descriptions(raw_root: Path, aliases: Aliases) -> dict[str, str]:
    """원본 캐시 전체(날짜별 폴더)에서 기사 id → 설명을 모은다. 저장은 하지 않는다."""
    found: dict[str, str] = {}
    if not raw_root.is_dir():
        return found
    for path in sorted(raw_root.glob("*/*.xml")):
        try:
            entries = _feed_rows(path.read_bytes(), "", aliases, "9999-12-31")
        except (OSError, FeedError):
            continue
        for row, description in entries:
            found.setdefault(str(row["id"]), description)
    return found


def retag(rows: list[dict[str, Any]], aliases: Aliases) -> None:
    """기존 줄을 포함해 모든 줄의 제품 태그를 제목 기준으로 다시 단다.

    Args:
        rows: 뉴스 줄 목록(제자리에서 바꾼다).
        aliases: 별칭 자료.
    """
    # 규칙이 바뀌면 이미 실린 줄도 다시 거른다(사진 캡션 · 특징주)
    rows[:] = [
        row
        for row in rows
        if not str(row["title"]).startswith(PHOTO_PREFIXES) and "특징주" not in str(row["title"])
    ]
    for row in rows:
        row["product_ids"] = match_products(str(row["title"]), aliases, loose=True)


def recheck_summaries(
    rows: list[dict[str, Any]], descriptions: Mapping[str, str], known: Collection[str]
) -> list[str]:
    """이미 있는 요약을 다시 검사해 통과 못 하면 지운다(summary None · source none).

    Args:
        rows: 뉴스 줄 목록(제자리에서 바꾼다).
        descriptions: 기사 id → 설명(원본 캐시에서 찾은 것. 없으면 빈 문자열).
        known: 제조사 · 제품 · 회사 이름 낱말.

    Returns:
        지운 줄마다 「id: 사유」 문구.
    """
    removed: list[str] = []
    for row in rows:
        summary = row.get("summary")
        if not isinstance(summary, str):
            continue
        reasons = check_summary(
            summary,
            str(row.get("title", "")),
            descriptions.get(str(row["id"]), ""),
            known,
        )
        if reasons:
            row["summary"] = None
            row["summary_source"] = "none"
            removed.append(f"{row['id']}: {', '.join(reasons)}")
    return removed


def build(
    *,
    data_dir: Path,
    today: str,
    raw_dir: Path,
    feeds: list[dict[str, Any]],
    fetch: Fetch | None,
    news_path: Path,
    backends: list[Backend],
    max_summaries: int,
    sleep: Callable[[float], None] = time.sleep,
    out: Callable[[str], None] = print,
) -> int:
    """RSS 읽기 · 거르기 · 합치기 · 요약 · 검사 · 저장을 한 번 돌린다.

    Args:
        data_dir: `data` 폴더(별칭 · 제품 파일).
        today: 기준일(YYYY-MM-DD).
        raw_dir: 이 날짜의 피드 원본 폴더.
        feeds: 피드 목록(`sources/news_feeds.json`).
        fetch: 주소 → 바이트 함수. None 이면 저장된 원본만 쓴다.
        news_path: 저장할 `news.json` 경로.
        backends: 요약 백엔드 목록(순서대로 시도).
        max_summaries: 이번 실행에서 요약할 최대 줄 수.
        sleep: 피드 사이 대기 함수(테스트에서는 가짜).
        out: 출력 함수.

    Returns:
        종료 코드(0 성공, 1 실패 — 이때 news.json 은 건드리지 않는다).
    """
    aliases = load_aliases(data_dir / "product_aliases.json")
    products: list[dict[str, Any]] = json.loads((data_dir / "products.json").read_text("utf-8"))
    new_rows: dict[str, dict[str, Any]] = {}
    summary_outlets = {str(feed["outlet"]) for feed in feeds if feed.get("summary_allowed")}
    ok_feeds = 0
    relevant = 0
    for feed in feeds:
        feed_id = str(feed["id"])
        try:
            xml = load_feed(feed_id, str(feed["feed_url"]), raw_dir, fetch, sleep)
        except FeedError as exc:
            out(f"피드 실패: {feed_id} — {exc}")
            continue
        ok_feeds += 1
        entries = _feed_rows(xml, str(feed["outlet"]), aliases, today)
        relevant += len(entries)
        out(f"피드 {feed_id}: 관련 {len(entries)}건")
        for row, _ in entries:
            new_rows.setdefault(str(row["id"]), row)
    if ok_feeds == 0:
        out("모든 피드 실패 — news.json 은 그대로 둔다")
        return 1
    out(f"관련성 통과 {relevant}건 · 중복 제거 뒤 {len(new_rows)}건")

    existing: list[dict[str, Any]] = []
    if news_path.exists():
        existing = [
            row for row in json.loads(news_path.read_text("utf-8")) if row.get("origin") == "rss"
        ]
    existing_ids = {str(row["id"]) for row in existing}
    merged = merge_news(existing, list(new_rows.values()), today)
    retag(merged, aliases)
    added = sum(1 for row in merged if str(row["id"]) not in existing_ids)
    names = known_names(products, aliases)
    descriptions = _cached_descriptions(raw_dir.parent, aliases)
    removed = recheck_summaries(merged, descriptions, names)
    if removed:
        out(f"재검사로 지운 요약 {len(removed)}건")
        for line in removed[:5]:
            out("  " + line[:160])

    if backends and max_summaries > 0:
        candidates = [
            row
            for row in merged
            if row["summary"] is None and row["publisher"] in summary_outlets
        ][:max_summaries]
        inputs = [
            {"id": row["id"], "title": row["title"], "description": descriptions.get(row["id"], "")}
            for row in candidates
        ]
        log: list[str] = []
        results = summarize(inputs, backends, known_names=names, log=log)
        for row in candidates:
            if row["id"] in results:
                row["summary"], row["summary_source"] = results[row["id"]]
        reasons = Counter(line.split(":")[0] for line in log)
        out("요약 실패 기록: " + (" · ".join(f"{k} {v}" for k, v in reasons.items()) or "없음"))
        for line in log[:5]:
            out("  " + line[:160])

    errors = check_news(merged, products)
    if errors:
        for line in errors[:20]:
            out("검사 실패: " + line)
        return 1

    news_path.parent.mkdir(parents=True, exist_ok=True)
    news_path.write_text(json.dumps(merged, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    sources = Counter(str(row["summary_source"]) for row in merged)
    out(
        f"news {len(merged)}줄 · 새 {added} · 요약 gemini {sources['gemini']} · "
        f"haiku {sources['haiku']} · 없음 {sources['none']}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI 진입점.

    Args:
        argv: 인자 목록(없으면 sys.argv).

    Returns:
        종료 코드.
    """
    parser = argparse.ArgumentParser(description="AI 안경 뉴스 수집 (언론사 RSS)")
    parser.add_argument("--data", default="data", help="data 폴더")
    parser.add_argument("--no-summary", action="store_true", help="요약 하지 않는다")
    parser.add_argument("--max-summaries", type=int, default=40, help="요약할 최대 줄 수")
    parser.add_argument("--today", default=None, help="기준일 YYYY-MM-DD (기본: 오늘 KST)")
    parser.add_argument(
        "--offline", metavar="CACHE_DIR", default=None, help="RSS 캐시 폴더(날짜별)만 읽는다"
    )
    args = parser.parse_args(argv)

    today = args.today or datetime.datetime.now(KST).date().isoformat()
    data_dir = Path(args.data)
    if not data_dir.is_absolute():
        data_dir = ROOT / data_dir
    cache_root = Path(args.offline) if args.offline else RAW_ROOT
    fetch: Fetch | None = None if args.offline else fetch_feed
    backends: list[Backend] = []
    if not args.no_summary:
        backends.append(("gemini", gemini_backend()))
        env = load_env(ROOT / ".env")
        if env.get("ANTHROPIC_API_KEY"):
            backends.append(("haiku", haiku_backend(env["ANTHROPIC_API_KEY"])))
    return build(
        data_dir=data_dir,
        today=today,
        raw_dir=cache_root / today,
        feeds=load_feeds(FEEDS_PATH),
        fetch=fetch,
        news_path=data_dir / "news.json",
        backends=backends,
        max_summaries=args.max_summaries,
        out=lambda line: print(line, file=sys.stdout),
    )


if __name__ == "__main__":
    raise SystemExit(main())
