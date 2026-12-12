"""유튜브 검색 질의를 브라우저로 모아 data/videos.json 을 만든다.

사용: python -m pipeline.build_videos [--data data] [--today YYYY-MM-DD]
      [--limit-queries N] [--offline]
원본 화면 결과는 저장소 밖 ~/.cache/ai-glasses-portal/raw/youtube/<날짜>/ 에 둔다.
"""

import argparse
import hashlib
import json
import sys
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

from pipeline import ego_youtube
from pipeline.ego_youtube import EgoError
from pipeline.match import Aliases, load_aliases
from pipeline.videos import VIDEO_KINDS, Video, merge_videos, to_video, video_id

QUERY_GAP_SECONDS = 8
DEFAULT_RAW_ROOT = Path.home() / ".cache" / "ai-glasses-portal" / "raw" / "youtube"
ROOT = Path(__file__).resolve().parents[1]

SearchFn = Callable[[str, Path], None]
SleepFn = Callable[[float], None]


def query_hash(query: str) -> str:
    """질의 문자열의 짧은 해시(원본 파일 이름용).

    Args:
        query: 검색어.

    Returns:
        해시 앞 12자리.
    """
    return hashlib.sha1(query.encode("utf-8")).hexdigest()[:12]


def raw_path(raw_root: Path, today: date, query: str) -> Path:
    """질의의 원본 결과 파일 경로.

    Args:
        raw_root: 원본 루트 디렉토리.
        today: 기준 날짜.
        query: 검색어.

    Returns:
        `raw_root/<날짜>/<해시>.json`.
    """
    return raw_root / today.isoformat() / f"{query_hash(query)}.json"


def load_queries(path: Path) -> list[str]:
    """검색어 목록(JSON 문자열 배열)을 읽는다.

    Args:
        path: `data/video_queries.json`.

    Returns:
        검색어 목록.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    return [str(q) for q in data]


def videos_from_raw(raw: dict[str, Any], query: str, aliases: Aliases, today: date) -> list[Video]:
    """원본 결과 한 질의를 영상 목록으로 바꾼다(관련성 통과분만).

    쇼츠는 같은 id 가 여러 번 나오므로 제목이 가장 긴 것 하나로 모은다.
    영상 목록에 이미 있는 id 의 쇼츠 항목은 건너뛴다.

    Args:
        raw: `vids` · `shorts` 가 든 원본.
        query: 이 결과를 낸 검색어.
        aliases: 별칭 자료.
        today: 기준 날짜.

    Returns:
        영상 목록(queries 칸에 검색어 하나가 들어 있다).
    """
    out: list[Video] = []
    long_ids: set[str] = set()
    for item in raw.get("vids") or []:
        if not isinstance(item, dict):
            continue
        video = to_video(item, False, aliases, today)
        if video is None:
            continue
        video["queries"] = [query]
        out.append(video)
        long_ids.add(video["id"])

    best_titles: dict[str, str] = {}
    for pair in raw.get("shorts") or []:
        if not isinstance(pair, list) or not pair:
            continue
        href = str(pair[0])
        title = str(pair[1]) if len(pair) > 1 and pair[1] is not None else ""
        vid = video_id(href)
        if vid is None or vid in long_ids:
            continue
        if len(title) > len(best_titles.get(vid, "")):
            best_titles[vid] = title
    for vid, title in best_titles.items():
        video = to_video({"href": f"/shorts/{vid}", "title": title}, True, aliases, today)
        if video is None:
            continue
        video["queries"] = [query]
        out.append(video)
    return out


def _load_existing(path: Path) -> list[Video]:
    """이미 있는 videos.json 을 읽는다. 없으면 빈 목록."""
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, list) else []


def _summary(videos: list[Video], new_count: int) -> str:
    """마지막 줄 요약: 편 수 · 새 · 쇼츠 · 제품 대응 · 종류별."""
    shorts = sum(1 for v in videos if v["is_short"])
    with_product = sum(1 for v in videos if v["product_ids"])
    kinds = " · ".join(f"{k} {sum(1 for v in videos if v['kind'] == k)}" for k in VIDEO_KINDS)
    return (
        f"videos {len(videos)}편 · 새 {new_count} · 쇼츠 {shorts} · "
        f"제품 대응 {with_product} · 종류별 {kinds}"
    )


def run(
    data_dir: Path,
    raw_root: Path,
    today: date,
    limit: int | None,
    offline: bool,
    search_fn: SearchFn | None = None,
    sleep_fn: SleepFn = time.sleep,
) -> int:
    """질의를 모아 videos.json 을 갱신한다.

    같은 날 원본 파일이 있으면 브라우저를 열지 않는다. 라이브 호출은 질의 사이 8초를 쉰다.
    한 질의가 실패하면 그 질의만 건너뛴다. 전부 실패하면 기존 파일을 두고 1을 돌려준다.

    Args:
        data_dir: `data/` 디렉토리(`video_queries.json` 입력, `videos.json` 출력).
        raw_root: 원본 루트 디렉토리.
        today: 기준 날짜.
        limit: 앞에서 몇 개 질의만 쓸지(None 이면 전부).
        offline: True 면 캐시만 읽는다.
        search_fn: 검색 함수(테스트용). 없으면 ego_youtube.search.
        sleep_fn: 쉼 함수(테스트용).

    Returns:
        종료 코드. 0 성공, 1 전부 실패 또는 질의 없음.
    """
    search: SearchFn = search_fn or ego_youtube.search
    aliases = load_aliases(data_dir / "product_aliases.json")
    queries = load_queries(data_dir / "video_queries.json")
    if limit is not None:
        queries = queries[:limit]
    if not queries:
        print("질의가 없다(data/video_queries.json)")
        return 1

    collected: list[Video] = []
    succeeded = 0
    opened = False
    for query in queries:
        path = raw_path(raw_root, today, query)
        if not path.exists():
            if offline:
                print(f"[건너뜀] {query} — 캐시 없음(--offline)")
                continue
            if opened:
                sleep_fn(QUERY_GAP_SECONDS)
            opened = True
            try:
                search(query, path)
            except EgoError as exc:
                print(f"[실패] {query} — {exc}")
                continue
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"[실패] {query} — 캐시 읽기 실패: {exc}")
            continue
        found = videos_from_raw(raw, query, aliases, today)
        collected.extend(found)
        succeeded += 1
        print(f"[성공] {query} — 관련 {len(found)}편")

    if succeeded == 0:
        print("모든 질의가 실패했다. data/videos.json 은 그대로 둔다.")
        return 1

    out_path = data_dir / "videos.json"
    existing = _load_existing(out_path)
    old_ids = {v["id"] for v in existing}
    merged = merge_videos(existing, collected)
    new_count = sum(1 for v in merged if v["id"] not in old_ids)
    out_path.write_text(json.dumps(merged, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(_summary(merged, new_count))
    return 0


def main(argv: list[str] | None = None, raw_root: Path | None = None) -> int:
    """CLI 진입점.

    Args:
        argv: 인자 목록(None 이면 sys.argv).
        raw_root: 원본 루트(테스트용). 없으면 캐시 기본 경로.

    Returns:
        종료 코드.
    """
    parser = argparse.ArgumentParser(description="유튜브 AI 안경 영상 수집")
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--today", type=date.fromisoformat, default=date.today())
    parser.add_argument("--limit-queries", type=int, default=None)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args(argv)
    return run(
        args.data,
        raw_root or DEFAULT_RAW_ROOT,
        args.today,
        args.limit_queries,
        args.offline,
    )


if __name__ == "__main__":
    sys.exit(main())
