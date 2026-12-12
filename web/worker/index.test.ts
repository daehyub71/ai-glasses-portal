// @vitest-environment node
// 제보 Worker 보안 시험(AC4 · T7-5). 가짜 D1 은 SQL 문장과 bind 인자를 기록한다.
import { beforeEach, describe, expect, it } from "vitest";

import { type Deps, handle, resetReportMemoryCache, type WorkerEnv } from "./index";
import type { D1Database, D1PreparedStatement, D1Result } from "./db";

const ORIGIN = "https://portal.test";
const TODAY = "2026-12-11";
const PRODUCTS = new Set(["ray-ban-meta", "even-g2"]);
const STORES = new Set(["gentle-monster-1a2b3c4d"]);

/** 가짜 캐시(Workers caches.default 모양). 키는 요청 URL. */
function fakeCache() {
  const store = new Map<string, Response>();
  return {
    async match(request: Request): Promise<Response | undefined> {
      return store.get(request.url)?.clone();
    },
    async put(request: Request, response: Response): Promise<void> {
      store.set(request.url, response.clone());
    },
  };
}

interface Call {
  sql: string;
  args: unknown[];
}

interface StoredRow {
  id: number;
  store_name: string;
  address: string;
  product_ids: string;
  action: string;
  visited_on: string;
  memo: string;
  pin_lat: number | null;
  pin_lng: number | null;
  store_id: string | null;
  status: string;
  created_at: string;
  ip_hash: string;
}

/** 메모리 D1. 문장 종류만 구분해 흉내 내고, 모든 호출(문장 · 인자)을 calls 에 남긴다.
 *  delay 를 주면 문장마다 비동기 지연을 넣어 동시 요청이 끼어들게 한다(실행 자체는 한 번에 한 문장). */
function fakeDb(options: { throws?: boolean; delay?: boolean } = {}) {
  const calls: Call[] = [];
  const reports: StoredRow[] = [];
  const rates = new Map<string, { day: string; ip_hash: string; n: number }>();
  let nextId = 1;

  function exec(sql: string, args: unknown[]): D1Result {
    if (options.throws) throw new Error("SQLITE_INTERNAL secret detail");
    calls.push({ sql, args: [...args] });
    if (sql.startsWith("INSERT INTO reports")) {
      const id = nextId++;
      reports.push({
        id,
        store_name: args[0] as string,
        address: args[1] as string,
        product_ids: args[2] as string,
        action: args[3] as string,
        visited_on: args[4] as string,
        memo: args[5] as string,
        pin_lat: args[6] as number | null,
        pin_lng: args[7] as number | null,
        store_id: args[8] as string | null,
        status: args[9] as string,
        created_at: args[10] as string,
        ip_hash: "",
      });
      return { results: [], success: true, meta: { last_row_id: id, changes: 1 } };
    }
    if (sql.startsWith("SELECT id, store_name")) {
      const [s1, s2, limit] = args as [string, string, number];
      const rows = reports
        .filter((r) => r.status === s1 || r.status === s2)
        .sort((a, b) => (a.created_at < b.created_at ? 1 : -1))
        .slice(0, limit)
        .map((r) => {
          const out: Record<string, unknown> = { ...r };
          delete out.ip_hash;
          return out;
        });
      return { results: rows, success: true, meta: {} };
    }
    if (sql.startsWith("DELETE FROM report_rate")) {
      let changes = 0;
      for (const [k, r] of rates) {
        if (r.day < (args[0] as string)) {
          rates.delete(k);
          changes += 1;
        }
      }
      return { results: [], success: true, meta: { changes } };
    }
    if (sql.startsWith("INSERT INTO report_rate")) {
      // 조건부 증가: 없으면 1로 넣고, 있으면 한도(args[2]) 아래일 때만 올린다. 바뀐 줄 수를 돌려준다.
      const [day, ipHash, limit] = args as [string, string, number];
      const key = `${day}|${ipHash}`;
      const cur = rates.get(key);
      if (!cur) {
        rates.set(key, { day, ip_hash: ipHash, n: 1 });
        return { results: [], success: true, meta: { changes: 1 } };
      }
      if (cur.n < limit) {
        cur.n += 1;
        return { results: [], success: true, meta: { changes: 1 } };
      }
      return { results: [], success: true, meta: { changes: 0 } };
    }
    throw new Error(`가짜 D1 이 모르는 문장: ${sql}`);
  }

  /** 문장 실행 전 비동기 지연(동시성 시험용). 실행 자체는 원자적이다. */
  async function pause(): Promise<void> {
    if (options.delay) await new Promise((r) => setTimeout(r, Math.random() * 3));
  }

  function stmt(sql: string): D1PreparedStatement {
    let bound: unknown[] = [];
    const s: D1PreparedStatement = {
      bind(...values: unknown[]) {
        bound = values;
        return s;
      },
      async first<T>() {
        await pause();
        const res = exec(sql, bound);
        return (res.results[0] as T | undefined) ?? null;
      },
      async all<T>() {
        await pause();
        const res = exec(sql, bound);
        return { ...res, results: res.results as T[] };
      },
      async run() {
        await pause();
        return exec(sql, bound);
      },
    };
    return s;
  }

  const db: D1Database = {
    prepare: (sql: string) => stmt(sql),
    async batch(statements: D1PreparedStatement[]) {
      const out: D1Result[] = [];
      for (const s of statements) out.push(await s.run());
      return out;
    },
  };

  return {
    db,
    calls,
    reports,
    seedReport(row: Partial<StoredRow>) {
      reports.push({
        id: nextId++,
        store_name: "시드 매장",
        address: "서울 강남구 테헤란로 152",
        product_ids: '["ray-ban-meta"]',
        action: "tried",
        visited_on: "2026-12-10",
        memo: "",
        pin_lat: null,
        pin_lng: null,
        store_id: null,
        status: "unverified",
        created_at: "2026-12-10T00:00:00.000Z",
        ip_hash: "seed",
        ...row,
      });
    },
    seedRate(day: string, ipHash: string, n: number) {
      rates.set(`${day}|${ipHash}`, { day, ip_hash: ipHash, n });
    },
    rateOf(day: string, ipHash: string): number | undefined {
      return rates.get(`${day}|${ipHash}`)?.n;
    },
    rateTotalRows(): number {
      return rates.size;
    },
    writes() {
      return calls.filter((c) => !c.sql.startsWith("SELECT")).length;
    },
    insertCount() {
      return calls.filter((c) => c.sql.startsWith("INSERT INTO reports")).length;
    },
    selectCount() {
      return calls.filter((c) => c.sql.startsWith("SELECT")).length;
    },
  };
}

