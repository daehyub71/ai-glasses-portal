# PLAN — AI 안경 포털 (ai-glasses-portal)

| 항목 | 값 |
|------|-----|
| 버전 | v0.3.2 (초안) |
| 기준 | SPEC v0.6 |
| 작성 | 2026-12-11 |

## 1. 구조

```
[매일 07:30 launchd]                      [토 11:00 launchd]
  ego lite 가격 비교(개인용, 저장소 밖)                ego lite: 매장 안내 → stores (+ 주소 DB 좌표)
 네이버 뉴스 API → news                     ego lite: 유튜브 검색 + Gemini 선별 → videos
 ego lite Gemini 요약 (실패 → Haiku)        웹 검색 단서 → research/ (동향 · 행사 · 국내 기능)
 목표가 알림(개인, 저장소 밖 설정)                 └ 세션에서 출처 확인 뒤 손 반영
        │                                          │
        └──── 기계 검사 → data/*.json 커밋 · 푸시 ────┘
                              │
                 Cloudflare Workers (깃허브 연동 빌드)
                  ├ 정적 사이트 (Next.js export)  ← data/*.json
                  └ 제보 Worker /api/reports ↔ D1 (Turnstile)
```

- **저장소 하나**(공개). 파이프라인 `pipeline/`, 수집 대상 `sources/<id>/`, 자료 `data/`, 웹 `web/`, 제보 Worker `web/worker/`.
- **자료는 저장소 안 JSON**(`data/`)으로 둔다. 크기가 작고(제품 수십 · 매장 수백 · 가격 하루 수십 줄) 변경 이력이 곧 가격 이력이 된다. 원본 응답은 저장소 밖 `~/.cache/ai-glasses-portal/raw/`.
- 손으로 관리하는 자료(`products` · `features_kr` · `outlook` · `events` · `offline_prices` · `import_rules`)와 자동 수집 자료(`prices` · `news` · `stores` · `videos`)를 파일로 나눈다. 자동 수집은 손 자료를 덮어쓰지 않는다.
- 사이트는 정적. 제보만 실행 중에 Worker를 부른다(N6) — 지도는 정적 `stores.json`을 먼저 그리고 제보 층을 나중에 얹는다.

## 2. 모듈

| 모듈 | 하는 일 | 본뜰 곳 |
|------|---------|---------|
| `pipeline/ego.py` | `ego-browser nodejs` 호출, 예외 3종 | creator-dashboard `collector/ego.py` |
| `pipeline/registry.py` + `sources/<id>/source.json` | 수집 대상을 폴더 하나로 추가(매장 안내 사이트마다 하나) | creator-dashboard `registry.py` |
| `pipeline/naver.py` | 뉴스 · 블로그 검색 API(urllib, 시스템 인증서 묶음), 응답 캐시. 쇼핑 API는 종료돼 쓰지 않는다 | — |
| `pipeline/prices.py` | 공개: 공식 가격 · 링크 생성. 개인용: ego lite로 읽은 값의 제품 대응 · 정식/직구 구분 · 최저가 선정, 저장소 밖에 쌓기 | — (순수 함수, TDD) |
| `pipeline/news.py` | 제품 대응 · 중복 제거 · 요약 검사(F14) | seoul-rail-progress `pipeline/news.py` |
| `pipeline/summarize.py` | Gemini 웹 앱(ego) → 실패 시 Haiku(urllib) | seoul-rail-progress `ego_select.mjs` |
| `pipeline/stores.py` | 매장 정규화 · 중복 합치기 · 구매/체험 구분 | — (TDD) |
| `pipeline/geocode.py` | 주소 → 좌표 | sudogwon-onbid `feed/geocode.py` · 주소 DB 재사용 |
| `pipeline/leads.py` | 주간 단서 수집 · 확인 표식 | seoul-redev-progress `collect.py` · `verify.py` |
| `pipeline/videos.py` | 유튜브 검색 + 선별 | seoul-rail-progress `pipeline/ego.py` |
| `pipeline/checks.py` | 기계 검사(N2) · 스키마 · 출처 칸 필수(N1) | — |
| `pipeline/alerts.py` | 목표가 알림(F12) · 실패 알림 | creator-dashboard `notify.py` |
| `pipeline/import_cost.py` | 직구 예상 비용(F21) | — (TDD, 규칙은 법령 대조) |
| `web/src/lib/` | 필터 · 추천 규칙(F20) · 비교 · 가격 추이 계산 | sudogwon-onbid-web `filter.ts` |
| `web/src/components/` | 지도 · 목록 · 상세 · 비교 · 차트 | sudogwon-onbid-web |
| `web/worker/` | `POST/GET /api/reports`, 검사 · 횟수 제한 · D1 | — |

## 3. 마일스톤

