// 제보 Worker 진입점. `/api/reports` 의 GET · POST 만 처리하고, 나머지는 정적 자산으로 넘긴다.
// 의존(오늘 날짜 · fetch · 제품 목록)은 handle() 인자로 주입해 테스트한다.
import productIdList from "./generated/product_ids.json";
import storeIdList from "./generated/store_ids.json";
import { type D1Database, insertReport, listVisibleReports, pruneRate, reserveRate } from "./db";
import { DAILY_LIMIT_PER_IP, DAILY_LIMIT_TOTAL, hashIp, ipRateKey, kstDate, shiftDay } from "./rate";
import { validateReport } from "./validate";

/** 본문 상한(바이트). 계약: 4KB 이하. */
const MAX_BODY_BYTES = 4096;
/** 공개 목록 상한. 계약: 최신순 최대 300. */
const LIST_LIMIT = 300;
/** GET 응답 캐시 시간(초). 계약: 60초. */
const CACHE_SECONDS = 60;
/** 전체 횟수 줄의 키(IP 해시와 겹치지 않도록 해시 꼴이 아닌 글자). */
const TOTAL_RATE_KEY = "*";
const TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify";
const LIST_HEADERS: Record<string, string> = {
  "Cache-Control": `public, max-age=${CACHE_SECONDS}, s-maxage=${CACHE_SECONDS}`,
};
const JSON_HEADERS: Record<string, string> = {
  "Content-Type": "application/json; charset=utf-8",
  "X-Content-Type-Options": "nosniff",
};

/** Worker 환경 바인딩(필요한 칸만). 비밀값은 `wrangler secret` 으로 넣는다. */
export interface WorkerEnv {
  DB?: D1Database;
  ASSETS?: { fetch(request: Request): Promise<Response> };
  TURNSTILE_SECRET?: string;
  RATE_SALT?: string;
  PUBLISH_MODE?: string;
}

/** GET 응답 캐시(Workers `caches.default` 모양). 없으면 캐시 없이 DB 를 읽는다. */
export interface ReportCache {
  match(request: Request): Promise<Response | undefined>;
  put(request: Request, response: Response): Promise<void>;
}

/** 바깥 의존: 오늘(KST) 날짜, fetch, 아는 제품 id, 아는 매장 id, 선택적 캐시, 선택적 시계(밀리초). */
export interface Deps {
  today: () => string;
  fetch: (url: string, init?: RequestInit) => Promise<Response>;
  productIds: ReadonlySet<string>;
  storeIds: ReadonlySet<string>;
  cache?: ReportCache;
  now?: () => number;
}

/**
 * 모듈 수준 GET 메모리 캐시: 응답 본문과 만든 시각(밀리초).
 * workers.dev 에서는 `caches.default` 가 효과가 없어 이것을 먼저 본다.
 */
let memoryCache: { body: string; at: number } | null = null;
/** 메모리 캐시 세대. 제보 저장 때 올리고, 읽는 중 세대가 바뀌었으면 오래된 결과를 캐시에 넣지 않는다. */
let memoryGeneration = 0;

/** 메모리 캐시를 비운다(새 제보 저장 뒤 · 시험에서 쓴다). */
export function resetReportMemoryCache(): void {
  memoryCache = null;
  memoryGeneration += 1;
}

function json(status: number, body: unknown, extra: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), { status, headers: { ...JSON_HEADERS, ...extra } });
}

function failure(status: number, error: string, message: string, field?: string): Response {
  return json(status, field ? { error, message, field } : { error, message });
}

/** 정적 자산 전달. 바인딩이 없으면 404. */
function passToAssets(request: Request, env: WorkerEnv): Promise<Response> {
  if (!env.ASSETS) return Promise.resolve(new Response("Not Found", { status: 404 }));
  return env.ASSETS.fetch(request);
}

/**
 * Turnstile 확인. 네트워크 오류 · 실패 응답은 모두 실패(false)로 본다.
 * 성공이어도 응답의 hostname 이 요청 host(`expectedHost`, Origin 검사와 같은 기준)와 다르면 실패다.
 * 시험 키(hostname 이 example.com)를 쓰는 개발 모드는 없으므로 건너뛰는 경로도 두지 않는다.
 */
async function verifyTurnstile(
  fetchFn: Deps["fetch"],
  secret: string,
  token: string,
  ip: string,
  expectedHost: string,
): Promise<boolean> {
  try {
    const res = await fetchFn(TURNSTILE_VERIFY_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ secret, response: token, remoteip: ip }),
    });
    const data = (await res.json()) as { success?: unknown; hostname?: unknown };
    return data.success === true && data.hostname === expectedHost;
  } catch {
    return false;
  }
}

/**
 * 본문을 스트림으로 읽되 상한을 넘는 순간 멈춘다(Content-Length 가 없거나 거짓이어도).
 * 상한을 넘으면 `null`.
 */