interface FetchCall {
  url: string;
  body: string;
}

function fakeFetch(success: boolean | "throw", hostname = "portal.test") {
  const calls: FetchCall[] = [];
  const fn = async (url: string, init?: RequestInit): Promise<Response> => {
    calls.push({ url, body: String(init?.body ?? "") });
    if (success === "throw") throw new Error("network down");
    return new Response(JSON.stringify({ success, hostname }), { status: 200 });
  };
  return { fn, calls };
}

const ASSET_RESPONSE = "asset-body";
function fakeAssets() {
  const seen: string[] = [];
  return {
    seen,
    fetch: async (request: Request): Promise<Response> => {
      seen.push(new URL(request.url).pathname);
      return new Response(ASSET_RESPONSE, { status: 200 });
    },
  };
}

function validBody(overrides: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    store_name: "테스트 안경점",
    address: "서울 강남구 테헤란로 152 3층",
    product_ids: ["ray-ban-meta"],
    action: "tried",
    visited_on: "2026-12-10",
    memo: "",
    pin: null,
    store_id: null,
    turnstile_token: "tok-123",
    ...overrides,
  };
}

interface Setup {
  env: WorkerEnv;
  deps: Deps;
  db: ReturnType<typeof fakeDb>;
  turnstile: ReturnType<typeof fakeFetch>;
  assets: ReturnType<typeof fakeAssets>;
}

function setup(opts: {
  env?: Partial<WorkerEnv>;
  turnstile?: boolean | "throw";
  dbThrows?: boolean;
  dbDelay?: boolean;
  cache?: boolean;
} = {}): Setup {
  const db = fakeDb({ throws: opts.dbThrows, delay: opts.dbDelay });
  const turnstile = fakeFetch(opts.turnstile ?? true);
  const assets = fakeAssets();
  const env: WorkerEnv = {
    DB: db.db,
    ASSETS: assets,
    TURNSTILE_SECRET: "secret-value",
    RATE_SALT: "salt-value",
    PUBLISH_MODE: "immediate",
    ...opts.env,
  };
  const deps: Deps = {
    today: () => TODAY,
    fetch: turnstile.fn,
    productIds: PRODUCTS,
    storeIds: STORES,
    cache: opts.cache ? fakeCache() : undefined,
  };
  return { env, deps, db, turnstile, assets };
}

