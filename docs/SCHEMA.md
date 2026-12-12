# SCHEMA — 자료 계약 (M1)

`data/` 아래 JSON 파일의 모양. 코드(`pipeline/schema.py` · `pipeline/checks.py`)와 웹(`web/src/lib/types.ts`)이 이 문서를 따른다. 바꿀 때는 이 문서 → 코드 → 자료 순서.

공통 규칙 (SPEC N1):

- 날짜는 `YYYY-MM-DD`, 주소는 `http(s)://`로 시작.
- 모르는 값은 지어내지 않고 `null`. 화면은 `null`을 「확인 중」으로 보인다.
- `kind`(출처 종류): `official`(제조사 · 공식 유통사 · 공식 보도자료) · `press`(언론 기사) · `blog`(블로그 · 커뮤니티 — 단서).
- 최상위는 모두 배열. `id`는 ASCII 소문자 · 숫자 · 하이픈.

## products.json

```json
{
  "id": "rokid-glasses",
  "name_ko": "로키드 글래스",
  "name_en": "Rokid Glasses",
  "maker": "Rokid",
  "category": "display",
  "status": "kr_released",
  "released_kr": "2026-10-22",
  "summary": "렌즈 화면에 번역 자막을 띄우는 AI 안경",
  "official_url": "https://kr.rokid.com/shop/?idx=3",
  "specs": {
    "weight_g":      {"value": 49, "source_url": "https://…", "checked_at": "2026-12-11"},
    "battery":       {"value": "약 4시간", "source_url": "https://…", "checked_at": "2026-12-11"},
    "camera":        null,
    "display":       null,
    "assistant":     null,
    "korean_support": null,
    "prescription":  null,
    "companion":     null
  },
  "sellers": [{"name": "로키드 한국 공식몰", "url": "https://kr.rokid.com/shop"}],
  "prices": [
    {"model": "기본", "list_price": 999000, "sale_price": null, "currency": "KRW",
     "source_url": "https://kr.rokid.com/shop/?idx=3", "checked_at": "2026-12-11"}
  ],
  "image": {"url": "https://…", "source_url": "https://…", "checked_at": "2026-12-11"},
  "overseas": null,
  "sources": [{"url": "https://kr.rokid.com/shop/?idx=3", "kind": "official", "note": "가격"}],
  "checked_at": "2026-12-11"
}
```

| 칸 | 값 | 규칙 |
|----|-----|------|
| `category` | `voice_camera` · `display` · `reference_xr` | SPEC D3 |
| `status` | `kr_released` · `upcoming` · `overseas_only` | |
| `released_kr` | 날짜 또는 `null` | `kr_released`가 아니면 `null` |
| `summary` | 120자 이내 | |
| `specs` | 여덟 칸 고정(위 이름 그대로). 각 칸은 `null` 또는 `{value, source_url, checked_at}` | `value`는 문자열 · 숫자. `weight_g`는 숫자 |
| `sellers` | `{name, url}` 목록 | `kr_released`면 1개 이상 |
| `prices` | `{model, list_price, sale_price, currency, source_url, checked_at}` 목록 | `list_price`는 양의 정수, `sale_price`는 `null` 또는 `list_price` 이하. `currency`는 `KRW` · `USD` · `CNY` · `EUR` · `JPY`. `kr_released`면 `KRW` 가격 1개 이상 — 공식 출처에 가격이 없으면 `press` · `blog` 출처로 싣되 그 `source_url`이 `sources`에 있어야 한다 |
| `image` | `null` 또는 `{url, source_url, checked_at}` | 제조사 서버의 공식 사진 주소(DS4 — 사진은 저장하지 않고 불러온다). 없으면 화면은 빈 자리 + 공식 페이지 링크. `url` · `source_url`은 `https://`, `checked_at`은 날짜, 그 밖의 칸 금지. 선택 칸 `zoom`(1 초과 4 이하) — 안경이 작게 찍힌 사진을 화면에서 키워 보이는 배율 |
| `overseas` | `null` 또는 `{countries: [문자열], note}` | `overseas_only`면 필수 |
| `sources` | `{url, kind, note}` 목록 | 1개 이상, `official` 또는 `press`가 1개 이상 |

## features_kr.json (F19)

```json
{"product_id": "rokid-glasses", "feature": "live_translation", "status": "works",
 "note": "한국어 포함 실시간 번역 자막", "source_url": "https://…", "checked_at": "2026-12-11"}
```

