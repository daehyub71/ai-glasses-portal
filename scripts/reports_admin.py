"""제보 관리 — 목록 · 숨기기 · 확인 · 매장 후보 만들기 (M7, F8).

실행: `venv/bin/python scripts/reports_admin.py list | hide <id> | confirm <id> | promote <id>`
바뀐 줄이 0 이면(이미 확인됐거나 숨긴 줄) 안내 뒤 종료 코드 1 — 후보 파일은 쓰지 않는다.

D1 은 `npx wrangler d1 execute ... --remote --json --command <SQL>` 로만 부른다.
`subprocess.run` 에 리스트 인자를 넘기고 shell 은 쓰지 않는다. 실행기는 주입할 수 있다.
`promote` 는 체험 · 구매 제보를 확인 처리한 뒤 매장 후보를 저장소 밖에 쓴다
(`~/.cache/ai-glasses-portal/reports/promote_<id>.json`) — 좌표는 주소 DB 로 손으로 붙인다.
"""

import argparse
import datetime
import json
import pathlib
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from typing import Final
from zoneinfo import ZoneInfo

ROOT: Final[pathlib.Path] = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.reports import build_sql, to_store_candidate  # noqa: E402

WEB_DIR: Final[pathlib.Path] = ROOT / "web"
DB_NAME: Final[str] = "ai-glasses-portal-reports"
CACHE_DIR: Final[pathlib.Path] = pathlib.Path.home() / ".cache" / "ai-glasses-portal" / "reports"
KST: Final[ZoneInfo] = ZoneInfo("Asia/Seoul")

Runner = Callable[[list[str], pathlib.Path], subprocess.CompletedProcess[str]]


def subprocess_runner(args: list[str], cwd: pathlib.Path) -> subprocess.CompletedProcess[str]:
    """리스트 인자로 명령을 실행한다(shell 없음).

    Args:
        args: 실행할 명령과 인자.
        cwd: 작업 디렉토리(web/).

    Returns:
        실행 결과.
    """
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=False)


def _run_first(sql: str, runner: Runner) -> dict[str, object]:
    """D1 원격에 SQL 한 문장을 보내고 첫 결과 묶음(dict)을 받는다.

    Raises:
        RuntimeError: wrangler 가 실패하거나 출력이 예상 모양이 아닐 때.
    """
    args = ["npx", "wrangler", "d1", "execute", DB_NAME, "--remote", "--json", "--command", sql]
    proc = runner(args, WEB_DIR)
    if proc.returncode != 0:
        raise RuntimeError(f"wrangler 실패(종료 {proc.returncode}): {proc.stderr.strip()[:300]}")
    data: object = json.loads(proc.stdout)
    if isinstance(data, list) and not data:
        return {}
    first = data[0] if isinstance(data, list) and data else data
    if not isinstance(first, dict):
        raise RuntimeError("wrangler 출력 모양이 예상과 다르다")
    return first


def run_sql(sql: str, runner: Runner = subprocess_runner) -> list[dict[str, object]]:
    """D1 원격에 SQL 한 문장을 보내고 결과 줄을 받는다.

    Args:
        sql: `build_sql` 이 만든 문장.
        runner: 명령 실행기(테스트에서 바꾼다).

    Returns:
        결과 줄 목록.

    Raises:
        RuntimeError: wrangler 가 실패하거나 출력이 예상 모양이 아닐 때.
    """
    rows = _run_first(sql, runner).get("results", [])
    return [dict(r) for r in rows] if isinstance(rows, list) else []


def run_write(sql: str, runner: Runner = subprocess_runner) -> int:
    """쓰기 문장을 보내고 바뀐 줄 수를 받는다(0 이면 조건에 맞는 줄이 없었다).

    Args:
        sql: `build_sql` 이 만든 UPDATE 문장.
        runner: 명령 실행기(테스트에서 바꾼다).

    Returns:
        바뀐 줄 수.

    Raises:
        RuntimeError: wrangler 가 실패하거나 출력에 바뀐 줄 수가 없을 때.
    """
    meta = _run_first(sql, runner).get("meta")
    changes = meta.get("changes") if isinstance(meta, dict) else None
    if not isinstance(changes, int) or isinstance(changes, bool):
        raise RuntimeError("wrangler 출력에 바뀐 줄 수가 없다")
    return changes


def _print_rows(rows: Sequence[Mapping[str, object]]) -> None:
    """목록을 한 줄씩 보인다(출처 표시 없는 사람용 요약)."""
    for row in rows:
        print(
            f"{row.get('id')}\t{row.get('visited_on')}\t{row.get('action')}\t"
            f"{row.get('status')}\t{row.get('store_name')}\t{row.get('address')}"
        )


def promote(
    report_id: int,
    runner: Runner,
    today: str,
    cache_dir: pathlib.Path,
) -> pathlib.Path:
    """제보를 확인 처리하고 매장 후보 JSON 을 저장소 밖에 쓴다.

    후보를 먼저 만들어 검사한다(체험 · 구매가 아니면 확인 처리도 하지 않는다).

    Returns:
        쓴 파일 경로.

    Raises:
        RuntimeError: 제보가 없을 때.
        ValueError: 후보로 만들 수 없는 제보일 때.
    """
    rows = run_sql(build_sql("get", report_id), runner)
    if not rows:
        raise RuntimeError(f"제보 {report_id} 를 찾지 못했다")
    candidate = to_store_candidate(rows[0], today)
    if run_write(build_sql("promote", report_id), runner) == 0:
        raise RuntimeError(
            f"제보 {report_id} 는 확인 전 상태가 아니라 바뀌지 않았다(이미 확인됐거나 숨김). "
            "후보 파일은 쓰지 않았다."
        )
    cache_dir.mkdir(parents=True, exist_ok=True)
    out = cache_dir / f"promote_{report_id}.json"
    out.write_text(json.dumps(candidate, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def main(
    argv: Sequence[str] | None = None,
    runner: Runner = subprocess_runner,
    today: str | None = None,
    cache_dir: pathlib.Path = CACHE_DIR,
) -> int:
    """명령줄 진입점.

    Args:
        argv: 인자(없으면 sys.argv).
        runner: 명령 실행기(테스트 주입용).
        today: 확인 날짜(없으면 KST 오늘).
        cache_dir: 후보를 쓸 저장소 밖 폴더.

    Returns:
        성공 0, 실패 1.
    """
    parser = argparse.ArgumentParser(description="제보 관리")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="최근 제보 100건")
    for name in ("hide", "confirm", "promote"):
        cmd = sub.add_parser(name, help=f"제보 {name}")
        cmd.add_argument("id", type=int)
    args = parser.parse_args(argv)
    day = today or datetime.datetime.now(KST).date().isoformat()
    try:
        if args.command == "list":
            _print_rows(run_sql(build_sql("list"), runner))
        elif args.command == "promote":
            out = promote(args.id, runner, day, cache_dir)
            print(f"매장 후보 저장: {out}")
            print("좌표는 공공 주소 DB 로 손으로 붙인 뒤 stores 자료에 넣는다(근거 URL 도 채운다).")
        elif args.command == "confirm":
            if run_write(build_sql("confirm", args.id), runner) == 0:
                print(
                    f"실패: 제보 {args.id} 는 확인 전 상태가 아니라 바뀌지 않았다",
                    file=sys.stderr,
                )
                return 1
            print(f"confirm 완료: 제보 {args.id}")
        else:
            run_sql(build_sql(args.command, args.id), runner)
            print(f"{args.command} 완료: 제보 {args.id}")
    except (RuntimeError, ValueError) as err:
        print(f"실패: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
