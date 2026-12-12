// 매장 제보 규칙: 제보 줄 읽기(서버 응답을 믿지 않고 다시 검사), 폼 미리 검사, 오류 문구, 표시 필터.
// 형식 · 길이 · 금지 내용 규칙은 worker 계약(GET · POST /api/reports)과 같은 값을 쓴다.
import productsJson from "@/data/products.json";

import { cleanText, findForbidden, forbiddenMessage, type ReportTextField } from "./reportRules";

/** 제보 행동: 써 볼 수 있었다 · 살 수 있었다 · 진열만 있었다 · 이제 없다. */
export const ACTIONS = ["tried", "bought", "displayed", "gone"] as const;
export type ReportAction = (typeof ACTIONS)[number];

/** 서버 상태: 확인 전(미확인) · 확인됨. */
export type ReportStatus = "unverified" | "confirmed";

/** 수도권 범위 (계약: lat 36.85~38.35 · lng 126.30~127.90). */
export const PIN_BOUNDS = { latMin: 36.85, latMax: 38.35, lngMin: 126.3, lngMax: 127.9 } as const;

/** 매장 이름 · 주소 · 한마디 길이 (계약). */
const NAME_MIN = 2;
const NAME_MAX = 40;
const ADDRESS_MIN = 4;
const ADDRESS_MAX = 80;
const MEMO_MAX = 1000;
/** 다녀온 날은 최근 180일 안만. */
const VISIT_WINDOW_DAYS = 180;
const PRODUCT_MAX = 3;

/** 제보 위치 한 점. */
export interface ReportPin {
  lat: number;
  lng: number;
}

/** GET /api/reports 응답의 한 줄. */
export interface Report {
  id: number;
  store_name: string;
  address: string;
  product_ids: string[];
  action: ReportAction;
  visited_on: string;
  memo: string;
  pin: ReportPin | null;
  store_id: string | null;
  status: ReportStatus;
  created_at: string;
}

/** 폼이 쓰는 제보 내용 (turnstile 토큰 제외). */
export interface ReportDraft {
  store_name: string;
  address: string;
  product_ids: string[];
  action: ReportAction;
  visited_on: string;
  memo: string;
  pin?: ReportPin;
  store_id?: string;
}

/** POST /api/reports 본문. */
export interface ReportInput extends ReportDraft {
  turnstile_token: string;
}

/** 칸 이름. 오류 문구를 칸마다 붙일 때 쓴다. */
export type ReportField = "store_name" | "address" | "product_ids" | "action" | "visited_on" | "memo" | "pin" | "store_id";

/** 칸별 한국어 오류 문구. 비어 있으면 통과. */
export type ReportErrors = Partial<Record<ReportField, string>>;

/** 행동 글자. */
export const ACTION_LABEL: Record<ReportAction, string> = {
  tried: "써 볼 수 있었다",
  bought: "살 수 있었다",
  displayed: "진열만 있었다",
  gone: "이제 없다",
};

/** 서버 오류 code → 한국어 안내. */
const ERROR_MESSAGE: Record<string, string> = {
  invalid_json: "보낸 내용을 읽지 못했습니다. 페이지를 새로고침한 뒤 다시 써 주세요.",
  invalid_field: "입력한 칸을 다시 확인해 주세요.",
  forbidden_content: "링크 · 전화번호 · 메일 주소 · 꺾쇠(< >)는 넣을 수 없습니다.",
  bad_origin: "이 사이트에서 직접 보내 주세요.",
  turnstile_failed: "자동 입력 방지 확인이 끝나지 않았습니다. 다시 확인해 주세요.",
  too_large: "내용이 너무 깁니다. 줄여서 다시 보내 주세요.",
  bad_content_type: "보내는 형식이 맞지 않습니다. 페이지를 새로고침해 주세요.",
  rate_limited: "오늘은 이 기기에서 더 올릴 수 없습니다(하루 3건). 내일 다시 올려 주세요.",
  daily_cap: "오늘은 제보를 더 받지 않습니다. 내일 다시 올려 주세요.",
  store_unavailable: "지금은 제보를 받을 수 없습니다. 잠시 뒤 다시 시도해 주세요.",
};
const FALLBACK_MESSAGE = "잠시 뒤 다시 시도해 주세요.";

/** 서버 오류 code 를 한국어 한 줄로. 모르는 code 는 일반 문구. */
export function errorMessage(code: string): string {
  return Object.prototype.hasOwnProperty.call(ERROR_MESSAGE, code) ? ERROR_MESSAGE[code] : FALLBACK_MESSAGE;
}

/** 글자 수(코드 포인트 기준). 한글 한 글자는 1. */
export function charLength(text: string): number {
  return Array.from(text).length;
}

