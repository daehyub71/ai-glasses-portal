// 제보 입력 검사 — 순수 함수. 형식 · 길이 · 날짜 · pin 범위 · 금지 내용을 본다.
import { cleanText, findForbidden, forbiddenMessage, type ReportTextField } from "../src/lib/reportRules";
import { shiftDay } from "./rate";

/** 방문 결과 네 가지. */
export const ACTIONS = ["tried", "bought", "displayed", "gone"] as const;
export type ReportAction = (typeof ACTIONS)[number];

/** 검사를 통과한 제보 값(턴스타일 토큰은 제외). */
export interface ReportInput {
  store_name: string;
  address: string;
  product_ids: string[];
  action: ReportAction;
  visited_on: string;
  memo: string;
  pin: { lat: number; lng: number } | null;
  store_id: string | null;
}

/** 검사에 필요한 바깥 값: 오늘(KST), 아는 제품 id 목록, 아는 매장 id 목록. */
export interface ValidateContext {
  today: string;
  productIds: ReadonlySet<string>;
  storeIds: ReadonlySet<string>;
}

/** 검사 실패. `field` 는 문제 칸 이름, `message` 는 한국어 한 줄. */
export interface ValidationFailure {
  ok: false;
  error: "invalid_field" | "forbidden_content";
  field: string;
  message: string;
}

export type ValidationResult = { ok: true; value: ReportInput } | ValidationFailure;

const LABELS: Record<string, string> = {
  body: "제보 내용",
  store_name: "매장 이름",
  address: "주소",
  product_ids: "제품",
  action: "방문 결과",
  visited_on: "방문 날짜",
  memo: "메모",
  pin: "위치",
  store_id: "매장 번호",
};

const PIN_LAT = { min: 36.85, max: 38.35 };
const PIN_LNG = { min: 126.3, max: 127.9 };
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const STORE_ID_RE = /^[a-z0-9-]{1,80}$/;

function fail(field: string, message: string): ValidationFailure {
  return { ok: false, error: "invalid_field", field, message };
}

type TextResult = { ok: true; text: string } | ValidationFailure;

/**
 * 글 칸 하나를 검사한다. 저장할 값은 cleanText 결과다(줄바꿈 · 탭은 공백, 연속 공백은 하나).
 * 금지 내용 판정은 reportRules 가 맡는다(폼과 같은 규칙).
 */
function readText(
  raw: unknown,
  field: ReportTextField,
  min: number,
  max: number,
  optional: boolean,
): TextResult {
  if (raw === undefined || raw === null) {
    if (optional) return { ok: true, text: "" };
    return fail(field, `${LABELS[field]} 을(를) 적어 주세요.`);
  }
  if (typeof raw !== "string") return fail(field, `${LABELS[field]} 형식이 맞지 않습니다.`);
  const text = cleanText(raw);
  const length = [...text].length;
  if (length < min || length > max) {
    return fail(field, `${LABELS[field]} 은(는) ${min}~${max}자로 적어 주세요.`);
  }
  const kind = findForbidden(text, field);
  if (kind !== null) {
    return { ok: false, error: "forbidden_content", field, message: forbiddenMessage(kind, field) };
  }
  return { ok: true, text };
}