| 칸 | 값 | 규칙 |
|----|-----|------|
| `product_id` | products의 `id` | 있어야 한다 |
| `feature` | `korean_voice_assistant` · `live_translation` · `navigation` · `photo_video` · `calls_messages` · `music` · `companion_app_kr` | (product_id, feature) 중복 금지 |
| `status` | `works` · `not` · `checking` | `works` · `not`이면 `source_url` 필수, `checking`이면 `source_url`은 `null` 가능 |
| `note` | 80자 이내 | |

## outlook.json (F3)

```json
{"id": "example-2027", "title": "…", "maker": "…", "expected": "2027 상반기",
 "kr_launch": "unknown", "label": "press", "summary": "…",
 "sources": [{"url": "https://…", "kind": "press", "note": ""}], "checked_at": "2026-12-11"}
```

| 칸 | 값 | 규칙 |
|----|-----|------|
| `expected` | 자유 글(「2027 상반기」 「미정」) | |
| `kr_launch` | `yes` · `no` · `unknown` | |
| `label` | `official` · `press` · `rumor` | `official`이면 `kind: official` 출처 1개 이상, `press`면 `official` 또는 `press` 1개 이상 |
| `summary` | 200자 이내 | |
| `sources` | 1개 이상 | |

## stores.json (F5 · F6 · N8 · D15) — M2

`pipeline/build_stores.py`가 `sources/<id>/source.json`(판매처 체인 정의)과 체인 공식 매장 찾기 원본(저장소 밖 `~/.cache/ai-glasses-portal/raw/official_stores/<raw_file>_<날짜>.json`, 날짜가 가장 최근인 파일)에서 만든다. 네이버 지역 검색은 쓰지 않는다(약관상 별도 DB 보관 금지). 손으로 고치지 않는다 — 확인 표식은 `data/store_marks.json`(손으로 쓰는 파일)에서 합쳐진다.

```json
{"id": "gentle-monster-a1b2c3d4", "name": "젠틀몬스터 ○○점", "chain": "gentle-monster",
 "address_road": "서울특별시 ○○구 ○○로 12", "sido": "서울특별시", "sgg": "○○구",
 "geo": {"lat": 37.5, "lng": 127.0, "level": "building"},
 "products": [{"product_id": "samsung-gentle-monster", "status": "checking",
               "evidence_url": null, "checked_at": "2026-12-11"}],
 "hours": null, "origin": "chain_list",
 "source_url": "https://…", "checked_at": "2026-12-11"}
```

| 칸 | 값 | 규칙 |
|----|-----|------|
| `id` | `<chain>-<도로명 주소 정규화 문자열의 sha1 앞 8자>` | 영문 소문자 · 숫자 · 하이픈, 중복 금지. 같은 입력이면 늘 같은 값 |
| `name` | 매장 이름 | HTML 태그(`<b>`) 제거, 비어 있지 않음. 체인 이름이 가운데 있으면 체인 이름부터 끝까지만 쓴다(「휴테크 롯데하이마트 한강신도시점」→「롯데하이마트 한강신도시점」) |
| `chain` | `sources/` 폴더 이름 또는 `report`(제보 — M7) | |
| `address_road` | 도로명 주소(건물번호까지, 뒤에 붙은 상호 · 층 · 호는 뗀다). 원본이 지번으로만 적힌 매장은 **지번 주소**(「서울특별시 강남구 대치동 509」, 산이면 「산」 포함)를 쓴다 — 칸 이름은 그대로 두고 값만 지번이다 | `sido`로 시작 |
| `sido` | `서울특별시` · `경기도` · `인천광역시` | 수도권만(D12) |
| `sgg` | 시군구(「수원시 영통구」처럼 구가 있으면 함께) | 비어 있지 않음 |
| `geo` | `null` 또는 `{lat, lng, level}` | 좌표는 **공공 주소 DB에서만**(N8). 네이버 응답의 `mapx` · `mapy`는 저장하지 않는다. `level`은 `building`. lat 36.8~38.4 · lng 126.0~127.9. `null`이면 화면에서 「위치 확인 중」 | 지번 주소는 법정동 코드 · 산 여부 · 본번 · 부번이 정확히 맞는 건물만 쓴다(추정 금지). 못 찾으면 `null`.
| `products` | 1개 이상 | `product_id`는 products에 있어야 하고 `kr_released`여야 한다. `status`: `checking` · `purchase_confirmed` · `trial_confirmed`. `checking`이 아니면 `evidence_url` 필수. (product_id) 중복 금지 |
| `hours` | `null` 또는 글 | 출처에 있을 때만 |
| `origin` | `chain_list` · `report_confirmed` · `official_list` | `chain_list` 는 체인 공식 매장 찾기 원본에서 만든 매장. `official_list` 는 공식 매장 목록(store_lists.json)에서 새로 만든 매장 |
| `source_url` | 매장 존재의 근거 — `chain_list` 는 체인 정의의 `locator_url`(체인 매장 찾기 주소), `official_list` 는 줄의 근거 주소 | 필수 |
| `checked_at` | 날짜 | 필수 |