/** 서울 날짜 YYYY-MM-DD. 계약의 「오늘(KST)」 기준. */
export function kstToday(now: Date = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Seoul",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(now);
}

/** YYYY-MM-DD 이고 실제 있는 날짜인지. */
export function isIsoDate(text: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(text)) return false;
  const [y, m, d] = text.split("-").map(Number);
  const date = new Date(Date.UTC(y, m - 1, d));
  return date.getUTCFullYear() === y && date.getUTCMonth() === m - 1 && date.getUTCDate() === d;
}

/** YYYY-MM-DD 에 날 수를 더한다. 형식이 틀리면 null. */
export function shiftDays(iso: string, days: number): string | null {
  if (!isIsoDate(iso)) return null;
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d + days)).toISOString().slice(0, 10);
}

/** 위치를 소수 5자리로 반올림 (계약). */
export function roundPin(value: number): number {
  return Math.round(value * 1e5) / 1e5;
}

/** 수도권 범위 안인지. */
export function isInCapitalArea(pin: ReportPin): boolean {
  return (
    Number.isFinite(pin.lat) &&
    Number.isFinite(pin.lng) &&
    pin.lat >= PIN_BOUNDS.latMin &&
    pin.lat <= PIN_BOUNDS.latMax &&
    pin.lng >= PIN_BOUNDS.lngMin &&
    pin.lng <= PIN_BOUNDS.lngMax
  );
}

/** 글 칸 하나를 검사한다: cleanText 한 뒤 길이 범위 + 금지 내용(reportRules, Worker 와 같은 규칙). */
function checkText(text: string, min: number, max: number, lengthMessage: string, field: ReportTextField): string | undefined {
  const cleaned = cleanText(text);
  const len = charLength(cleaned);
  if (len < min || len > max) return lengthMessage;
  const kind = findForbidden(cleaned, field);
  return kind === null ? undefined : forbiddenMessage(kind, field);
}

/**
 * 폼 값을 계약 규칙대로 검사한다. 칸마다 한국어 오류 문구를 돌려준다(없으면 빈 객체).
 * `today` 는 YYYY-MM-DD (KST), `productIds` 는 아는 제품 id 목록.
 */
export function validateDraft(
  draft: ReportDraft,
  opts: { today: string; productIds: readonly string[] | ReadonlySet<string> },
): ReportErrors {
  const known = opts.productIds instanceof Set ? (opts.productIds as ReadonlySet<string>) : new Set(opts.productIds);
  const errors: ReportErrors = {};

  const storeName = checkText(
    draft.store_name,
    NAME_MIN,
    NAME_MAX,
    `매장 이름은 ${NAME_MIN}~${NAME_MAX}자로 써 주세요.`,
    "store_name",
  );
  if (storeName) errors.store_name = storeName;

  const address = checkText(
    draft.address,
    ADDRESS_MIN,
    ADDRESS_MAX,
    `주소는 ${ADDRESS_MIN}~${ADDRESS_MAX}자로 써 주세요.`,
    "address",
  );
  if (address) errors.address = address;

  const count = draft.product_ids.length;
  if (count < 1 || count > PRODUCT_MAX) {
    errors.product_ids = `제품은 1~${PRODUCT_MAX}개 골라 주세요.`;
  } else if (!draft.product_ids.every((id) => known.has(id))) {
    errors.product_ids = "목록에 없는 제품이 있습니다. 다시 골라 주세요.";
  }

  if (!(ACTIONS as readonly string[]).includes(draft.action)) {
    errors.action = "무엇을 할 수 있었는지 하나 골라 주세요.";
  }

  const earliest = shiftDays(opts.today, -VISIT_WINDOW_DAYS);
  if (!isIsoDate(draft.visited_on)) {
    errors.visited_on = "다녀온 날을 골라 주세요.";
  } else if (draft.visited_on > opts.today) {
    errors.visited_on = "다녀온 날은 오늘 이전으로 골라 주세요.";
  } else if (earliest !== null && draft.visited_on < earliest) {
    errors.visited_on = `최근 ${VISIT_WINDOW_DAYS}일 안에 다녀온 곳만 받습니다.`;
  }

  const memo = cleanText(draft.memo);
  if (charLength(memo) > MEMO_MAX) {
    errors.memo = `한마디는 ${MEMO_MAX}자 이내로 써 주세요.`;
  } else if (memo !== "") {
    const kind = findForbidden(memo, "memo");
    if (kind !== null) errors.memo = forbiddenMessage(kind, "memo");
  }

  if (draft.pin !== undefined && !isInCapitalArea(draft.pin)) {
    errors.pin = "위치는 수도권 안에서 찍어 주세요.";
  }

  if (draft.store_id !== undefined && !/^[a-z0-9-]{1,80}$/.test(draft.store_id)) {
    errors.store_id = "매장 정보를 다시 확인해 주세요.";
  }

  return errors;
}