async function readBodyLimited(request: Request, max: number): Promise<string | null> {
  if (request.body === null) return "";
  const reader = request.body.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    total += value.byteLength;
    if (total > max) {
      await reader.cancel().catch(() => undefined);
      return null;
    }
    chunks.push(value);
  }
  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return new TextDecoder().decode(bytes);
}

async function getReports(env: WorkerEnv): Promise<Response> {
  if (!env.DB) return failure(503, "store_unavailable", "잠시 뒤 다시 시도해 주세요.");
  try {
    const rows = await listVisibleReports(env.DB, LIST_LIMIT);
    const reports = rows.map((r) => ({
      id: r.id,
      store_name: r.store_name,
      address: r.address,
      product_ids: JSON.parse(r.product_ids) as string[],
      action: r.action,
      visited_on: r.visited_on,
      memo: r.memo,
      pin:
        r.pin_lat !== null && r.pin_lng !== null ? { lat: r.pin_lat, lng: r.pin_lng } : null,
      store_id: r.store_id,
      status: r.status,
      created_at: r.created_at,
    }));
    return json(200, { reports }, LIST_HEADERS);
  } catch {
    return failure(503, "store_unavailable", "잠시 뒤 다시 시도해 주세요.");
  }
}

async function postReport(request: Request, env: WorkerEnv, deps: Deps): Promise<Response> {
  // 1. Origin: 요청 host 와 같은 출처만
  const origin = request.headers.get("Origin");
  if (origin === null || origin !== new URL(request.url).origin) {
    return failure(403, "bad_origin", "같은 사이트에서만 제보할 수 있습니다.");
  }

  // 2. Content-Type
  const mime = (request.headers.get("Content-Type") ?? "").split(";")[0]?.trim().toLowerCase();
  if (mime !== "application/json") {
    return failure(415, "bad_content_type", "제보는 JSON 으로 보내 주세요.");
  }

  // 3. 크기: 읽기 전에 Content-Length, 읽은 뒤 실제 바이트
  const declared = Number(request.headers.get("Content-Length"));
  if (Number.isFinite(declared) && declared > MAX_BODY_BYTES) {
    return failure(413, "too_large", "제보 내용이 너무 큽니다.");
  }
  const text = await readBodyLimited(request, MAX_BODY_BYTES);
  if (text === null) {
    return failure(413, "too_large", "제보 내용이 너무 큽니다.");
  }

  // 4. JSON
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    return failure(400, "invalid_json", "JSON 형식이 맞지 않습니다.");
  }

  // 5. 내용 검사
  const today = deps.today();
  const checked = validateReport(parsed, {
    today,
    productIds: deps.productIds,
    storeIds: deps.storeIds,
  });
  if (!checked.ok) {
    return failure(400, checked.error, checked.message, checked.field);
  }

  // 6. Turnstile — 비밀값이 없으면 닫힌 쪽으로 실패. IP 가 없으면 횟수를 셀 수 없으니 닫힌 쪽(503).
  const ip = request.headers.get("CF-Connecting-IP") ?? "";
  if (ip === "") {
    return failure(503, "store_unavailable", "잠시 뒤 다시 시도해 주세요.");
  }
  const token = (parsed as { turnstile_token?: unknown }).turnstile_token;
  if (!env.TURNSTILE_SECRET || typeof token !== "string" || token === "") {
    return failure(403, "turnstile_failed", "확인에 실패했습니다. 새로고침 뒤 다시 시도해 주세요.");
  }
  const expectedHost = new URL(request.url).hostname;
  if (!(await verifyTurnstile(deps.fetch, env.TURNSTILE_SECRET, token, ip, expectedHost))) {
    return failure(403, "turnstile_failed", "확인에 실패했습니다. 새로고침 뒤 다시 시도해 주세요.");
  }

  // 7. 횟수 제한 — 조건부 증가를 먼저 한다(확인 뒤 증가는 동시 요청에 뚫린다).
  //    IP 줄(3건) → 전체 줄(200건) 순서. 저장하는 것은 IP 해시뿐.
  if (!env.RATE_SALT || !env.DB) {
    return failure(503, "store_unavailable", "잠시 뒤 다시 시도해 주세요.");
  }
  try {
    await pruneRate(env.DB, shiftDay(today, -1));
    // IPv6 는 앞 /64 로 묶어 셈한다(주소를 바꿔 한도를 넘지 못하게).
    const ipHash = await hashIp(ipRateKey(ip), today, env.RATE_SALT);
    if (!(await reserveRate(env.DB, today, ipHash, DAILY_LIMIT_PER_IP))) {
      return failure(429, "rate_limited", "오늘은 이 기기에서 세 건까지 제보할 수 있습니다.");
    }
    // 여기서 막히면 IP 칸은 이미 올라간 상태다 — 저장 실패와 마찬가지로 되돌리지 않는다.
    if (!(await reserveRate(env.DB, today, TOTAL_RATE_KEY, DAILY_LIMIT_TOTAL))) {
      return failure(429, "daily_cap", "오늘 제보가 가득 찼습니다. 내일 다시 시도해 주세요.");
    }
  } catch {
    return failure(503, "store_unavailable", "잠시 뒤 다시 시도해 주세요.");
  }

  // 8. 저장 — 값은 cleanText 를 거친 검사 결과
  const v = checked.value;
  const status = env.PUBLISH_MODE === "hold" ? "pending" : "unverified";
  try {
    const id = await insertReport(env.DB, {
      store_name: v.store_name,
      address: v.address,
      product_ids: v.product_ids,
      action: v.action,
      visited_on: v.visited_on,
      memo: v.memo,
      pin: v.pin,
      store_id: v.store_id,
      status,
      created_at: new Date().toISOString(),
    });
    // 새 제보가 바로 보이도록 메모리 캐시를 비운다.
    resetReportMemoryCache();
    return json(201, { id, status });
  } catch {
    return failure(503, "store_unavailable", "잠시 뒤 다시 시도해 주세요.");
  }
}

