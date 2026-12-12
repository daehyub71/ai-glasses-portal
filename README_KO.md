# AI 안경 포털 (ai-glasses-portal)

[English](README.md)

AI 안경 정보를 한곳에 모은 무료 공개 포털이다. 사이트는 한국어로 되어 있다. 국내 판매 제품, 출시 예정 제품, 해외 전용 제품, 구매 · 체험 매장 지도(수도권 먼저), 공식 가격과 가격 비교 사이트 검색 링크 등을 담는다.

**사이트:** https://ai-glasses-portal.50vibelog.workers.dev
**깃허브:** https://github.com/daehyub71/ai-glasses-portal

![홈](docs/images/screen-home.png)

## 기능

- **매장 지도 (메인)** — AI 안경을 사거나 체험할 수 있는 매장을 보여 준다. 수도권 먼저. 매장은 공식 출처로만 모은다 — 체인 매장 찾기, 제조사 공식 매장 안내, 보도자료(예: 삼성전자 뉴스룸이 삼성 × 젠틀몬스터 안경을 체험할 수 있는 곳으로 젠틀몬스터 매장과 삼성 매장을 밝힘). 매장마다 제품별 상태(체험 확인됨 · 구매 확인됨 · 취급 확인 중)와 출처 링크를 단다. 좌표는 행정안전부 공공 주소 DB로만 붙인다.
- **국내 판매 제품** — 국내에서 파는 제품. 주요 다섯 사양과 출처 링크가 달린 사양표.
- **출시 예정** — 아직 판매하지 않는 제품의 출시 계획과 소식. 「공식 발표 · 보도 · 루머」 중 하나로 표시한다.
- **해외 전용 제품** — 해외에서만 파는 제품과 직구 예상 비용(관세율 0% · 8% 두 경우, 「예상」 표시).
- **비교** — 종류별 대표 제품을 나란히 비교.
- **추천** — 조건으로 고르거나 질문 몇 개로 추천.
- **국내에서 되는 기능** — 기능별로 국내 사용 가능 여부를 표로 정리.
- **가격** — 공식 가격과 가격 비교 사이트 검색 링크. 비교 사이트에서 모은 값은 공개하지 않는다.
- **영상** — 모아 본 리뷰 영상.
- **뉴스** — 언론사 공식 RSS에서 가져오고, 항목마다 AI 한 줄 요약을 붙인다.
- **관심도** — 네이버 데이터랩의 검색어 관심도 추이.
- **매장 제보** — 방문자가 매장을 제보할 수 있다. 제보는 바로 「제보 · 미확인」으로 게시되고, 확인되면 표식이 바뀐다.

| 매장 지도 | 비교 |
|---|---|
| ![매장 지도](docs/images/screen-stores.png) | ![비교](docs/images/screen-compare.png) |

## 원칙

- 사양 · 가격 · 매장 · 출시 일정은 출처 링크와 확인 날짜 없이 싣지 않는다. 모르면 「확인 중」으로 표시한다.
- 좌표는 공공 주소 DB로만 붙인다. 다른 곳의 좌표는 쓰지 않는다.
- 가격 비교 사이트에서 모은 값은 공개하지 않는다. 개인용 목표가 알림에만 쓰며, 그 자료는 저장소 밖에 둔다.
- 제품 사진은 제조사 서버의 공식 사진을 불러오며 저장하지 않는다.
- 배경 사진은 AI로 생성했으며, 화면에 그렇게 표기한다.

## 자료 흐름

```
공식 자료 ─────────┐
뉴스 RSS · API ────┼─> pipeline/ (표준 라이브러리만) ─> data/*.json ─> web/ (Next.js 정적 내보내기)
브라우저 (ego lite)┘                                                      │
                                              Worker + D1 (매장 제보) ◀────┘
```

- `pipeline/` — 수집 · 가공 CLI. 뉴스, 가격 링크, 직구 비용, 영상, 관심도, 매장.
- `watch/` — 개인용 가격 지켜보기 · 알림. 공개 사이트와 무관하다.
- `data/` — 사이트가 읽는 JSON.
- `sources/` — 매장 출처 설정.
- `web/` — Next.js 16 정적 내보내기 · TypeScript · Tailwind v4 · react-leaflet. `web/worker/` 는 Cloudflare Worker 제보 API와 D1.

API가 없는 곳에서만 ego lite로 브라우저 수집을 한다(사람 속도, 로그인 · 캡차 우회 없음).

## 자동 실행

맥 launchd가 두 작업을 돌린다.

| 때 | 무엇 |
|---|---|
| 매일 07:30 | 뉴스 · 가격 링크 · 직구 비용 · 개인 가격 지켜보기 |
| 토요일 11:00 | 영상 · 관심도 · 단서 · 매장 |

작업 트리에 커밋 안 된 변경이 있으면 그 실행은 건너뛴다. 검증이 실패하면 자료를 어제 것으로 되돌리고 알린다.

## 배포

Cloudflare Workers 정적 자산, 제보 API용 Worker, D1을 쓴다. 깃허브와 연동해 자동 배포한다. 보안 헤더(CSP 포함)는 `web/public/_headers` 에 있다.

## 로컬 실행

Python 3.11+ 와 Node 20.9+ 가 필요하다.

```bash
# 파이프라인 (실행은 표준 라이브러리만, 개발 도구는 requirements-dev.txt)
python3 -m venv venv && venv/bin/pip install -r requirements-dev.txt

# 웹
cd web
npm ci
npm run dev
```

검증: `scripts/verify.sh` 가 ruff · mypy · pytest · 자료 검사 · 좌표 검사 뒤 웹 린트 · 타입 · 테스트 · 빌드를 돌린다.

## 환경변수

`.env` 는 저장소 밖으로 커밋하지 않는다.

| 이름 | 용도 |
|---|---|
| `NAVER_HUB_CLIENT_ID`, `NAVER_HUB_CLIENT_SECRET` | 검색어 관심도 (네이버 데이터랩) |
| `ANTHROPIC_API_KEY` | 요약 대체 경로 |
| `NEXT_PUBLIC_CARTO_KEY` (웹 빌드) | 지도 바탕. 없으면 OSM 회색조 |
| `NEXT_PUBLIC_TURNSTILE_SITE_KEY` (웹 빌드) | 제보 폼. 없으면 폼에 「준비 중」 표시 |

Worker 비밀값 `TURNSTILE_SECRET` · `RATE_SALT` 는 `wrangler secret` 으로 넣는다.

## 테스트

pytest · vitest

## 구조

```
pipeline/   표준 라이브러리 수집 · 가공 CLI
watch/      개인용 가격 지켜보기 (공개 아님)
data/       사이트가 읽는 JSON
sources/    매장 출처 설정
web/        Next.js 16 정적 사이트, web/worker/ 제보 API (Cloudflare Worker + D1)
scripts/    verify.sh · daily_update.sh · weekly_update.sh · install_launchd.sh · reports_admin.py
docs/       SPEC · PLAN · DESIGN · TASKS · SCHEMA · MEASURE (한국어)
```

## 라이선스

MIT