// 서버 응답 다시 검사에 쓰는 기본 제품 id 목록 (제품 자료).
const DEFAULT_PRODUCT_IDS: ReadonlySet<string> = new Set((productsJson as { id: string }[]).map((p) => p.id));

/** 응답 줄 하나를 검사한다. 어긋나면 null. 모르는 제품 id 는 뺀다(남는 제품이 없으면 줄 버림). */
function readRow(raw: unknown, known: ReadonlySet<string>): Report | null {
  if (typeof raw !== "object" || raw === null) return null;
  const r = raw as Record<string, unknown>;

  const id = r.id;
  if (typeof id !== "number" || !Number.isInteger(id) || id <= 0) return null;

  const text = (value: unknown, min: number, max: number): string | null => {
    if (typeof value !== "string") return null;
    const len = charLength(value);
    return len >= min && len <= max ? value : null;
  };
  const storeName = text(r.store_name, 1, NAME_MAX);
  const address = text(r.address, 1, ADDRESS_MAX);
  const memo = text(r.memo, 0, MEMO_MAX);
  const createdAt = text(r.created_at, 1, 40);
  if (storeName === null || address === null || memo === null || createdAt === null) return null;
  // 저장된 글도 다시 정리하고 검사한다. 금지 내용이 남아 있으면 줄을 버린다.
  const cleaned = [
    ["store_name", cleanText(storeName)],
    ["address", cleanText(address)],
    ["memo", cleanText(memo)],
  ] as const;
  for (const [field, value] of cleaned) {
    if (value !== "" && findForbidden(value, field) !== null) return null;
  }
  const storeNameClean = cleaned[0][1];
  const addressClean = cleaned[1][1];
  const memoClean = cleaned[2][1];

  if (!Array.isArray(r.product_ids) || r.product_ids.length > PRODUCT_MAX) return null;
  const productIds = r.product_ids.filter((x): x is string => typeof x === "string" && known.has(x));
  if (productIds.length === 0) return null;

  if (typeof r.action !== "string" || !(ACTIONS as readonly string[]).includes(r.action)) return null;
  if (typeof r.visited_on !== "string" || !isIsoDate(r.visited_on)) return null;

  let pin: ReportPin | null = null;
  if (r.pin !== null && r.pin !== undefined) {
    const p = r.pin as Record<string, unknown>;
    if (typeof p !== "object" || typeof p.lat !== "number" || typeof p.lng !== "number") return null;
    if (!isInCapitalArea({ lat: p.lat, lng: p.lng })) return null;
    pin = { lat: p.lat, lng: p.lng };
  }

  let storeId: string | null = null;
  if (r.store_id !== null && r.store_id !== undefined) {
    if (typeof r.store_id !== "string" || !/^[a-z0-9-]{1,80}$/.test(r.store_id)) return null;
    storeId = r.store_id;
  }

  if (r.status !== "unverified" && r.status !== "confirmed") return null;

  return {
    id,
    store_name: storeNameClean,
    address: addressClean,
    product_ids: productIds,
    action: r.action as ReportAction,
    visited_on: r.visited_on,
    memo: memoClean,
    pin,
    store_id: storeId,
    status: r.status,
    created_at: createdAt,
  };
}

/**
 * GET /api/reports 응답을 읽는다. 서버 응답을 믿지 않고 칸마다 다시 검사해, 어긋난 줄은 버린다.
 * 응답 모양이 아예 다르면 빈 목록. `productIds` 를 주지 않으면 제품 자료의 id 를 쓴다.
 */
export function parseReports(
  json: unknown,
  productIds: ReadonlySet<string> | readonly string[] = DEFAULT_PRODUCT_IDS,
): Report[] {
  if (typeof json !== "object" || json === null) return [];
  const list = (json as { reports?: unknown }).reports;
  if (!Array.isArray(list)) return [];
  const known = productIds instanceof Set ? (productIds as ReadonlySet<string>) : new Set(productIds);
  const rows: Report[] = [];
  for (const raw of list) {
    const row = readRow(raw, known);
    if (row !== null) rows.push(row);
  }
  return rows;
}

/**
 * 제보 목록을 제품 · 글자로 거른다. 제품을 고르면 그 제품이 든 제보만,
 * 글자는 매장 이름 · 주소에서 찾는다(대소문자 무시).
 */
export function filterReports(
  reports: readonly Report[],
  opts: { productId: string | null; query: string },
): Report[] {
  const q = opts.query.trim().toLowerCase();
  return reports.filter((report) => {
    if (opts.productId !== null && !report.product_ids.includes(opts.productId)) return false;
    if (q === "") return true;
    return report.store_name.toLowerCase().includes(q) || report.address.toLowerCase().includes(q);
  });
}