### sources/<id>/source.json (판매처 체인 정의)

체인 공식 매장 찾기(`official_chain`):

```json
{"id": "gentle-monster", "name": "젠틀몬스터", "kind": "official_chain",
 "products": ["samsung-gentle-monster"],
 "raw_file": "gentle-monster_stores",
 "basis_url": "https://…", "basis_note": "삼성 보도자료 — 젠틀몬스터 매장 판매",
 "locator_url": "https://www.gentlemonster.com/kr/ko/stores"}
```

- `raw_file`: 원본 파일 이름 접두어. 원본은 `<raw_file>_<날짜>.json`(줄 = `{name, address, region, address_kind, source_url}`, `address_kind` 가 `jibun` 이면 지번) 가운데 날짜가 가장 최근인 것을 쓴다. 없으면 빌드 오류.
- `basis_url`: 체인이 판매처라는 근거 주소 → 제품 칸의 `evidence_url`(칸 status 는 `checking`).
- `locator_url`: 체인 매장 찾기 주소 → 매장의 `source_url`.
- 날짜는 원본 파일 이름의 날짜가 `checked_at` 이 된다.

공식 매장 목록(`official_list`): `id · name · kind · products · basis_url · basis_note`만. 목록은 손으로 넣는다, 아래 store_lists.json 절. 그 밖의 값(예: 네이버 지역 검색 `naver_local`)은 오류.

### store_marks.json (확인 표식 — 손으로 씀)

```json
{"store_id": "gentle-monster-a1b2c3d4", "product_id": "samsung-gentle-monster",
 "status": "trial_confirmed", "evidence_url": "https://…", "checked_at": "2026-12-11", "note": ""}
```

build 때 (store_id, product_id)가 맞는 칸의 status · evidence_url · checked_at을 덮어쓴다. 없는 store_id · 매장에 없는 product_id면 검사 오류.

## store_lists.json (공식 매장 목록 — 수집해 손으로 넣음)

```json
{"chain": "kyobo", "name": "교보문고 광화문점", "address": "서울특별시 종로구 종로 1 교보생명빌딩 B1", "product_id": "even-g2", "status": "purchase_confirmed", "evidence_url": "https://…", "checked_at": "2026-12-11"}
```

- `build_stores`가 네이버 매장을 만든 뒤 합치고, 그다음 `store_marks.json`을 적용한다. 주소는 도로명 · 번호로 정규화하고 `id`는 `store_id(chain, 주소)`.
- 같은 id 매장이 있으면 그 제품 칸의 status · evidence_url · checked_at을 덮어쓰고(없으면 칸 추가), 이름 · origin은 그대로 둔다. 없으면 새 매장(origin `official_list`, 좌표는 공공 주소 DB로만, 못 찾으면 null).
- 같은 (chain, 주소, product_id)가 두 번 나오거나 주소 정규화에 실패하면 빌드 오류. 칸은 일곱 개만, status는 `purchase_confirmed` · `trial_confirmed`, evidence_url은 https.

## events.json (F22) — M2

```json
{"id": "example-popup-2026-12", "title": "…", "place": "…", "address_road": null,
 "store_id": null, "products": ["samsung-gentle-monster"],
 "starts": "2026-12-10", "ends": "2026-12-24",
 "source_url": "https://…", "checked_at": "2026-12-11"}
```

| 칸 | 규칙 |
|----|------|
| `id` | 영문 소문자 · 숫자 · 하이픈, 중복 금지 |
| `starts` · `ends` | 날짜, `starts` ≤ `ends`. `ends`는 `null` 가능(상시) |
| `products` | 1개 이상, products에 있어야 한다 |
| `store_id` | `null` 또는 stores에 있는 id |
| `source_url` · `checked_at` | 필수 |

