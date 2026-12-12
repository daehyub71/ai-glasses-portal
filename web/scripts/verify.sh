#!/usr/bin/env bash
# 웹 검증 요약: 자료 준비 → lint → typecheck → test → build 를 돌리고 단계별 한 줄로 요약한다.
# 단계 출력 전문은 .verify/ 아래 로그 파일에 남긴다. 하나라도 실패하면 종료 코드 1.
set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 1
LOG_DIR="$ROOT/.verify"
mkdir -p "$LOG_DIR"

failed=0
run_step() {
  local name="$1"
  shift
  local log="$LOG_DIR/$name.log"
  if "$@" >"$log" 2>&1; then
    echo "OK $name"
  else
    echo "FAIL $name (로그: $log)"
    failed=1
  fi
}

# 자료 복사본(src/data)이 있어야 타입 · 테스트 · 빌드가 돈다 — 먼저 만든다.
run_step prepare npm run prepare-data
run_step lint npm run lint
run_step typecheck npm run typecheck
run_step test npm test
run_step build npm run build:next

exit "$failed"
