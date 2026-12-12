import { describe, expect, it } from "vitest";

import type { EventItem, Store, StoreProduct } from "./types";
import {
  ALL_MARKS,
  activeEvents,
  filterStores,
  markFor,
  productChips,
  regionOptions,
  sortStores,
  splitByGeo,
  type StoreFilter,
} from "./storeFilter";

function sp(product_id: string, status: StoreProduct["status"]): StoreProduct {
  return { product_id, status, evidence_url: null, checked_at: "2026-12-11" };
}

function store(id: string, overrides: Partial<Store> = {}): Store {
  return {
    id,
    name: `매장 ${id}`,
    chain: "체인",
    address_road: "경기도 수원시 팔달구 정조로 1",
    sido: "경기도",
    sgg: "수원시 팔달구",
    geo: { lat: 37.26, lng: 127.02, level: "building" },
    products: [sp("ray-ban-meta", "checking")],
    hours: null,
    origin: "chain_list",
    source_url: "https://example.com",
    checked_at: "2026-12-11",
    ...overrides,
  };
}

const ALL: StoreFilter = {
  productIds: null,
  marks: ALL_MARKS,
  sido: null,
  sgg: null,
  query: "",
};

describe("markFor", () => {
  it("제품을 고르지 않으면 가장 강한 표식을 쓴다 (체험 > 구매 > 확인 중)", () => {
    const s = store("a", {
      products: [sp("x", "checking"), sp("y", "purchase_confirmed"), sp("z", "trial_confirmed")],
    });
    expect(markFor(s, null)).toBe("trial_confirmed");
    expect(markFor(store("b", { products: [sp("x", "checking"), sp("y", "purchase_confirmed")] }), null)).toBe(
      "purchase_confirmed",
    );
  });

  it("제품을 고르면 그 제품의 표식으로 정하고, 취급 없는 제품이면 null", () => {
    const s = store("a", { products: [sp("x", "trial_confirmed"), sp("y", "checking")] });
    expect(markFor(s, ["y"])).toBe("checking");
    expect(markFor(s, ["nope"])).toBeNull();
    expect(markFor(s, ["x", "y"])).toBe("trial_confirmed");
  });
});

describe("filterStores", () => {
  const stores = [
    store("t", { name: "젠틀몬스터 판교", products: [sp("samsung-gentle-monster", "trial_confirmed")] }),
    store("p", {
      name: "블링크 망원점",
      chain: "blink",
      address_road: "서울특별시 마포구 포은로 93-1",
      sido: "서울특별시",
      sgg: "마포구",
      products: [sp("even-g2", "purchase_confirmed")],
    }),
    store("c", { name: "일렉트로마트 광교", products: [sp("ray-ban-meta", "checking")] }),
  ];

  it("조건이 없으면 전부 돌려준다", () => {
    expect(filterStores(stores, ALL).map((s) => s.id)).toEqual(["t", "p", "c"]);
  });

  it("제품으로 거르면 그 제품을 취급하는 매장만 남는다", () => {
    expect(filterStores(stores, { ...ALL, productIds: ["even-g2"] }).map((s) => s.id)).toEqual(["p"]);
  });

  it("상태를 끄면 그 표식 매장이 빠진다", () => {
    const marks = new Set<"trial_confirmed" | "purchase_confirmed" | "checking">(["trial_confirmed", "purchase_confirmed"]);
    expect(filterStores(stores, { ...ALL, marks }).map((s) => s.id)).toEqual(["t", "p"]);
  });

  it("시도 · 시군구로 거른다", () => {
    expect(filterStores(stores, { ...ALL, sido: "서울특별시" }).map((s) => s.id)).toEqual(["p"]);
    expect(filterStores(stores, { ...ALL, sido: "경기도", sgg: "수원시 팔달구" }).map((s) => s.id)).toEqual(["t", "c"]);
    expect(filterStores(stores, { ...ALL, sido: "경기도", sgg: "광명시" })).toEqual([]);
  });

  it("글자 찾기는 이름 · 주소 · 체인을 대소문자 무시로 본다", () => {
    expect(filterStores(stores, { ...ALL, query: " 포은로 " }).map((s) => s.id)).toEqual(["p"]);
    expect(filterStores(stores, { ...ALL, query: "BLINK" }).map((s) => s.id)).toEqual(["p"]);
    expect(filterStores(stores, { ...ALL, query: "광교" }).map((s) => s.id)).toEqual(["c"]);
  });

  it("글자 찾기는 체인의 한글 이름으로도 맞는다", () => {
    const names = { blink: "블링크 안경" };
    expect(filterStores(stores, { ...ALL, query: "안경" }, names).map((s) => s.id)).toEqual(["p"]);
    expect(filterStores(stores, { ...ALL, query: "안경" }).map((s) => s.id)).toEqual([]);
  });
});