끝난 행사(`ends` < 오늘)는 자료에 남기되 화면용 목록에서 뺀다 — `pipeline.events.active_events(events, today)`.

## 가격 (M3) — 공식 가격 · 검색 링크

공식 가격(손 입력 · 출처)과 가격 비교 사이트 검색 링크만 싣는다 (결정 D4). **자동 수집 가격은 저장소에 없다 — 개인용은 저장소 밖**(`~/.cache/ai-glasses-portal/`). 검사는 `check_no_collected_prices`가 한다.

```json
{"product_id": "rokid-glasses", "model": "기본", "date": "2026-10-22", "list_price": 999000, "currency": "KRW", "source_url": "https://kr.rokid.com/shop/?idx=3", "note": "정가 인상 공지"}
{"store_id": "blink-6f728b63", "product_id": "even-g2", "model": "기본", "price": 1099000, "currency": "KRW", "surveyed_at": "2026-12-11", "method": "visit", "note": ""}
{"product_id": "even-g2", "query": "이븐 리얼리티스 G2"}
{"product_id": "even-g2", "query": "이븐 리얼리티스 G2", "links": [{"site": "danawa", "label": "다나와에서 보기", "url": "https://search.danawa.com/dsearch.php?query=…"}], "official": {"min": 1099000, "max": 1099000, "sale_min": null, "currency": "KRW"}}
```

| 파일 | 칸 | 규칙 |
|------|-----|------|
| `price_history.json` | `product_id` · `model` · `date` · `list_price` · `currency` · `source_url` · `note` | 공식 정가가 바뀐 날짜 기록. `product_id`는 products에 있어야 함, `list_price`는 양의 정수, `currency`는 허용 통화, `source_url`은 https |
| `offline_prices.json` | `store_id` · `product_id` · `model` · `price` · `currency` · `surveyed_at` · `method` · `note` | `store_id`는 stores에 있고 그 매장 `products`에 `product_id`가 있어야 함. `currency`는 `KRW`만. `method`는 `visit` · `phone` · `official_notice`. `source_url` 칸은 없다 |
| `price_queries.json` | `{product_id: 질의}` | 객체. 키는 products의 id, 값은 비어 있지 않은 문자열. 없으면 `name_ko`에서 만든다 |
| `price_links.json` | `product_id` · `query` · `links` · `official` | `python -m pipeline.build_prices`가 만든다(손으로 고치지 않음). `kr_released` 제품만, 검색 링크는 다나와 · 에누리 · 네이버 세 개(주소가 해당 사이트 검색 주소로 시작), `official`은 `null` 또는 KRW 가격 범위 |

- 가격 비교 사이트(`danawa.com` · `enuri.com` · `shopping.naver.com`)는 `source_url`로 쓸 수 없다. `price_links.json`의 `url`만 예외(링크).
- 칸 이름 `lowest_price` · `min_price` · `mall_count` · `malls` · `pcode` · `collected_at` · `overseas_price`는 자료 어디에도 없어야 한다(중첩 포함).

## 직구 예상 비용 (M3, F21) — 규칙 · 계산 결과

해외 전용 제품의 현지 가격을 원화로 바꾸고 관세 · 부가세를 더한 **예상** 비용이다.
**예상이며 관세율은 품목분류에 따라 달라진다.** 스마트 안경의 HS 분류를 확인하지 못해
관세율은 `duty_scenarios`의 경우(0%, 8%)마다 따로 계산해 나란히 보여 준다.
규칙 값은 손으로 쓰며 법 조문 현행본으로 대조한다. 계산 결과는 `build_import_costs`가 만든다.

### import_rules.json (환율 · 법 규칙 · 관세율 경우)

```json
{"fx": [{"currency": "USD", "krw": 1328.2, "as_of": "2026-12-11", "basis": "…", "source_url": "https://…"}],
 "rules": [{"id": "duty_free_small", "value": 150, "unit": "USD", "grade": "verified",
            "article": "관세법 제94조제4호 · …", "effective": "2026-07-31", "source_url": "https://…", "text": "…"}],
 "duty_scenarios": [{"id": "basic8", "label": "관세 8%로 분류될 때", "rate": 0.08,
                     "grade": "estimated", "note": "품목분류(HS)에 따라 달라진다"}]}
```

