// D1 접근 — 필요한 만큼만 선언한 D1 형과 질의 함수. 모든 SQL 은 bind 로 값을 넣는다.

/** D1 질의 결과(필요한 칸만). */
export interface D1Result<T = Record<string, unknown>> {
  results: T[];
  success: boolean;
  meta: { last_row_id?: number; changes?: number };
}

/** 준비된 문장 하나. */
export interface D1PreparedStatement {
  bind(...values: unknown[]): D1PreparedStatement;
  first<T = Record<string, unknown>>(): Promise<T | null>;
  all<T = Record<string, unknown>>(): Promise<D1Result<T>>;
  run(): Promise<D1Result>;
}

/** D1 데이터베이스 바인딩. */
export interface D1Database {
  prepare(query: string): D1PreparedStatement;
  batch(statements: D1PreparedStatement[]): Promise<D1Result[]>;
}

/** 목록 응답 한 줄 — DB 칸 그대로(pin 은 두 칸, product_ids 는 JSON 글). */
export interface ReportRow {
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
}

/** 새 제보 한 줄(저장 직전 값). */
export interface NewReport {
  store_name: string;
  address: string;
  product_ids: string[];
  action: string;
  visited_on: string;
  memo: string;
  pin: { lat: number; lng: number } | null;
  store_id: string | null;
  status: "pending" | "unverified";
  created_at: string;
}

const INSERT_REPORT =
  "INSERT INTO reports (store_name, address, product_ids, action, visited_on, memo, pin_lat, pin_lng, store_id, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)";
const PRUNE_RATE = "DELETE FROM report_rate WHERE day < ?";
/**
 * 횟수 예약(원자적): 줄이 없으면 1로 넣고, 있으면 한도(n < ?) 아래일 때만 올린다.
 * 바뀐 줄이 0 이면 한도에 찬 것이다. 검사와 증가가 한 문장이라 동시 요청이 한도를 넘지 못한다.
 */
const RESERVE_RATE =
  "INSERT INTO report_rate (day, ip_hash, n) VALUES (?, ?, 1) ON CONFLICT(day, ip_hash) DO UPDATE SET n = n + 1 WHERE report_rate.n < ?";
const LIST_VISIBLE =
  "SELECT id, store_name, address, product_ids, action, visited_on, memo, pin_lat, pin_lng, store_id, status, created_at FROM reports WHERE status IN (?, ?) ORDER BY created_at DESC, id DESC LIMIT ?";

/** 이틀 지난 횟수 줄(`day < cutoffDay`)을 지운다. 저장 성공 여부와 무관하게 예약 단계에서 부른다. */
export async function pruneRate(db: D1Database, cutoffDay: string): Promise<void> {
  await db.prepare(PRUNE_RATE).bind(cutoffDay).run();
}

/**
 * 횟수 한 칸을 예약한다. 한도 안이면 올리고 `true`, 찼으면 `false`.
 * IP 줄은 `ipHash`, 전체 줄은 `'*'` 로 쓴다.
 * 예약 뒤 저장이 실패해도 되돌리지 않는다(한 번 쓴 횟수는 그대로 둔다 — 남용 억제가 우선).
 */
export async function reserveRate(
  db: D1Database,
  day: string,
  key: string,
  limit: number,
): Promise<boolean> {
  const res = await db.prepare(RESERVE_RATE).bind(day, key, limit).run();
  return (res.meta.changes ?? 0) > 0;
}

/**
 * 제보 한 건을 저장하고 새 id 를 돌려준다. 횟수는 `reserveRate` 가 먼저 올려 둔다.
 */
export async function insertReport(db: D1Database, row: NewReport): Promise<number> {
  const res = await db
    .prepare(INSERT_REPORT)
    .bind(
      row.store_name,
      row.address,
      JSON.stringify(row.product_ids),
      row.action,
      row.visited_on,
      row.memo,
      row.pin ? row.pin.lat : null,
      row.pin ? row.pin.lng : null,
      row.store_id,
      row.status,
      row.created_at,
    )
    .run();
  const id = res.meta.last_row_id;
  if (typeof id !== "number") throw new Error("제보 id 를 받지 못했다");
  return id;
}

/** 공개 목록(unverified · confirmed), 최신순, 최대 limit 줄. */
export async function listVisibleReports(db: D1Database, limit: number): Promise<ReportRow[]> {
  const res = await db
    .prepare(LIST_VISIBLE)
    .bind("unverified", "confirmed", limit)
    .all<ReportRow>();
  return res.results;
}
