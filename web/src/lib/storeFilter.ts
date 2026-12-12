// 매장 지도 · 목록의 필터 · 정렬 · 표식 규칙. 화면 부품과 분리한 순수 함수.
import type { EventItem, Store, StoreProductStatus } from "./types";
import { distanceKm, type LatLng } from "./geo";

/** 매장 표식 = 제품별 확인 상태. 체험 확인됨 > 구매 확인됨 > 취급 확인 중. */
export type StoreMark = StoreProductStatus;

/** 표식 세 가지 전부. 필터 기본값. */
export const ALL_MARKS: ReadonlySet<StoreMark> = new Set<StoreMark>([
  "trial_confirmed",
  "purchase_confirmed",
  "checking",
]);

/** 강한 순서 값 (클수록 강함). */
const MARK_RANK: Record<StoreMark, number> = {
  trial_confirmed: 2,
  purchase_confirmed: 1,
  checking: 0,
};

/** 제품 칩 하나. 매장 집합이 같은 제품들이 한 칩으로 묶일 수 있다. key 는 묶음의 첫 제품 id. */
export interface ProductChip {
  key: string;
  ids: string[];
}

/** 필터 조건. 제품 · 시도 · 시군구는 null 이면 「전체」. 제품은 칩이 묶은 id 목록(어느 하나라도 걸리면 맞다). */
export interface StoreFilter {
  productIds: string[] | null;
  marks: ReadonlySet<StoreMark>;
  sido: string | null;
  sgg: string | null;
  query: string;
}

/**
 * 매장의 표식. 제품을 고르면 고른 제품들 가운데 가장 강한 상태, 아니면 매장 안에서 가장 강한 상태.
 * 제품을 고른 경우 매장이 그 제품들 가운데 하나도 취급하지 않으면 null.
 */
export function markFor(store: Store, productIds: readonly string[] | null): StoreMark | null {
  const relevant =
    productIds === null ? store.products : store.products.filter((p) => productIds.includes(p.product_id));
  if (relevant.length === 0) return null;
  return relevant.reduce<StoreMark>(
    (best, p) => (MARK_RANK[p.status] > MARK_RANK[best] ? p.status : best),
    relevant[0].status,
  );
}

/** 체인 id 를 한글 이름으로 바꾼다. 사전에 없으면 id 를 그대로 쓴다. */
export function chainLabel(chainNames: Readonly<Record<string, string>>, chain: string): string {
  return chainNames[chain] ?? chain;
}

/** 글자 찾기: 이름 · 주소 · 체인(id 와 한글 이름) 가운데 하나라도 들어 있으면 맞다(대소문자 무시). */
function matchesQuery(store: Store, query: string, chainNames: Readonly<Record<string, string>>): boolean {
  const q = query.trim().toLowerCase();
  if (q === "") return true;
  return [store.name, store.address_road, store.chain, chainLabel(chainNames, store.chain)].some((text) =>
    text.toLowerCase().includes(q),
  );
}

/** 조건에 맞는 매장만 남긴다. 입력 순서는 그대로 둔다. `chainNames` 는 체인 이름 찾기용(없으면 id 만 본다). */
export function filterStores(
  stores: readonly Store[],
  filter: StoreFilter,
  chainNames: Readonly<Record<string, string>> = {},
): Store[] {
  return stores.filter((store) => {
    const mark = markFor(store, filter.productIds);
    if (mark === null || !filter.marks.has(mark)) return false;
    if (filter.sido !== null && store.sido !== filter.sido) return false;
    if (filter.sgg !== null && store.sgg !== filter.sgg) return false;
    return matchesQuery(store, filter.query, chainNames);
  });
}

/**
 * 정렬. 기준 위치가 있으면 가까운 순(좌표 없는 매장은 뒤로),
 * 없으면 확인이 강한 매장 먼저, 같으면 이름순.
 */
export function sortStores(
  stores: readonly Store[],
  origin: LatLng | null,
  productIds: readonly string[] | null,
): Store[] {
  const copy = [...stores];
  if (origin !== null) {
    return copy.sort((a, b) => {
      if (a.geo === null || b.geo === null) return a.geo === null ? (b.geo === null ? byName(a, b) : 1) : -1;
      return distanceKm(origin, a.geo) - distanceKm(origin, b.geo) || byName(a, b);
    });
  }
  return copy.sort((a, b) => {
    const diff = MARK_RANK[markFor(b, productIds) ?? "checking"] - MARK_RANK[markFor(a, productIds) ?? "checking"];
    return diff !== 0 ? diff : byName(a, b);
  });
}

function byName(a: Store, b: Store): number {
  return a.name.localeCompare(b.name, "ko");
}

/** 지도에 그릴 매장(좌표 있음)과 「위치 확인 중」 매장(좌표 없음)으로 나눈다 (N8). */
export function splitByGeo(stores: readonly Store[]): { mapped: Store[]; unlocated: Store[] } {
  return {
    mapped: stores.filter((s) => s.geo !== null),
    unlocated: stores.filter((s) => s.geo === null),
  };
}

/** 시도 목록 전체와, 고른 시도 안의 시군구 목록(가나다순, 중복 없음). */
export function regionOptions(
  stores: readonly Store[],
  sido: string | null,
): { sido: string[]; sgg: string[] } {
  const sidos = [...new Set(stores.map((s) => s.sido))].sort((a, b) => a.localeCompare(b, "ko"));
  const sggs = [
    ...new Set(stores.filter((s) => sido === null || s.sido === sido).map((s) => s.sgg)),
  ].sort((a, b) => a.localeCompare(b, "ko"));
  return { sido: sidos, sgg: sggs };
}

/** 끝나지 않은 행사만 남긴다. 끝나는 날이 없으면 시작일로 본다. `today` 는 YYYY-MM-DD. */
export function activeEvents(events: readonly EventItem[], today: string): EventItem[] {
  return events.filter((e) => (e.ends ?? e.starts).slice(0, 10) >= today);
}

/**
 * 제품 칩 목록. `productIds`(화면 칩 순서) 가운데 매장에 걸린 제품만 남기고,
 * 매장 id 집합이 완전히 같은 제품끼리 한 칩으로 묶는다. 칩 순서는 묶음의 첫 제품 순서.
 * 지도에서 제품을 바꿔도 같은 매장만 나오는 경우를 한 칩으로 드러내기 위한 규칙.
 */
export function productChips(stores: readonly Store[], productIds: readonly string[]): ProductChip[] {
  const storesByProduct = new Map<string, Set<string>>();
  for (const store of stores) {
    for (const row of store.products) {
      const set = storesByProduct.get(row.product_id) ?? new Set<string>();
      set.add(store.id);
      storesByProduct.set(row.product_id, set);
    }
  }
  const groups = new Map<string, ProductChip>();
  for (const id of productIds) {
    const set = storesByProduct.get(id);
    if (set === undefined) continue;
    const signature = [...set].sort().join("\u0000");
    const group = groups.get(signature);
    if (group === undefined) groups.set(signature, { key: id, ids: [id] });
    else if (!group.ids.includes(id)) group.ids.push(id);
  }
  return [...groups.values()];
}