| 칸 | 규칙 |
|----|------|
| `fx` | 통화별 원화 환율. `krw` 양수, `as_of` 날짜, `source_url` https |
| `rules` | `id` 중복 금지(영문 소문자 · 숫자 · 밑줄 · 하이픈), `grade` 는 `verified` · `estimated`, `article` · `effective` · `source_url` · `text` 필수 |
| `duty_scenarios` | `id` · `label` · `note` · `grade`, `rate` 는 0 이상 1 이하 |

### import_costs.json (제품 가격 줄마다 계산한 결과 — 손으로 고치지 않음)

```json
{"product_id": "brilliant-labs-halo", "model": "Halo", "price": 399, "currency": "USD",
 "fx": {"krw": 1328.2, "as_of": "2026-12-11"}, "shipping_assumed": 0,
 "estimates": [{"scenario_id": "zero", "label": "관세 0%로 분류될 때", "duty": 0, "vat": 52995,
                "total": 582946, "exempt": false},
               {"scenario_id": "basic8", "label": "관세 8%로 분류될 때", "duty": 42396, "vat": 57234,
                "total": 629581, "exempt": false}],
 "rule_ids": ["customs_fx", "customs_value", "duty_free_small", "vat_base_import", "vat_rate"]}
```

- 가격은 `sale_price`가 있으면 그 값, 없으면 `list_price`. 운임은 0으로 가정한다(`shipping_assumed`).
- 환율이 없는 통화(예: EUR)의 줄은 `"estimates": []`와 `"skipped": "환율 없음"`으로 표시한다.
- 칸 이름은 자동 수집 가격 금지 칸(`lowest_price` 등)과 겹치지 않는다.
- `python -m pipeline.checks data`가 금액을 규칙으로 다시 계산해 대조한다.

### 계산식 (정수 원, 중간 계산은 Decimal, 원 미만 버림)

| 단계 | 식 |
|------|----|
| 환율 | `fx` = `fx[통화].krw` (없으면 계산하지 않는다) |
| 물품 · 운임 원화 | `goods_krw` = ⌊물품 × fx⌋, `shipping_krw` = ⌊운임 × fx⌋ |
| 과세가격 | `customs_value` = ⌊(물품 + 운임) × fx⌋ |
| 면세 | 통화가 USD 이고 물품가(운임 제외) ≤ 150 이면 `exempt` = true, 관세 · 부가세 0 (USD 가 아닌 통화는 면세 판단 없음) |
| 관세 | `duty` = ⌊customs_value × 관세율(경우)⌋ |
| 부가세 | `vat` = ⌊(customs_value + duty) × 0.1⌋ |
| 합계 | `total` = goods_krw + shipping_krw + duty + vat |

표본(물품 399 USD · 운임 0 · fx 1328.2): goods_krw 529951 → 8%일 때 duty 42396 · vat 57234 · total 629581, 0%일 때 duty 0 · vat 52995 · total 582946.

## 영상 (M4) — 유튜브 검색 결과 (F16 · F24)

`data/videos.json`은 `pipeline/build_videos.py`가 만든다(손으로 고치지 않는다). 검색 화면을 ego lite 브라우저로 읽어 AI 안경 영상을 모은다. 영상은 유튜브에서 재생하고 미리보기 그림은 유튜브 서버에서 불러오므로, 저장하는 것은 영상 id · 제목 · 채널 · 올린 때 · 길이 · 종류뿐이다.

```json
{"id": "AbCdEfGhIjK", "title": "레이벤 메타 솔직 후기", "channel": "가상채널", "channel_url": "https://www.youtube.com/@fakechannel", "published_approx": "2026-09-01", "seconds": 475, "kind": "review", "is_short": false, "lang": "ko", "product_ids": ["ray-ban-meta"], "found_at": "2026-12-01", "queries": ["레이밴 메타 리뷰"]}
```