/**
 * GET: 메모리 캐시(60초) → `caches.default` → D1 순서로 본다. 200 만 캐시에 넣는다
 * (캐시 실패는 응답을 막지 않는다). 캐시 키는 호출자가 준 고정 요청(origin + 경로)이다.
 */
async function getWithCache(cacheKey: Request, env: WorkerEnv, deps: Deps): Promise<Response> {
  const now = (deps.now ?? Date.now)();
  if (memoryCache !== null && now - memoryCache.at < CACHE_SECONDS * 1000) {
    return new Response(memoryCache.body, {
      status: 200,
      headers: { ...JSON_HEADERS, ...LIST_HEADERS },
    });
  }
  if (deps.cache) {
    const hit = await deps.cache.match(cacheKey).catch(() => undefined);
    if (hit) return hit;
  }
  const generation = memoryGeneration;
  const res = await getReports(env);
  if (res.status === 200) {
    if (generation === memoryGeneration) {
      memoryCache = { body: await res.clone().text(), at: now };
    }
    if (deps.cache) {
      await deps.cache.put(cacheKey, res.clone()).catch(() => undefined);
    }
  }
  return res;
}

/** `/api/*` 응답에 붙이는 보안 헤더(정상 · 오류 모두). 정적 자산은 `public/_headers` 가 맡는다. */
const API_SECURITY_HEADERS: Record<string, string> = {
  "Referrer-Policy": "no-referrer",
  "X-Frame-Options": "DENY",
  "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
};

/** 응답을 새 Response 로 감싸 보안 헤더를 더한다(캐시에서 온 응답은 헤더가 굳어 있을 수 있어 복사한다). 기존 Cache-Control 은 그대로 둔다. */
function withApiSecurityHeaders(res: Response): Response {
  const headers = new Headers(res.headers);
  for (const [name, value] of Object.entries(API_SECURITY_HEADERS)) {
    headers.set(name, value);
  }
  return new Response(res.body, { status: res.status, statusText: res.statusText, headers });
}

/** 요청 처리 본체. 테스트는 이 함수를 직접 부른다. */
export async function handle(request: Request, env: WorkerEnv, deps: Deps): Promise<Response> {
  const url = new URL(request.url);
  if (url.pathname !== "/api/reports") return passToAssets(request, env);
  if (request.method === "GET") {
    // 쿼리 문자열은 받지 않는다(캐시 우회 · 임의 URL 로 D1 을 읽게 하는 것을 막는다).
    if (url.search !== "") {
      return withApiSecurityHeaders(failure(400, "bad_query", "쿼리 문자열은 받지 않습니다."));
    }
    const cacheKey = new Request(`${url.origin}/api/reports`);
    return withApiSecurityHeaders(await getWithCache(cacheKey, env, deps));
  }
  if (request.method === "POST") return withApiSecurityHeaders(await postReport(request, env, deps));
  return withApiSecurityHeaders(failure(405, "method_not_allowed", "지원하지 않는 요청 방법입니다."));
}

/** 실행 환경의 `caches.default`. 없으면(테스트 · 로컬) undefined. */
function defaultCache(): ReportCache | undefined {
  const g = globalThis as { caches?: { default?: ReportCache } };
  return g.caches?.default;
}

const worker = {
  async fetch(request: Request, env: WorkerEnv): Promise<Response> {
    return handle(request, env, {
      today: () => kstDate(new Date()),
      fetch: (url, init) => fetch(url, init),
      productIds: new Set(productIdList),
      storeIds: new Set(storeIdList),
      cache: defaultCache(),
    });
  },
};

export default worker;