/** 제보 입력 전체를 검사한다. 첫 번째 문제 칸에서 멈춘다. */
export function validateReport(input: unknown, ctx: ValidateContext): ValidationResult {
  if (typeof input !== "object" || input === null || Array.isArray(input)) {
    return fail("body", "제보 내용 형식이 맞지 않습니다.");
  }
  const body = input as Record<string, unknown>;

  const storeName = readText(body.store_name, "store_name", 2, 40, false);
  if (!storeName.ok) return storeName;
  const address = readText(body.address, "address", 4, 80, false);
  if (!address.ok) return address;
  const memo = readText(body.memo, "memo", 0, 1000, true);
  if (!memo.ok) return memo;

  const productIds = validateProductIds(body.product_ids, ctx.productIds);
  if (!productIds.ok) return productIds;

  if (typeof body.action !== "string" || !(ACTIONS as readonly string[]).includes(body.action)) {
    return fail("action", "방문 결과 형식이 맞지 않습니다.");
  }

  const visitedOn = validateVisitedOn(body.visited_on, ctx.today);
  if (!visitedOn.ok) return visitedOn;

  const pin = validatePin(body.pin);
  if (!pin.ok) return pin;

  const storeId = validateStoreId(body.store_id, ctx.storeIds);
  if (!storeId.ok) return storeId;

  return {
    ok: true,
    value: {
      store_name: storeName.text,
      address: address.text,
      product_ids: productIds.value,
      action: body.action as ReportAction,
      visited_on: visitedOn.value,
      memo: memo.text,
      pin: pin.value,
      store_id: storeId.value,
    },
  };
}

type Picked<T> = { ok: true; value: T } | ValidationFailure;

function validateProductIds(raw: unknown, known: ReadonlySet<string>): Picked<string[]> {
  if (!Array.isArray(raw) || raw.length < 1 || raw.length > 3) {
    return fail("product_ids", "제품은 1~3개 골라 주세요.");
  }
  const seen = new Set<string>();
  for (const id of raw) {
    if (typeof id !== "string" || !known.has(id)) {
      return fail("product_ids", "목록에 없는 제품이 있습니다.");
    }
    if (seen.has(id)) return fail("product_ids", "같은 제품을 두 번 고를 수 없습니다.");
    seen.add(id);
  }
  return { ok: true, value: raw as string[] };
}

function validateVisitedOn(raw: unknown, today: string): Picked<string> {
  if (typeof raw !== "string" || !DATE_RE.test(raw)) {
    return fail("visited_on", "방문 날짜는 YYYY-MM-DD 꼴이어야 합니다.");
  }
  const ms = Date.parse(`${raw}T00:00:00Z`);
  if (Number.isNaN(ms) || new Date(ms).toISOString().slice(0, 10) !== raw) {
    return fail("visited_on", "없는 날짜입니다.");
  }
  if (raw > today) return fail("visited_on", "오늘보다 뒤의 날짜는 쓸 수 없습니다.");
  if (raw < shiftDay(today, -180)) {
    return fail("visited_on", "180일 넘게 지난 날짜는 제보할 수 없습니다.");
  }
  return { ok: true, value: raw };
}

function validatePin(raw: unknown): Picked<{ lat: number; lng: number } | null> {
  if (raw === undefined || raw === null) return { ok: true, value: null };
  if (typeof raw !== "object" || Array.isArray(raw)) {
    return fail("pin", "위치 형식이 맞지 않습니다.");
  }
  const { lat, lng } = raw as Record<string, unknown>;
  if (typeof lat !== "number" || typeof lng !== "number" || !Number.isFinite(lat) || !Number.isFinite(lng)) {
    return fail("pin", "위치 형식이 맞지 않습니다.");
  }
  if (lat < PIN_LAT.min || lat > PIN_LAT.max || lng < PIN_LNG.min || lng > PIN_LNG.max) {
    return fail("pin", "위치는 수도권 안이어야 합니다.");
  }
  return { ok: true, value: { lat: round5(lat), lng: round5(lng) } };
}

function round5(value: number): number {
  return Math.round(value * 1e5) / 1e5;
}

function validateStoreId(raw: unknown, known: ReadonlySet<string>): Picked<string | null> {
  if (raw === undefined || raw === null) return { ok: true, value: null };
  if (typeof raw !== "string" || !STORE_ID_RE.test(raw)) {
    return fail("store_id", "매장 번호 형식이 맞지 않습니다.");
  }
  if (!known.has(raw)) return fail("store_id", "목록에 없는 매장입니다. 다시 골라 주세요.");
  return { ok: true, value: raw };
}