function post(
  body: unknown,
  headers: Record<string, string> = {},
  raw?: string,
): Request {
  const text = raw ?? JSON.stringify(body);
  return new Request(`${ORIGIN}/api/reports`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Origin: ORIGIN,
      "CF-Connecting-IP": "203.0.113.7",
      ...headers,
    },
    body: text,
  });
}

function get(): Request {
  return new Request(`${ORIGIN}/api/reports`, { method: "GET" });
}

async function errorOf(res: Response): Promise<{ error: string; field?: string; message: string }> {
  return (await res.json()) as { error: string; field?: string; message: string };
}

describe("제보 POST — 정상 경로", () => {
  it("worker_post_valid_returns_201_and_shows_in_get", async () => {
    const s = setup();
    const res = await handle(post(validBody()), s.env, s.deps);
    expect(res.status).toBe(201);
    expect(await res.json()).toEqual({ id: 1, status: "unverified" });
    expect(res.headers.get("Content-Type")).toBe("application/json; charset=utf-8");
    expect(res.headers.get("X-Content-Type-Options")).toBe("nosniff");

    const listed = await handle(get(), s.env, s.deps);
    expect(listed.status).toBe(200);
    const data = (await listed.json()) as { reports: Array<Record<string, unknown>> };
    expect(data.reports).toHaveLength(1);
    expect(data.reports[0]?.store_name).toBe("테스트 안경점");
    expect(data.reports[0]?.product_ids).toEqual(["ray-ban-meta"]);
    expect(data.reports[0]?.status).toBe("unverified");
  });

  it("worker_get_has_public_cache_and_no_internal_columns", async () => {
    const s = setup();
    await handle(post(validBody()), s.env, s.deps);
    const res = await handle(get(), s.env, s.deps);
    expect(res.headers.get("Cache-Control")).toBe("public, max-age=60, s-maxage=60");
    const text = await res.text();
    expect(text).not.toContain("ip_hash");
    expect(text).not.toContain("203.0.113.7");
    const row = (JSON.parse(text) as { reports: Array<Record<string, unknown>> }).reports[0];
    expect(Object.keys(row ?? {}).sort()).toEqual(
      [
        "action",
        "address",
        "created_at",
        "id",
        "memo",
        "pin",
        "product_ids",
        "status",
        "store_id",
        "store_name",
        "visited_on",
      ].sort(),
    );
  });

  it("worker_hold_mode_saves_pending_and_hides_from_get", async () => {
    const s = setup({ env: { PUBLISH_MODE: "hold" } });
    const res = await handle(post(validBody()), s.env, s.deps);
    expect(res.status).toBe(201);
    expect(await res.json()).toEqual({ id: 1, status: "pending" });
    expect(s.db.reports[0]?.status).toBe("pending");
    const data = (await (await handle(get(), s.env, s.deps)).json()) as { reports: unknown[] };
    expect(data.reports).toHaveLength(0);
  });

  it("worker_hidden_report_is_not_listed", async () => {
    const s = setup();
    s.db.seedReport({ status: "hidden", store_name: "숨긴 매장" });
    s.db.seedReport({ status: "confirmed", store_name: "확인된 매장" });
    const data = (await (await handle(get(), s.env, s.deps)).json()) as {
      reports: Array<{ store_name: string }>;
    };
    expect(data.reports.map((r) => r.store_name)).toEqual(["확인된 매장"]);
  });

  it("worker_pin_is_returned_as_object_or_null", async () => {
    const s = setup();
    await handle(post(validBody({ pin: { lat: 37.5, lng: 127.0 } })), s.env, s.deps);
    const data = (await (await handle(get(), s.env, s.deps)).json()) as {
      reports: Array<{ pin: unknown }>;
    };
    expect(data.reports[0]?.pin).toEqual({ lat: 37.5, lng: 127 });
  });
});