| M | 범위 | 요구사항 | 완료 기준 |
|---|------|----------|-----------|
| M0 | 기반 · 실측 | — | 제품표 대조, 매장 안내 · 가격 비교 사이트 ego lite 조사(`docs/MEASURE.md`), 네이버 키 · D1 한도 · 주소 DB 재사용 확인, D4 결정 |
| M1 | 제품 자료 | F1 · F3 · F4 · F19 | `products` · `features_kr` · `outlook` 스키마 + 검사, 국내 출시 제품 전부 출처와 함께 |
| M2 | 매장 | F5 · F22 · N8 | 매장 수집 · 좌표 · 구매/체험 구분, 행사 자료, 표본 20곳 대조(AC2) |
| M3 | 가격 | F9~F12 · F21 | 최저가 · 이력 · 오프라인 칸 · 목표가 알림 · 직구 비용, 표본 대조(AC3 · AC8) |
| M4 | 뉴스 · 영상 · 단서 | F13~F16 · F24 | 뉴스 + 요약 검사, 리뷰 영상, 영상 전체 목록(종류 분류), 주간 단서 |
| M5 | DESIGN | — | IA · 와이어프레임 · 시안(Claude Design 캔버스) 합의, `docs/DESIGN.md` |
| M6 | 웹 | F2 · F6 · F17 · F18 · F20 · N6 · N7 | 화면 전부, 컴포넌트 테스트, 모바일 확인 |
| M7 | 제보 | F7 · F8 · N4 | Worker + D1, 보안 시험(AC4) |
| M8 | 자동화 · 공개 | N2 · N5 · AC5 · AC6 | launchd, 실패 대비 시험, 보안 점검, README 2종, 푸시 · 배포 |

**진행 순서(v0.3)**: M0 → **M5(시안) + M1(자료)을 나란히** → M2~M4(자료) → M6(웹) → M7 → M8. UI 디자인이 이 서비스에서 중요하다는 사용자 지시(12-11)로 M5를 맨 앞으로 당겼다 — 이전: M1~M4와 나란히 「할 수 있다」. 시안이 먼저 합의되면 M2~M4의 자료 칸도 화면이 실제로 쓰는 것에 맞춘다. 마일스톤 번호는 그대로 둔다.

## 4. 테스트 전략

- 순수 함수(가격 대응 · 최저가 선정 · 매장 정규화 · 요약 검사 · 직구 비용 · 추천 규칙 · 필터)는 테스트 먼저.
- 외부 호출(네이버 API · ego lite · Gemini · Haiku · SMTP)은 모두 주입해서 가짜로 대체. 실제 응답 표본은 작게 잘라 `tests/fixtures/`.
- ego 스크립트(`.mjs`)는 `node --test`(의존성 없음), 저장한 HTML 표본으로.
- 웹은 Vitest(로직 · 컴포넌트), Worker는 Vitest + 가짜 D1.
- `scripts/verify.sh`: ruff → mypy → pytest → node --test → 자료 검사 → 웹 lint · typecheck · vitest · build, 단계별 한 줄.

## 5. 에이전트 운영

계획 Fable(주 세션) · 구현 Haiku · 검증 Fable(마일스톤 끝에 한 번, 범위 지정). 마일스톤마다 계약(자료형 · 스키마)을 먼저 고정하고 레인을 나눈다. 실행 기록은 TASKS 끝 표에.

## 6. 리스크

| # | 리스크 | 대응 |
|---|--------|------|
| R1 | 매장 안내 페이지가 제품별 취급 여부를 안 밝힌다 | M0 실측. 안 밝히면 「취급 제품 확인 중」 표식 + 제보로 보완 |
| R2 | (개인용 가격 수집) 가격 비교 사이트 결과에 액세서리 · 중고 · 다른 모델 · 해외 직구가 섞인다 | 대응 규칙 + 가격 범위 검사 + 제외 목록, 표본 대조. 이전: 네이버 쇼핑 API 결과 전제 — API가 2026-07-31 종료(D4) |
| R3 | 가격 비교 사이트 약관 | 게시 전 사용자 결정(D4). 조사 결과만 `MEASURE.md`에 |
| R4 | 즉시 게시 제보 악용 | N4 전부 + 일일 상한 + 숨김 명령. 심하면 「확인 뒤 게시」로 전환할 수 있게 설정 값으로 |
| R5 | Gemini 웹 앱 화면 변경 · 한도 | Haiku 대체, 그것도 실패하면 요약 없이 게시 |
| R6 | 범위가 크다(기능 24개) | 마일스톤마다 사용자 확인, 자료 → 시안 → 화면 순서 고정 |
| R7 | 제품 사진 저작권 · 불러오기 실패 | 사진은 저장하지 않고 **제조사 서버에서 불러온다**(SPEC D17 · DESIGN DS4, M5에서 결정). 막히거나 주소가 바뀌면 빈 자리 + 「공식 페이지에서 보기」. 이전: 공식 페이지 링크 또는 자체 도식 |
| R8 | 맥이 꺼져 있는 날 | 「마지막 갱신」 표시, 다음 실행 때 빠진 날은 비워 둔다(가격 이력에 추정값을 넣지 않는다) |

## 변경 이력

| 일시 | 버전 | 무엇이 | 왜 |
|------|------|--------|-----|
| 2026-12-11 11:35 | v0.1 | 첫 작성 | SPEC v0.2 기준 |
| 2026-12-11 13:33 | v0.2 | 가격 모듈을 공개(공식 가격 + 링크) / 개인용(ego lite, 저장소 밖)으로 나눔, 네이버 쇼핑 API 제거 | SPEC v0.4(D4) |
| 2026-12-11 14:04 | v0.3 | M5(DESIGN)를 M1과 나란히 맨 앞으로 | 사용자 지시 — UI 디자인이 중요하다 |
| 2026-12-11 14:59 | v0.3.1 | M4에 F24(영상 전체 목록) 추가 | SPEC v0.6 |
| 2026-12-11 15:07 | v0.3.2 | 머리 표 버전 · 기준 SPEC, R2 · R6 · R7을 현재 결정에 맞춤 | 마일스톤 종료 점검(Fable)이 찾은 문서 불일치 |