| 칸 | 규칙 |
|----|------|
| `id` | 유튜브 영상 id, 정확히 11자(`[A-Za-z0-9_-]`). 목록 안에서 중복 금지 |
| `title` | 제목. `<` `>` 금지 |
| `channel` · `channel_url` | 채널 이름 · `https://www.youtube.com/@handle`. 쇼츠는 둘 다 None |
| `published_approx` | 올린 때는 화면의 「N개월 전」에서 계산한 **대략 값**(주 7일 · 개월 30일 · 년 365일, 「N분/시간 전」은 찾은 날). 모르면 None. 같은 id 가 다시 보여도 처음 값을 유지한다 |
| `seconds` | 길이(초, 양의 정수). 모르면 None |
| `kind` | `short` · `compare` · `unboxing` · `review` · `news` · `other` (이 순서로 먼저 맞는 것) |
| `is_short` | 쇼츠 목록에서 왔는지 |
| `lang` | `ko` · `en` · `other` (한글이 하나라도 있으면 ko) |
| `product_ids` | `data/products.json`의 제품 id 목록(별칭 파일로 제목에서 찾음). 없으면 빈 목록 |
| `found_at` | 처음 찾은 날짜 |
| `queries` | 이 영상을 찾은 검색어 목록(합집합) |

- **저장하지 않는 것**: 조회수 · 설명 · 미리보기 그림 주소 · 썸네일. `check_videos`가 이 칸들을 금지 칸으로 막는다.
- 검색 화면 원본은 저장소 밖(`~/.cache/ai-glasses-portal/raw/youtube/<날짜>/`)에 둔다.
- 검색어 목록은 `data/video_queries.json`(JSON 문자열 배열)이다.

## 뉴스 (M4)

`data/news.json` — 언론사 공식 RSS(`sources/news_feeds.json`)에서 모은 AI 안경 기사 목록(최신순). 2026-12-11 네이버 검색 API 약관 때문에 출처를 바꿨다(origin `rss`). 뉴스 · 매체 · 날짜 · 링크 · 제품 · AI 한 줄 요약만 싣는다. 실제 줄 예시(1줄):

```json
{"id": "news-0af75ba7ce", "title": "카카오헬스케어, 파스타에 인텔리전트 아이웨어 솔루션 연동", "publisher": "pointdaily.co.kr", "published_at": "2026-12-11", "url": "https://www.pointdaily.co.kr/news/articleView.html?idxno=329647", "product_ids": ["samsung-gentle-monster"], "summary": "카카오헬스케어는 파스타에 인텔리전트 아이웨어 솔루션을 연동해 음식 인식과 영양성분 가이드를 제공한다.", "summary_source": "gemini", "checked_at": "2026-12-11"}
```

| 칸 | 형식 | 규칙 |
|----|------|------|
| `id` | `news-` + 링크 sha1 앞 10자 | 같은 링크면 같은 id |
| `title` | 문자열 | 태그 · HTML 실체 문자 제거, 공백 정리 |
| `publisher` | 도메인 | `www.` · `m.` 을 뗀 값 (예: `hankyung.com`) |
| `published_at` | `YYYY-MM-DD` | 게시 시각을 KST 날짜로 |
| `url` | `https?://` | 원문 링크(`originallink`, 없으면 `link`) |
| `product_ids` | 제품 id 목록 | `data/products.json` 에 있는 id 만. 제목 · 설명 기준 |
| `summary` | 문자열 또는 `null` | 90자 이하 한 줄, `<` `>` 없음 |
| `summary_source` | `gemini` · `haiku` · `none` | `summary` 가 `null` 이면 `none` |
| `checked_at` | `YYYY-MM-DD` | 마지막으로 수집에서 본 날 |
| `origin` | `"rss"` 고정 | RSS 피드에서 온 줄만 싣는다. 네이버 검색 줄(옛 형식, origin 없음)은 다음 수집에서 버린다 |

- `publisher` 는 피드의 언론사 이름(`outlet`)이다(예: `전자신문 IT`).
- 설명 · 본문은 저장하지 않는다. 설명은 요약 입력으로만 쓰고 원본 피드는 저장소 밖(`~/.cache/ai-glasses-portal/raw/rss/<날짜>/`)에 둔다.
- 요약 대상은 피드의 `summary_allowed` 가 참인 언론사 줄뿐이다.
- 요약은 제목 · 설명만으로 만들고, 숫자 · 영문 낱말 · 제품 이름이 원문에 없으면 버린다(검사 통과분만 싣는다). 백엔드 순서는 Gemini 웹 앱(ego lite) → Haiku.
- 관련성: 제목에 제품 이름 또는 주제 낱말이 있는 기사만 싣는다. 설명에만 지나가듯 나온 기사는 버린다.
- 같은 정규화 제목(공백 · 문장부호 무시)이 여러 매체면 가장 이른 것 하나만 둔다. 45일이 지난 줄은 버린다.
- 검사: `pipeline.news.check_news(rows, products)` — 허용 칸 밖의 칸(설명 · 본문 포함)이 있으면 실패한다.