describe("sortStores", () => {
  it("기준 위치가 없으면 확인된 매장 먼저, 그다음 이름순", () => {
    const list = [
      store("1", { name: "나", products: [sp("x", "checking")] }),
      store("2", { name: "가", products: [sp("x", "checking")] }),
      store("3", { name: "다", products: [sp("x", "purchase_confirmed")] }),
    ];
    expect(sortStores(list, null, null).map((s) => s.name)).toEqual(["다", "가", "나"]);
  });

  it("기준 위치가 있으면 가까운 순", () => {
    const near = store("near", { name: "근처", geo: { lat: 37.5, lng: 127, level: "building" } });
    const far = store("far", { name: "먼곳", geo: { lat: 37.9, lng: 127.4, level: "building" } });
    expect(sortStores([far, near], { lat: 37.5, lng: 127 }, null).map((s) => s.name)).toEqual(["근처", "먼곳"]);
  });
});

describe("splitByGeo", () => {
  it("좌표가 없는 매장은 따로 모은다 (N8)", () => {
    const withGeo = store("g");
    const without = store("n", { geo: null });
    const { mapped, unlocated } = splitByGeo([without, withGeo]);
    expect(mapped.map((s) => s.id)).toEqual(["g"]);
    expect(unlocated.map((s) => s.id)).toEqual(["n"]);
  });
});

describe("regionOptions", () => {
  it("시도와 그 안의 시군구를 중복 없이 정렬해 준다", () => {
    const list = [
      store("1", { sido: "경기도", sgg: "수원시 팔달구" }),
      store("2", { sido: "경기도", sgg: "광명시" }),
      store("3", { sido: "서울특별시", sgg: "마포구" }),
      store("4", { sido: "경기도", sgg: "광명시" }),
    ];
    const options = regionOptions(list, "경기도");
    expect(options.sido).toEqual(["경기도", "서울특별시"]);
    expect(options.sgg).toEqual(["광명시", "수원시 팔달구"]);
  });
});

describe("activeEvents", () => {
  const base: Omit<EventItem, "id" | "starts" | "ends"> = {
    title: "행사",
    place: "장소",
    address_road: null,
    store_id: null,
    products: [],
    source_url: "https://example.com",
    checked_at: "2026-12-11",
  };

  it("끝난 날이 오늘보다 이전인 행사는 뺀다", () => {
    const events: EventItem[] = [
      { ...base, id: "old", starts: "2026-12-01", ends: "2026-12-10" },
      { ...base, id: "today", starts: "2026-12-01", ends: "2026-12-11" },
      { ...base, id: "future", starts: "2026-12-20", ends: null },
    ];
    expect(activeEvents(events, "2026-12-11").map((e) => e.id)).toEqual(["today", "future"]);
  });

  it("끝나는 날이 없으면 시작일로 본다", () => {
    const events: EventItem[] = [{ ...base, id: "one", starts: "2026-12-09", ends: null }];
    expect(activeEvents(events, "2026-12-11")).toEqual([]);
  });
});

describe("productChips", () => {
  it("매장 id 집합이 완전히 같은 제품은 한 칩으로 묶고, 다른 집합은 따로 둔다", () => {
    const stores = [
      store("s1", { products: [sp("ray-ban-meta", "checking"), sp("oakley-meta-hstn", "checking"), sp("even-g2", "checking")] }),
      store("s2", { products: [sp("ray-ban-meta", "checking"), sp("oakley-meta-hstn", "checking")] }),
      store("s3", { products: [sp("even-g2", "checking")] }),
    ];
    expect(productChips(stores, ["ray-ban-meta", "oakley-meta-hstn", "even-g2"])).toEqual([
      { key: "ray-ban-meta", ids: ["ray-ban-meta", "oakley-meta-hstn"] },
      { key: "even-g2", ids: ["even-g2"] },
    ]);
  });

  it("매장 집합이 조금이라도 다르면 묶지 않는다", () => {
    const stores = [
      store("s1", { products: [sp("a", "checking"), sp("b", "checking")] }),
      store("s2", { products: [sp("a", "checking")] }),
    ];
    expect(productChips(stores, ["a", "b"])).toEqual([
      { key: "a", ids: ["a"] },
      { key: "b", ids: ["b"] },
    ]);
  });

  it("매장에 걸리지 않은 제품은 칩에서 뺀다", () => {
    const stores = [store("s1", { products: [sp("a", "checking")] })];
    expect(productChips(stores, ["zzz", "a"])).toEqual([{ key: "a", ids: ["a"] }]);
    expect(productChips(stores, ["zzz"])).toEqual([]);
  });

  it("칩 순서는 묶음의 첫 제품 순서, 묶음 안 ids 도 입력 순서를 따른다", () => {
    const stores = [
      store("s1", { products: [sp("c", "checking"), sp("a", "checking"), sp("b", "checking")] }),
      store("s2", { products: [sp("d", "checking")] }),
    ];
    expect(productChips(stores, ["d", "c", "b", "a"])).toEqual([
      { key: "d", ids: ["d"] },
      { key: "c", ids: ["c", "b", "a"] },
    ]);
  });
});