describe("제보 POST — 요청 검사 (순서: 메서드 → Origin → 형식 → 크기 → JSON → 내용)", () => {
  it("worker_other_origin_is_403_and_no_write", async () => {
    const s = setup();
    const req = post(validBody(), { Origin: "https://evil.test" });
    const res = await handle(req, s.env, s.deps);
    expect(res.status).toBe(403);
    expect((await errorOf(res)).error).toBe("bad_origin");
    expect(s.db.writes()).toBe(0);
  });

  it("worker_missing_origin_is_403", async () => {
    const s = setup();
    const req = new Request(`${ORIGIN}/api/reports`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(validBody()),
    });
    expect((await handle(req, s.env, s.deps)).status).toBe(403);
  });

  it("worker_text_plain_is_415", async () => {
    const s = setup();
    const res = await handle(post(validBody(), { "Content-Type": "text/plain" }), s.env, s.deps);
    expect(res.status).toBe(415);
    expect((await errorOf(res)).error).toBe("bad_content_type");
  });

  it("worker_5kb_body_is_413", async () => {
    const s = setup();
    const big = JSON.stringify(validBody({ memo: "가".repeat(5000) }));
    const res = await handle(post(null, {}, big), s.env, s.deps);
    expect(res.status).toBe(413);
    expect((await errorOf(res)).error).toBe("too_large");
    expect(s.db.writes()).toBe(0);
  });

  it("worker_broken_json_is_400", async () => {
    const s = setup();
    const res = await handle(post(null, {}, "{\"store_name\": "), s.env, s.deps);
    expect(res.status).toBe(400);
    expect((await errorOf(res)).error).toBe("invalid_json");
  });

  it("worker_unknown_product_is_400", async () => {
    const s = setup();
    const res = await handle(post(validBody({ product_ids: ["made-up"] })), s.env, s.deps);
    expect(res.status).toBe(400);
    const err = await errorOf(res);
    expect(err.error).toBe("invalid_field");
    expect(err.field).toBe("product_ids");
  });

  it("worker_four_products_is_400", async () => {
    const s = setup();
    const ids = ["ray-ban-meta", "even-g2", "ray-ban-meta", "even-g2"];
    const res = await handle(post(validBody({ product_ids: ids })), s.env, s.deps);
    expect(res.status).toBe(400);
    expect((await errorOf(res)).field).toBe("product_ids");
  });

  it("worker_future_date_is_400", async () => {
    const s = setup();
    const res = await handle(post(validBody({ visited_on: "2026-12-12" })), s.env, s.deps);
    expect(res.status).toBe(400);
    expect((await errorOf(res)).field).toBe("visited_on");
  });

  it("worker_pin_out_of_range_is_400", async () => {
    const s = setup();
    const res = await handle(post(validBody({ pin: { lat: 35.1, lng: 129 } })), s.env, s.deps);
    expect(res.status).toBe(400);
    expect((await errorOf(res)).field).toBe("pin");
  });

  it("worker_forbidden_content_is_400_with_field", async () => {
    const s = setup();
    const res = await handle(post(validBody({ memo: "카톡 010-1234-5678" })), s.env, s.deps);
    expect(res.status).toBe(400);
    const err = await errorOf(res);
    expect(err.error).toBe("forbidden_content");
    expect(err.field).toBe("memo");
  });

  it("worker_missing_turnstile_token_is_403_and_no_write", async () => {
    const s = setup();
    const body = validBody();
    delete body.turnstile_token;
    const res = await handle(post(body), s.env, s.deps);
    expect(res.status).toBe(403);
    expect((await errorOf(res)).error).toBe("turnstile_failed");
    expect(s.db.writes()).toBe(0);
  });

  it("worker_siteverify_rejects_is_403_and_no_write", async () => {
    const s = setup({ turnstile: false });
    const res = await handle(post(validBody()), s.env, s.deps);
    expect(res.status).toBe(403);
    expect((await errorOf(res)).error).toBe("turnstile_failed");
    expect(s.db.insertCount()).toBe(0);
  });

  it("worker_siteverify_network_error_is_403", async () => {
    const s = setup({ turnstile: "throw" });
    const res = await handle(post(validBody()), s.env, s.deps);
    expect(res.status).toBe(403);
    expect(s.db.insertCount()).toBe(0);
  });

  it("worker_siteverify_sends_secret_token_and_ip", async () => {
    const s = setup();
    await handle(post(validBody()), s.env, s.deps);
    expect(s.turnstile.calls).toHaveLength(1);
    const call = s.turnstile.calls[0];
    expect(call?.url).toBe("https://challenges.cloudflare.com/turnstile/v0/siteverify");
    expect(call?.body).toContain("secret-value");
    expect(call?.body).toContain("tok-123");
    expect(call?.body).toContain("203.0.113.7");
  });

  it("worker_missing_turnstile_secret_fails_closed_without_writes", async () => {
    const s = setup({ env: { TURNSTILE_SECRET: undefined } });
    const res = await handle(post(validBody()), s.env, s.deps);
    expect(res.status).toBe(403);
    expect(s.turnstile.calls).toHaveLength(0);
    expect(s.db.writes()).toBe(0);
  });

  it("worker_missing_rate_salt_is_503_and_no_write", async () => {
    const s = setup({ env: { RATE_SALT: undefined } });
    const res = await handle(post(validBody()), s.env, s.deps);
    expect(res.status).toBe(503);
    expect(s.db.insertCount()).toBe(0);
  });
});

