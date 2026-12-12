#!/bin/bash
# 주간 자동 갱신 (launchd 토요일 11:00). 토요일이 아니면 건너뛴다(UPDATE_FORCE=1 이면 실행). 순서:
#   잠금 → 요일 확인 → main·작업 트리 확인 → pull → 단계 실행(videos · trends · leads · stores)
#   → verify.sh → data/ 커밋 → 푸시 → 실패 알림.
# 실패 단계가 있으면 종료 코드 1. 검증이 실패하면 data/ 를 직전 상태로 되돌리고 종료 1.
# 환경변수:
#   UPDATE_NOW=YYYY-MM-DD  기준 날짜 (기본 KST 오늘, 시험용)
#   UPDATE_FORCE=1         요일 확인을 무시한다
#   UPDATE_TEST=1          시험 모드 — 이때만 STEP_CMD_<이름> · VERIFY_CMD · NOTIFY_CMD 를 받는다. 아니면 무시한다.
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$HOME/.local/bin:${PATH:-}"
# nvm 의 가장 높은 node 판을 앞에 붙인다 (없으면 넘어간다)
NODE_BIN="$(ls -d "$HOME"/.nvm/versions/node/*/bin 2>/dev/null | sort -V | tail -1 || true)"
if [ -n "$NODE_BIN" ]; then export PATH="$NODE_BIN:$PATH"; fi

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
mkdir -p logs
PY="$ROOT/venv/bin/python"

if [ -n "${UPDATE_NOW:-}" ]; then
  TODAY="$UPDATE_NOW"
else
  TODAY="$(TZ=Asia/Seoul date +%Y-%m-%d)"
