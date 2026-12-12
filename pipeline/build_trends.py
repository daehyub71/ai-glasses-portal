"""검색어 트렌드 수집 CLI — NAVER API HUB 호출 → 척도 맞추기 → `data/trends.json`.

사용: `venv/bin/python -m pipeline.build_trends [--weeks 52] [--date YYYY-MM-DD]`.
키는 프로젝트 `.env` 의 `NAVER_HUB_CLIENT_ID` · `NAVER_HUB_CLIENT_SECRET`. 키가 없으면 종료 코드 2.
원본 응답은 저장소 밖 `~/.cache/ai-glasses-portal/raw/naver_trend/<날짜>/batch_<n>_<hash8>.json` 에
남긴다. `hash8` 은 그 묶음의 요청 바디(기간 · 단위 · 검색어 그룹)의 해시라서, 같은 날이라도 검색어 ·
기간을 바꾸면 새로 부른다. 응답은 JSON 객체이고 `results` 가 비어 있지 않을 때만 캐시에 쓴다.
캐시 파일이 깨졌으면 다시 부르지 않고 파일 경로를 알리며 종료 코드 1.
호출이 실패하면 `trends.json` 을 건드리지 않고 종료 코드 1.
`trends.json` 은 임시 파일로 쓴 뒤 교체한다.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, Final, TypeGuard

from pipeline.env import load_env
from pipeline.hub_api import HubApiError, search_trend
from pipeline.naver_api import Opener
from pipeline.news import KST
from pipeline.trends import (
    ANCHOR_ID,
    check_trends,
    make_batches,
    merge_batches,
    to_trends,
)

ROOT: Final[Path] = Path(__file__).resolve().parents[1]
RAW_ROOT: Final[Path] = Path.home() / ".cache" / "ai-glasses-portal" / "raw" / "naver_trend"
PAUSE_S: Final[float] = 1.0
DEFAULT_WEEKS: Final[int] = 52
TIME_UNIT: Final[str] = "week"
KEY_ID: Final[str] = "NAVER_HUB_CLIENT_ID"
KEY_SECRET: Final[str] = "NAVER_HUB_CLIENT_SECRET"


def cache_name(number: int, body: dict[str, Any]) -> str:
    """묶음의 캐시 파일 이름을 정한다. 요청 바디가 같을 때만 같은 이름이 된다.

    Args:
        number: 묶음 번호(1부터).
        body: 요청 바디(startDate · endDate · timeUnit · keywordGroups).

    Returns:
        `batch_<n>_<hash8>.json`. hash8 은 바디를 `sort_keys` JSON 으로 만든 것의 sha256 앞 8자.
    """
    text = json.dumps(body, sort_keys=True, ensure_ascii=False)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]
    return f"batch_{number}_{digest}.json"


def _is_valid_response(payload: object) -> TypeGuard[dict[str, Any]]:
    """응답이 JSON 객체이고 `results` 가 비어 있지 않은 목록인지 본다.

    Args:
        payload: 응답 또는 캐시에서 읽은 값.

    Returns:
        조건을 만족하면 True.
    """
    if not isinstance(payload, dict):
        return False
    results = payload.get("results")
    return isinstance(results, list) and len(results) > 0


def _write_atomic(path: Path, text: str) -> None:
    """임시 파일에 쓴 뒤 `os.replace` 로 바꿔 넣는다(중간에 끊겨도 원본이 남는다).

    Args:
        path: 결과 파일 경로.
        text: 쓸 내용.
    """
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _resolve_env(env: dict[str, str] | None) -> dict[str, str]:
    """키 값을 모은다. 인자가 있으면 그것을 쓰고, 없으면 `.env` 와 환경 변수에서 읽는다.

    Args:
        env: 테스트용 키 값 사전. None 이면 실제 환경을 읽는다.

    Returns:
        키 ID · 시크릿이 들어 있을 수 있는 사전(값은 출력하지 않는다).
    """
    if env is not None:
        return env
    values: dict[str, str] = {}
    env_file = ROOT / ".env"
    if env_file.is_file():
        values.update(load_env(env_file))
    values.update({k: v for k, v in os.environ.items() if k in (KEY_ID, KEY_SECRET)})
    return values


def main(
    argv: list[str] | None = None,
    *,
    env: dict[str, str] | None = None,
    opener: Opener | None = None,
    sleep: Callable[[float], None] = time.sleep,
    raw_root: Path = RAW_ROOT,
    data_dir: Path = ROOT / "data",
) -> int:
    """CLI 진입점.

    Args:
        argv: 인자 목록(없으면 sys.argv).
        env: 키 값 사전(테스트용). None 이면 `.env` 와 환경 변수를 읽는다.
        opener: 요청 함수(테스트용 가짜). None 이면 실제 네트워크를 쓴다.
        sleep: 호출 사이 대기 함수(테스트에서는 가짜).
        raw_root: 원본 응답 캐시 루트(테스트에서는 임시 폴더).
        data_dir: 자료 폴더(`trend_queries.json` · `products.json` · `trends.json`).

    Returns:
        종료 코드(0 성공, 1 호출 · 검사 실패 — 파일 그대로, 2 키 없음).
    """
    parser = argparse.ArgumentParser(description="AI 안경 검색어 트렌드 수집")
    parser.add_argument("--weeks", type=int, default=DEFAULT_WEEKS, help="기간(주)")
    parser.add_argument("--date", default=None, help="기준일 YYYY-MM-DD (기본: 오늘 KST)")
    args = parser.parse_args(argv)

    keys = _resolve_env(env)
    client_id = keys.get(KEY_ID, "")
    client_secret = keys.get(KEY_SECRET, "")
    if not client_id or not client_secret:
        print(
            "NAVER API HUB 키가 없다 (.env 의 NAVER_HUB_CLIENT_ID · NAVER_HUB_CLIENT_SECRET)",
            file=sys.stderr,
        )
        return 2

    today = args.date or datetime.datetime.now(KST).date().isoformat()
    end_date = datetime.date.fromisoformat(today)
    start = (end_date - datetime.timedelta(days=7 * args.weeks - 1)).isoformat()
    end = end_date.isoformat()

    queries: dict[str, Any] = json.loads((data_dir / "trend_queries.json").read_text("utf-8"))
    products: list[dict[str, Any]] = json.loads((data_dir / "products.json").read_text("utf-8"))
    product_ids = {str(p.get("id")) for p in products}
    batches = make_batches(queries)

    raw_dir = raw_root / today
    raw_dir.mkdir(parents=True, exist_ok=True)
    responses: list[dict[str, Any]] = []
    called = False
    for number, batch in enumerate(batches, start=1):
        body: dict[str, Any] = {
            "startDate": start,
            "endDate": end,
            "timeUnit": TIME_UNIT,
            "keywordGroups": batch,
        }
        path = raw_dir / cache_name(number, body)
        if path.is_file():
            try:
                cached: object = json.loads(path.read_text("utf-8"))
            except (OSError, ValueError):
                cached = None
            if not _is_valid_response(cached):
                print(
                    f"캐시 파일이 깨졌다: {path} — 다시 부르지 않는다. "
                    "이 파일을 지우고 다시 실행하라",
                    file=sys.stderr,
                )
                return 1
            responses.append(cached)
            continue
        if called:
            sleep(PAUSE_S)
        called = True
        try:
            payload = search_trend(client_id, client_secret, start, end, batch, opener=opener)
        except HubApiError as exc:
            print(
                f"NAVER API HUB 호출 실패: HTTP {exc.status} "
                f"(묶음 {number}) — trends.json 은 그대로 둔다",
                file=sys.stderr,
            )
            return 1
        except (json.JSONDecodeError, UnicodeDecodeError):
            print(
                f"NAVER API HUB 응답이 JSON 이 아니다 (묶음 {number}) — trends.json 은 그대로 둔다",
                file=sys.stderr,
            )
            return 1
        if not _is_valid_response(payload):
            print(
                f"NAVER API HUB 응답 모양 오류 (묶음 {number}: results 가 비었거나 객체가 아님) "
                "— 캐시에 쓰지 않고 trends.json 은 그대로 둔다",
                file=sys.stderr,
            )
            return 1
        _write_atomic(path, json.dumps(payload, ensure_ascii=False))
        responses.append(payload)

    try:
        merged = merge_batches(responses, ANCHOR_ID)
    except ValueError as exc:
        print(f"척도 맞추기 실패: {exc} — trends.json 은 그대로 둔다", file=sys.stderr)
        return 1

    obj = to_trends(merged, queries, end, today)
    errors = check_trends(obj, product_ids)
    if errors:
        for line in errors[:20]:
            print("검사 실패: " + line, file=sys.stderr)
        return 1

    out_path = data_dir / "trends.json"
    _write_atomic(out_path, json.dumps(obj, ensure_ascii=False, indent=1) + "\n")
    print(f"trends {len(obj['series'])} 계열 · 묶음 {len(batches)} · {start} ~ {end}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