describe("제보 POST — 횟수 제한", () => {
  it("worker_fourth_from_same_ip_is_429", async () => {
    const s = setup();
    for (let i = 0; i < 3; i++) {
      expect((await handle(post(validBody()), s.env, s.deps)).status).toBe(201);
    }
    const res = await handle(post(validBody()), s.env, s.deps);
    expect(res.status).toBe(429);
    expect((await errorOf(res)).error).toBe("rate_limited");
    expect(s.db.insertCount()).toBe(3);
  });

  it("worker_201st_overall_is_429_daily_cap", async () => {
    const s = setup();
    s.db.seedRate(TODAY, "*", 200);
    const res = await handle(post(validBody()), s.env, s.deps);
    expect(res.status).toBe(429);
    expect((await errorOf(res)).error).toBe("daily_cap");
    expect(s.db.insertCount()).toBe(0);
  });

  it("worker_rate_table_stores_hash_not_ip", async () => {
    const s = setup();
    await handle(post(validBody()), s.env, s.deps);
    const all = JSON.stringify(s.db.calls);
    expect(all).not.toContain("203.0.113.7");
    expect(s.db.calls.some((c) => c.sql.startsWith("INSERT INTO report_rate"))).toBe(true);
  });
});

describe("제보 POST — 주입 시험 (SQL · 꺾쇠)", () => {
  it("worker_sql_text_is_bound_not_concatenated", async () => {
    const s = setup();
    const payload = "'; DROP TABLE reports;--";
    const res = await handle(post(validBody({ store_name: payload })), s.env, s.deps);
    // 꺾쇠가 없고 길이 안이면 저장된다. 문자열은 bind 인자로만 간다.
    expect(res.status).toBe(201);
    expect(s.db.reports[0]?.store_name).toBe(payload);
    for (const c of s.db.calls) {
      expect(c.sql).not.toContain("DROP");
      expect(c.sql).not.toContain(payload);
    }
    expect(s.db.calls.some((c) => c.args.includes(payload))).toBe(true);
  });

  it("worker_html_tag_is_400_and_never_written", async () => {
    const s = setup();
    const res = await handle(
      post(validBody({ store_name: "<script>alert(1)</script>" })),
      s.env,
      s.deps,
    );
    expect(res.status).toBe(400);
    expect((await errorOf(res)).error).toBe("forbidden_content");
    expect(s.db.writes()).toBe(0);
  });
});

describe("제보 — DB 장애 · 메서드 · 경로", () => {
  it("worker_db_throw_is_503_without_internal_message", async () => {
    const s = setup({ dbThrows: true });
    const res = await handle(post(validBody()), s.env, s.deps);
    expect(res.status).toBe(503);
    const text = await res.text();
    expect(text).not.toContain("SQLITE");
    expect(text).not.toContain("secret detail");
    expect(JSON.parse(text).error).toBe("store_unavailable");
  });

  it("worker_put_is_405", async () => {
    const s = setup();
    const req = new Request(`${ORIGIN}/api/reports`, {
      method: "PUT",
      headers: { Origin: ORIGIN, "Content-Type": "application/json" },
      body: "{}",
    });
    expect((await handle(req, s.env, s.deps)).status).toBe(405);
  });

  it("worker_api_responses_carry_security_headers_including_errors", async () => {
    const s = setup();
    const ok = await handle(get(), s.env, s.deps);
    const bad = await handle(
      new Request(`${ORIGIN}/api/reports`, { method: "PUT", headers: { Origin: ORIGIN } }),
      s.env,
      s.deps,
    );
    for (const res of [ok, bad]) {
      expect(res.headers.get("Referrer-Policy")).toBe("no-referrer");
      expect(res.headers.get("X-Frame-Options")).toBe("DENY");
      expect(res.headers.get("Content-Security-Policy")).toBe(
        "default-src 'none'; frame-ancestors 'none'",
      );
      expect(res.headers.get("X-Content-Type-Options")).toBe("nosniff");
    }
    expect(ok.headers.get("Cache-Control")).toContain("max-age=60");
  });

  it("worker_root_is_passed_to_assets", async () => {
    const s = setup();
    const res = await handle(new Request(`${ORIGIN}/`), s.env, s.deps);
    expect(await res.text()).toBe(ASSET_RESPONSE);
    expect(s.assets.seen).toEqual(["/"]);
  });
});

