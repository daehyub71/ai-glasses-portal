#!/usr/bin/env bash
# 검증 스크립트: ruff → mypy → pytest (web 단계는 web/ 가 생기면 활성화).
# 단계마다 PASS/FAIL/SKIP 한 줄만 출력하고, 자세한 출력은 .verify/<단계>.log 에 남긴다.
set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 1

# 가상환경을 켠다 (없으면 바로 실패)
if [ ! -f "$ROOT/venv/bin/activate" ]; then
    echo "FAIL setup (venv 없음: python3.13 -m venv venv)"
    exit 1
fi
# shellcheck disable=SC1091
source "$ROOT/venv/bin/activate"

LOG_DIR="$ROOT/.verify"
mkdir -p "$LOG_DIR"

FAILED=()

# run_step <단계> <명령...> : 성공하면 PASS, 실패하면 FAIL 을 찍고 로그를 남긴다.
run_step() {
    local name="$1"
    shift
    if "$@" >"$LOG_DIR/$name.log" 2>&1; then
        echo "PASS $name"
    else
        echo "FAIL $name"
        FAILED+=("$name")
    fi
}

# 1. 린트
run_step ruff ruff check .

# 2. 타입 체크 (대상은 pyproject.toml 의 mypy files=pipeline)
run_step mypy mypy

# 3. 테스트
run_step pytest pytest -q

# 3-1. 자료 검사 (data/products.json 이 있을 때만)
if [ -f "$ROOT/data/products.json" ]; then
    run_step data python -m pipeline.checks data
else
    echo "SKIP data (아직 없음)"
fi

# 3-2. 매장 좌표 기계 검사 (범위 · 같은 주소 좌표 같음 · 좌표 없음 상한 — 저장소 안 자료만 쓴다)
if [ -f "$ROOT/data/stores.json" ]; then
    run_step geo python scripts/check_store_geo.py --max-missing 3
else
    echo "SKIP geo (data/stores.json 없음)"
fi

# 4. 웹 (web/ 가 있을 때만 — 자료 준비 · lint · 타입 · 테스트 · 빌드)
if [ -d "$ROOT/web" ]; then
    run_step web bash web/scripts/verify.sh
else
    echo "SKIP web (아직 없음)"
fi

if [ "${#FAILED[@]}" -eq 0 ]; then
    echo "ALL PASS"
    exit 0
fi
echo "FAILED: ${FAILED[*]}"
exit 1
