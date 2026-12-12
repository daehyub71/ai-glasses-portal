// 자료 준비의 순수 함수 — 파일을 읽고 쓰는 일은 scripts/prepare.ts 가 맡는다.

/** 화면이 쓰는 자료 파일 열세 개. 저장소 루트 data/ 에서 web/src/data/ 로 복사한다. */
export const DATA_FILE_KINDS = {
  "products.json": "array",
  "features_kr.json": "array",
  "outlook.json": "array",
  "stores.json": "array",
  "events.json": "array",
  "price_links.json": "array",
  "offline_prices.json": "array",
  "price_history.json": "array",
  "import_rules.json": "object",
  "import_costs.json": "array",
  "news.json": "array",
  "videos.json": "array",
  "trends.json": "object",
} as const;

export type DataFileName = keyof typeof DATA_FILE_KINDS;

export const DATA_FILE_NAMES = Object.keys(DATA_FILE_KINDS) as DataFileName[];

/**
 * 자료 파일 글을 JSON 으로 읽고 최상위 모양(배열 또는 객체)을 확인한다.
 * 깨진 JSON · 모양이 다르면 파일 이름을 밝히며 실패한다.
 */
export function parseDataFile(name: DataFileName | string, text: string): unknown {
  let value: unknown;
  try {
    value = JSON.parse(text);
  } catch {
    throw new Error(`JSON 오류: ${name}`);
  }
  const kind = DATA_FILE_KINDS[name as DataFileName];
  if (kind === "array" && !Array.isArray(value)) {
    throw new Error(`배열이어야 한다: ${name}`);
  }
  if (kind === "object" && (typeof value !== "object" || value === null || Array.isArray(value))) {
    throw new Error(`객체이어야 한다: ${name}`);
  }
  return value;
}

/** 체인 출처 파일(sources/<id>/source.json)에서 쓰는 두 값. */
export interface ChainSource {
  id: string;
  name: string;
}

/**
 * 체인 출처 목록을 `{ [id]: name }` 사전으로 바꾼다. 화면에서 체인 id 를 한글 이름으로 보이게 한다.
 * id · name 이 빈 글자이거나 같은 id 가 두 번 나오면 파일 이름을 밝히며 실패한다.
 */
export function buildChainNames(sources: readonly ChainSource[]): Record<string, string> {
  const names: Record<string, string> = {};
  for (const source of sources) {
    if (typeof source.id !== "string" || source.id.trim() === "") {
      throw new Error("체인 id 가 비어 있다");
    }
    if (typeof source.name !== "string" || source.name.trim() === "") {
      throw new Error(`체인 이름이 비어 있다: ${source.id}`);
    }
    if (source.id in names) {
      throw new Error(`체인 id 가 중복된다: ${source.id}`);
    }
    names[source.id] = source.name;
  }
  return names;
}

/**
 * 배열 항목에서 id 목록을 뽑는다. 배열이 아니거나 id 가 빈 글자 · 중복이면 실패한다.
 * 제품 · 매장 자료가 같은 규칙을 쓴다.
 */
function extractIds(items: unknown, label: string): string[] {
  if (!Array.isArray(items)) throw new Error(`${label} 는 배열이어야 한다`);
  const ids: string[] = [];
  for (const item of items) {
    const id = typeof item === "object" && item !== null && "id" in item ? item.id : undefined;
    if (typeof id !== "string" || id.trim() === "") throw new Error(`${label} id 가 비어 있다`);
    if (ids.includes(id)) throw new Error(`${label} id 가 중복된다: ${id}`);
    ids.push(id);
  }
  return ids;
}

/**
 * products.json 배열에서 제품 id 목록을 뽑는다(제보 검사의 「아는 제품」 목록).
 * 배열이 아니거나 id 가 빈 글자 · 중복이면 실패한다.
 */
export function extractProductIds(products: unknown): string[] {
  return extractIds(products, "제품");
}

/**
 * stores.json 배열에서 매장 id 목록을 뽑는다(제보 Worker 의 「아는 매장」 목록).
 * 배열이 아니거나 id 가 빈 글자 · 중복이면 실패한다.
 */
export function extractStoreIds(stores: unknown): string[] {
  return extractIds(stores, "매장");
}