describe("제보 POST — 원자적 횟수 제한 · 본문 · 캐시 · 보관 (M7 보안 보강)", () => {
  it("worker_same_ip_concurrent_20_gets_exactly_3_created", async () => {
    const s = setup({ dbDelay: true });
    const results = await Promise.all(
      Array.from({ length: 20 }, () => handle(post(validBody()), s.env, s.deps)),
    );
    const created = results.filter((r) => r.status === 201).length;
    const limited = results.filter((r) => r.status === 429).length;
    expect(created).toBe(3);
    expect(limited).toBe(17);
    expect(s.db.insertCount()).toBe(3);
  });

  it("worker_250_distinct_ips_gets_exactly_200_created", async () => {
    const s = setup({ dbDelay: true });
    const requests = Array.from({ length: 250 }, (_, i) =>
      handle(post(validBody(), { "CF-Connecting-IP": `198.51.100.${i % 250}.${i}` }), s.env, s.deps),
    );
    const results = await Promise.all(requests);
    expect(results.filter((r) => r.status === 201)).toHaveLength(200);
    expect(results.filter((r) => r.status === 429)).toHaveLength(50);
    expect(s.db.insertCount()).toBe(200);
  });

  it("worker_stream_without_content_length_stops_at_4kb_with_413", async () => {
    const s = setup();
    let pulled = 0;
    const chunk = new TextEncoder().encode("가".repeat(341)); // 약 1KB 조각
    const stream = new ReadableStream<Uint8Array>({
      pull(controller) {
        pulled += 1;
        if (pulled > 1000) {
          controller.close();
          return;
        }
        controller.enqueue(chunk);
      },
    });
    const req = new Request(`${ORIGIN}/api/reports`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Origin: ORIGIN,
        "CF-Connecting-IP": "203.0.113.7",
      },
      body: stream,
      duplex: "half",
    } as RequestInit);
    expect(req.headers.get("Content-Length")).toBeNull();
    const res = await handle(req, s.env, s.deps);
    expect(res.status).toBe(413);
    expect((await errorOf(res)).error).toBe("too_large");
    expect(pulled).toBeLessThan(10);
    expect(s.db.writes()).toBe(0);
  });

  it("worker_get_second_request_is_served_from_cache_without_db", async () => {
    const s = setup({ cache: true });
    s.db.seedReport({ store_name: "캐시 매장" });
    const first = await handle(get(), s.env, s.deps);
    expect(first.status).toBe(200);
    const before = s.db.selectCount();
    const second = await handle(get(), s.env, s.deps);
    expect(second.status).toBe(200);
    expect(s.db.selectCount()).toBe(before);
    expect(second.headers.get("Cache-Control")).toBe("public, max-age=60, s-maxage=60");
    expect((await second.json()) as { reports: unknown[] }).toHaveProperty("reports");
  });

  it("worker_hold_mode_returns_pending_id_and_status", async () => {
    const s = setup({ env: { PUBLISH_MODE: "hold" } });
    const res = await handle(post(validBody()), s.env, s.deps);
    expect(res.status).toBe(201);
    const body = (await res.json()) as { id: number; status: string };
    expect(typeof body.id).toBe("number");
    expect(body.status).toBe("pending");
  });

  it("worker_post_prunes_rate_rows_older_than_two_days", async () => {
    const s = setup();
    s.db.seedRate("2026-12-08", "old-ip-hash", 2);
    expect(s.db.rateOf("2026-12-08", "old-ip-hash")).toBe(2);
    await handle(post(validBody()), s.env, s.deps);
    expect(s.db.rateOf("2026-12-08", "old-ip-hash")).toBeUndefined();
  });

  it("worker_missing_client_ip_is_503_and_no_write", async () => {
    const s = setup();
    const res = await handle(post(validBody(), { "CF-Connecting-IP": "" }), s.env, s.deps);
    expect(res.status).toBe(503);
    expect((await errorOf(res)).error).toBe("store_unavailable");
    expect(s.db.insertCount()).toBe(0);
  });

  it("worker_unknown_store_id_is_400_invalid_field", async () => {
    const s = setup();
    const res = await handle(post(validBody({ store_id: "no-such-store" })), s.env, s.deps);
    expect(res.status).toBe(400);
    const body = await errorOf(res);
    expect(body.error).toBe("invalid_field");
    expect(body.field).toBe("store_id");
    expect(s.db.insertCount()).toBe(0);
  });

  it("worker_saves_cleaned_text_not_raw", async () => {
    const s = setup();
    const res = await handle(post(validBody({ store_name: "  가   나  ", memo: "줄\n바꿈" })), s.env, s.deps);
    expect(res.status).toBe(201);
    expect(s.db.reports[0]?.store_name).toBe("가 나");
    expect(s.db.reports[0]?.memo).toBe("줄 바꿈");
  });
});