fi
LOG="$ROOT/logs/weekly-$TODAY.log"
log() { printf '%s %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*" | tee -a "$LOG"; }

# 알림: 맥 알림 + 메일(mail.env 가 있을 때만). 시험 모드에서는 NOTIFY_CMD 로 바꾼다.
# 제목·본문은 인자로 넘기고, 비밀값은 셸 변수에 두지 않는다.
notify() {
  local title="$1" body="$2"
  if [ "${UPDATE_TEST:-0}" = "1" ] && [ -n "${NOTIFY_CMD:-}" ]; then
    bash -c "$NOTIFY_CMD" _ "$title" "$body" >> "$LOG" 2>&1 || log "알림(시험) 실패"
    return 0
  fi
  "$PY" -c '
import sys
from pathlib import Path
from watch.notify import load_mail_env, mac_notify, send_mail
title, body = sys.argv[1], sys.argv[2]
mac_notify(title, body)
send_mail(title, body, load_mail_env(Path.home() / ".cache/ai-glasses-portal/private/mail.env"))
' "$title" "$body" >> "$LOG" 2>&1 || log "알림 실패 (로그만 남긴다)"
}


# 잠금: mkdir 은 원자적이다. 안에 pid 와 시작 시각(epoch)을 적는다.
# 살아 있는 pid 이고 6시간 안이면 건너뛴다. 아니면 오래된 잠금으로 보고 지운다.
LOCK_DIR="$ROOT/.weekly.lock"
LOCK_MAX_AGE=21600
cleanup() { rm -rf -- "$LOCK_DIR"; }
if ! mkdir "$LOCK_DIR" 2>/dev/null; then
  LOCK_PID="$(cat "$LOCK_DIR/pid" 2>/dev/null || true)"
  LOCK_START="$(cat "$LOCK_DIR/started" 2>/dev/null || echo 0)"
  NOW_EPOCH="$(date +%s)"
  ALIVE=0
  if [ -n "$LOCK_PID" ] && kill -0 "$LOCK_PID" 2>/dev/null; then ALIVE=1; fi
  if [ "$ALIVE" -eq 1 ] && [ $((NOW_EPOCH - LOCK_START)) -lt "$LOCK_MAX_AGE" ]; then
    log "잠금($LOCK_DIR, pid $LOCK_PID)이 있어 다른 실행 중 — 이번 실행은 건너뛴다"
    exit 0
  fi
  log "오래된 잠금을 지웠다 (pid ${LOCK_PID:-없음}, 살아 있음 $ALIVE, 시작 $LOCK_START)"
  rm -rf -- "$LOCK_DIR"
  if ! mkdir "$LOCK_DIR" 2>/dev/null; then
    log "잠금을 다시 잡지 못했다 — 이번 실행은 건너뛴다"
    exit 0
  fi
fi
printf '%s\n' "$$" > "$LOCK_DIR/pid"
date +%s > "$LOCK_DIR/started"
trap cleanup EXIT

log "=== 시작 $TODAY ==="

# 토요일(6)이 아니면 건너뛴다 (UPDATE_FORCE=1 이면 실행)
WEEKDAY="$(date -j -f %Y-%m-%d "$TODAY" +%u 2>/dev/null || date -d "$TODAY" +%u)"
if [ "${UPDATE_FORCE:-0}" != "1" ] && [ "$WEEKDAY" -ne 6 ]; then
  log "토요일이 아니라 건너뛴다 (UPDATE_FORCE=1 이면 실행)"
  exit 0
fi

# main 이 아니거나 추적 파일에 커밋 안 된 변경이 있으면 건너뛴다 (사용자 작업을 섞지 않는다)
BRANCH="$(git rev-parse --abbrev-ref HEAD)"
if [ "$BRANCH" != "main" ]; then
  log "현재 브랜치가 main 이 아니다($BRANCH) — 건너뛴다"
  notify "자동 갱신 건너뜀" "건너뜀: main 브랜치가 아니다($BRANCH)"
  exit 0
fi
if ! git diff --quiet || ! git diff --cached --quiet; then
  log "추적 파일에 커밋 안 된 변경이 있어 건너뛴다"
  notify "자동 갱신 건너뜀" "건너뜀: 커밋 안 된 변경이 있다"
  exit 0
fi

# 원격이 있으면 최신을 받는다 (빨리 감기만 허용)
HAS_ORIGIN=0
if git remote get-url origin >/dev/null 2>&1; then HAS_ORIGIN=1; fi
if [ "$HAS_ORIGIN" -eq 1 ]; then
  if ! git pull --ff-only >> "$LOG" 2>&1; then
    log "pull 실패 (--ff-only) — 수동 확인이 필요하다"
    exit 1
  fi
  log "pull 완료"
else
  log "원격 없음 — pull 과 푸시 건너뜀"
fi

# 단계 실행: 실패해도 다음 단계로 간다. 실패한 이름은 FAILED_STEPS 에 적는다.
FAILED_STEPS=()
run_step() {
  local name="$1"; shift
  local var="STEP_CMD_${name}"
  if [ "${UPDATE_TEST:-0}" = "1" ] && [ -n "${!var:-}" ]; then
    if bash -c "${!var}" >> "$LOG" 2>&1; then log "단계 성공(시험): $name"; else log "단계 실패(시험): $name"; FAILED_STEPS+=("$name"); fi
    return 0
  fi
  if "$@" >> "$LOG" 2>&1; then
    log "단계 성공: $name"
  else
    log "단계 실패: $name (어제 값 유지)"
    FAILED_STEPS+=("$name")
  fi
}

run_step videos "$PY" -m pipeline.build_videos
run_step trends "$PY" -m pipeline.build_trends
run_step leads "$PY" -m pipeline.build_leads
run_step stores "$PY" -m pipeline.build_stores

# 검증: 실패하면 data/ 를 어제 자료로 되돌리고 종료한다
VERIFY=(bash scripts/verify.sh)
if [ "${UPDATE_TEST:-0}" = "1" ] && [ -n "${VERIFY_CMD:-}" ]; then VERIFY=(bash -c "$VERIFY_CMD"); fi
if ! "${VERIFY[@]}" >> "$LOG" 2>&1; then
  log "검증 실패 — data/ 를 직전 상태로 되돌린다"
  git checkout -- data/ >> "$LOG" 2>&1 || true
  notify "[AI 안경 포털] 주간 실행 — 검증 실패" "검증이 실패해 data/ 를 어제 자료로 되돌렸다. 로그: $LOG"
  exit 1
fi
log "검증 통과"

# data/ 에 바뀐 것이 있을 때만 커밋한다
git add -A -- data/
if git diff --cached --quiet; then
  log "data 변화 없음 — 커밋 없음"
else
  git commit -q -m "chore: weekly data update $TODAY" >> "$LOG" 2>&1
  log "커밋: $(git rev-parse --short HEAD)"
  if [ "$HAS_ORIGIN" -eq 1 ]; then
    if ! git push >> "$LOG" 2>&1; then
      log "푸시 실패 — 로컬 커밋은 남아 있다"
      notify "[AI 안경 포털] 주간 실행 — 푸시 실패" "커밋은 로컬에 남았다. 로그: $LOG"
      exit 1
    fi
    log "푸시 완료"
  fi
fi

# 실패 단계가 있으면 알린다 (커밋과 무관하게)
if [ "${#FAILED_STEPS[@]}" -gt 0 ]; then
  notify "[AI 안경 포털] 주간 실행 — 실패 ${#FAILED_STEPS[@]}" "실패 단계: ${FAILED_STEPS[*]}. 로그: $LOG"
  log "실패 단계: ${FAILED_STEPS[*]}"
  log "=== 끝 $TODAY (실패 있음) ==="
  exit 1
fi
log "=== 끝 $TODAY ==="
exit 0
