import { describe, expect, it } from "vitest";

import {
  firstOutlook,
  latestNews,
  latestVideos,
  pickProducts,
  productPoints,
  storeStatusCounts,
} from "./homeView";
import type { NewsItem, Product, Store, Video } from "./types";

function product(partial: Partial<Product> & Pick<Product, "id">): Product {
  return {
    name_ko: "제품",
    name_en: "Product",
    maker: "회사",
    category: "voice_camera",
    status: "kr_released",
    released_kr: null,
    summary: "",
    official_url: null,
    specs: {
      weight_g: null,
      battery: null,
      camera: null,
      display: null,
      assistant: null,
      korean_support: null,
      prescription: null,
      companion: null,
    },
    sellers: [],
    prices: [],
    image: null,
    overseas: null,
    sources: [],
    checked_at: "2026-12-11",
    ...partial,
  };
}

const spec = { value: "x", source_url: "https://example.com", checked_at: "2026-12-11" };

describe("pickProducts", () => {
  it("요청한 id 순서를 지키고 없는 id 는 건너뛴다", () => {
    const products = [product({ id: "a" }), product({ id: "b" })];
    expect(pickProducts(products, ["b", "zzz", "a"]).map((row) => row.id)).toEqual(["b", "a"]);
  });
});

describe("productPoints", () => {
  it("값이 있는 요점만 싣는다", () => {
    const row = product({
      id: "a",
      specs: { ...product({ id: "x" }).specs, camera: { ...spec, value: "1,200만 화소" }, weight_g: { ...spec, value: 51.5 } },
    });
    expect(productPoints(row)).toEqual(["음성 · 카메라형", "카메라 1,200만 화소", "무게 51.5g"]);
  });

  it("값이 하나도 없으면 「확인 중」", () => {
    expect(productPoints(product({ id: "a", category: "display" }))).toEqual(["확인 중"]);
    expect(productPoints(product({ id: "b" }))).toEqual(["확인 중"]);
  });
});

describe("storeStatusCounts", () => {
  it("곳 단위로 구매 · 체험 · 확인 중을 센다", () => {
    const store = (id: string, statuses: Store["products"][number]["status"][]): Store => ({
      id,
      name: id,
      chain: "",
      address_road: "",
      sido: "",
      sgg: "",
      geo: null,
      products: statuses.map((status) => ({ product_id: "p", status, evidence_url: null, checked_at: "2026-12-11" })),
      hours: null,
      origin: "chain_list",
      source_url: "u",
      checked_at: "2026-12-11",
    });
    const counts = storeStatusCounts([
      store("a", ["purchase_confirmed", "trial_confirmed"]),
      store("b", ["trial_confirmed"]),
      store("c", ["checking"]),
      store("d", []),
    ]);
    expect(counts).toEqual({ purchase: 1, trial: 2, checking: 2 });
  });
});

describe("미리보기 목록", () => {
  it("영상은 쇼츠를 빼고 최신 n편", () => {
    const video = (id: string, approx: string, isShort: boolean): Video => ({
      id,
      title: id,
      channel: null,
      channel_url: null,
      published_approx: approx,
      seconds: null,
      kind: "review",
      is_short: isShort,
      lang: "ko",
      product_ids: [],
      found_at: "2026-12-11",
      queries: [],
    });
    const rows = latestVideos(
      [
        video("shortshort1", "2026-12-11", true),
        video("oldoldold11", "2026-01-01", false),
        video("newnewnew11", "2026-12-01", false),
        video("bad", "2026-12-10", false),
      ],
      4,
    );
    expect(rows.map((row) => row.id)).toEqual(["newnewnew11", "oldoldold11"]);
  });

  it("뉴스는 최신 n건", () => {
    const news = (id: string, date: string): NewsItem => ({
      id,
      title: id,
      publisher: "",
      published_at: date,
      url: "u",
      product_ids: [],
      summary: null,
      summary_source: "none",
      checked_at: "2026-12-11",
    });
    expect(latestNews([news("a", "2026-12-01"), news("b", "2026-12-03"), news("c", "2026-12-02")], 2).map((row) => row.id)).toEqual(["b", "c"]);
  });

  it("출시 예정은 시간순 앞 n건", () => {
    const rows = firstOutlook(
      [
        { id: "late", expected: "2028년" },
        { id: "early", expected: "2027년" },
      ].map((row) => ({
        id: row.id,
        title: row.id,
        maker: "",
        expected: row.expected,
        kr_launch: "unknown" as const,
        label: "press" as const,
        summary: "",
        sources: [],
        checked_at: "2026-12-11",
      })),
      1,
    );
    expect(rows.map((row) => row.id)).toEqual(["early"]);
  });
});