// ---- 보안 보강(12-11): GET 캐시 우회 · 메모리 캐시 · Turnstile 호스트 · IPv6 횟수 ----
beforeEach(() => {
  resetReportMemoryCache();
});

describe("제보 GET — 쿼리 거절 · 메모리 캐시", () => {
  it("worker_get_with_query_string_is_400_and_no_db_read", async () => {
    const s = setup();
    const before = s.db.selectCount();
    const res = await handle(new Request(`${ORIGIN}/api/reports?x=1`, { method: "GET" }), s.env, s.deps);
    expect(res.status).toBe(400);
    expect(s.db.selectCount()).toBe(before);
  });

  it("worker_get_within_60s_reads_db_once", async () => {
    let now = 1_000_000;
    const s = setup();
    s.deps.now = () => now;
    await handle(get(), s.env, s.deps);
    const once = s.db.selectCount();
    now += 30_000;
    await handle(get(), s.env, s.deps);
    expect(s.db.selectCount()).toBe(once);
  });

  it("worker_get_after_61s_reads_db_again", async () => {
    let now = 1_000_000;
    const s = setup();
    s.deps.now = () => now;
    await handle(get(), s.env, s.deps);
    const once = s.db.selectCount();
    now += 61_000;
    await handle(get(), s.env, s.deps);
    expect(s.db.selectCount()).toBe(once + 1);
  });

  it("worker_post_clears_memory_cache_so_next_get_shows_new_report", async () => {
    const s = setup();
    await handle(get(), s.env, s.deps);
    const created = await handle(post(validBody({ store_name: "새 매장" })), s.env, s.deps);
    expect(created.status).toBe(201);
    const data = (await (await handle(get(), s.env, s.deps)).json()) as {
      reports: Array<{ store_name: string }>;
    };
    expect(data.reports.map((r) => r.store_name)).toContain("새 매장");
  });
});

describe("제보 POST — Turnstile 호스트 · IPv6 횟수", () => {
  it("worker_turnstile_hostname_mismatch_is_403_and_no_write", async () => {
    const s = setup();
    s.deps.fetch = fakeFetch(true, "evil.test").fn;
    const res = await handle(post(validBody()), s.env, s.deps);
    expect(res.status).toBe(403);
    expect(s.db.insertCount()).toBe(0);
  });

  it("worker_turnstile_missing_hostname_is_403", async () => {
    const s = setup();
    s.deps.fetch = async () => new Response(JSON.stringify({ success: true }), { status: 200 });
    const res = await handle(post(validBody()), s.env, s.deps);
    expect(res.status).toBe(403);
  });

  it("worker_ipv6_same_64_prefix_shares_the_daily_limit", async () => {
    const s = setup();
    const headers = (ip: string) => ({ "CF-Connecting-IP": ip });
    for (const ip of ["2001:db8::1", "2001:db8::2", "2001:db8:0:0:ffff::3"]) {
      const res = await handle(post(validBody(), headers(ip)), s.env, s.deps);
      expect(res.status).toBe(201);
    }
    const fourth = await handle(post(validBody(), headers("2001:db8:0:0:1::4")), s.env, s.deps);
    expect(fourth.status).toBe(429);
  });
});