## 관심도 추이 (M4, T4-6) — 검색어 트렌드

`data/trend_queries.json`은 사람이 고치는 검색어 자료이고, `data/trends.json`은 `pipeline/build_trends.py`가 만든다(손으로 고치지 않는다). 출처는 NAVER API HUB 검색어 트렌드다.

```json
{"id": "rokid-glasses", "name": "로키드 글래스", "keywords": ["로키드 글래스", "로키드"], "points": [{"period": "2026-12-01", "ratio": 42.5}]}
```

| 파일 · 칸 | 규칙 |
|-----------|------|
| `trend_queries.json` `anchor` | `{"id": "_topic", "name", "keywords"}`. 전체 기준 계열. 모든 묶음에 들어간다 |
| `trend_queries.json` `groups` | 제품 묶음 목록. `id` 는 `products.json` 의 제품 id, 그룹당 검색어 1~20개, id 중복 금지 |
| `trends.json` `start` | 모든 계열 중 가장 이른 **실제 점**의 period(`YYYY-MM-DD`). 요청한 시작 날짜가 아니다. 점이 없으면 null |
| `trends.json` `end` | 요청 끝 날짜 `YYYY-MM-DD`. 점이 없으면 null 허용 |
| `trends.json` `last_period_partial` | bool. 마지막 period(주 시작일) + 6일이 `end` 보다 뒤면 true(마지막 주가 덜 찼다). `series` 가 비었으면 칸이 없어도 된다 |
| `trends.json` `checked` | 확인 날짜 `YYYY-MM-DD` |
| `trends.json` `series[].id` | `_topic`(기준) 또는 `products.json` 의 제품 id |
| `trends.json` `series[].sparse` | bool. 그 계열 점 개수가 기준(`_topic`) 점 개수의 절반 미만이면 true. 화면에는 「자료 부족」으로 표시한다. `series` 가 비었으면 칸이 없어도 된다 |
| `trends.json` `series[].points` | `{"period": YYYY-MM-DD, "ratio": 0~100}` 목록. period 는 오름차순이고 중복 금지. ratio 는 소수 넷째 자리까지 |
| `trends.json` `source_url` | `http(s)://` 로 시작. 기본값은 네이버 데이터랩 검색어 트렌드 |

빠진 주는 0 으로 채우지 않는다. 응답에 없는 주는 points 에서 뺀다. 그래서 `sparse` 계열은 구간 중간이 비어 있을 수 있다.

척도 맞추기 규칙(같은 척도 · 상대 지수):
1. 제품 그룹은 4개씩 묶고, 묶음마다 기준 계열을 맨 앞에 넣는다(요청 그룹 최대 5개).
2. 묶음마다 기준 계열 ratio 합을 구한다. 합은 **모든 묶음의 기준 계열에 공통으로 있는 period 만** 더한다. 공통 구간이 없거나 합이 0 이면 실패한다. 묶음 k 값에 (첫 묶음 합 ÷ 묶음 k 합)을 곱해 첫 묶음 척도로 맞춘다. 기준 계열 값은 첫 묶음 것만 쓴다.
3. 기준을 포함한 전체 최댓값이 100이 되도록 다시 맞추고 소수 넷째 자리로 반올림한다.

원본 응답 캐시(저장소 밖 `~/.cache/ai-glasses-portal/raw/naver_trend/<날짜>/`)는 `batch_<n>_<hash8>.json` 이름을 쓴다. `hash8` 은 묶음의 요청 바디(startDate · endDate · timeUnit · keywordGroups)를 `sort_keys` JSON 으로 만든 sha256 앞 8자다. 검색어나 기간이 바뀌면 새로 부른다. 응답이 JSON 객체가 아니거나 `results` 가 비면 캐시에 쓰지 않고 실패한다. 깨진 캐시 파일은 다시 부르지 않고 파일 경로를 알리며 실패한다. `trends.json` 은 임시 파일을 거쳐 교체한다.

`ratio` 는 실제 검색 횟수가 아니라 같은 기간 안의 상대 지수다. 화면에는 「상대 지수」라고 쓴다.
