import { describe, expect, it } from "vitest";

import { countProductIds, filterNews, latestPublishedDate, recentProductCounts, sortNewsByDate } from "./newsFilter";
import type { NewsItem } from "./types";

function item(partial: Partial<NewsItem> & Pick<NewsItem, "id">): NewsItem {
  return {
    title: "제목",
    publisher: "매체",
    published_at: "2026-12-10",
    url: "https://example.com/a",
    product_ids: [],
    summary: null,
    summary_source: "none",
    checked_at: "2026-12-11",
    ...partial,
  };
}

describe("countProductIds", () => {
  it("제품별 건수를 많은 순으로 준다", () => {
    const counts = countProductIds([{ product_ids: ["a", "b"] }, { product_ids: ["a"] }, { product_ids: ["c"] }]);
    expect(counts).toEqual([
      { id: "a", count: 2 },
      { id: "b", count: 1 },
      { id: "c", count: 1 },
    ]);
  });

  it("같은 항목에 같은 제품이 두 번 있어도 한 번만 센다", () => {
    expect(countProductIds([{ product_ids: ["a", "a"] }])).toEqual([{ id: "a", count: 1 }]);
  });
});

describe("sortNewsByDate", () => {
  it("최신 날짜가 앞에 오고 원본 배열은 바꾸지 않는다", () => {
    const items = [item({ id: "1", published_at: "2026-12-01" }), item({ id: "2", published_at: "2026-12-09" })];
    expect(sortNewsByDate(items).map((row) => row.id)).toEqual(["2", "1"]);
    expect(items[0].id).toBe("1");
  });
});

describe("filterNews", () => {
  const items = [
    item({ id: "1", published_at: "2026-12-09", product_ids: ["ray-ban-meta"], title: "레이밴 메타 출시" }),
    item({ id: "2", published_at: "2026-12-11", product_ids: ["even-g2"], publisher: "PointDaily" }),
  ];

  it("제품을 고르면 그 제품이 걸린 기사만 남긴다", () => {
    expect(filterNews(items, { productId: "ray-ban-meta", query: "" }).map((row) => row.id)).toEqual(["1"]);
  });

  it("찾기 칸은 제목과 매체를 대소문자 구분 없이 본다", () => {
    expect(filterNews(items, { productId: null, query: "pointdaily" }).map((row) => row.id)).toEqual(["2"]);
    expect(filterNews(items, { productId: null, query: "  출시 " }).map((row) => row.id)).toEqual(["1"]);
  });

  it("조건이 없으면 전체를 최신순으로 준다", () => {
    expect(filterNews(items, { productId: null, query: "" }).map((row) => row.id)).toEqual(["2", "1"]);
  });
});

describe("recentProductCounts", () => {
  it("가장 늦은 기사 날짜를 끝으로 7일(끝 날 포함)만 센다", () => {
    const items = [
      item({ id: "1", published_at: "2026-12-11", product_ids: ["a"] }),
      item({ id: "2", published_at: "2026-12-05", product_ids: ["a"] }),
      item({ id: "3", published_at: "2026-12-04", product_ids: ["a"] }),
      item({ id: "4", published_at: "2026-12-10", product_ids: ["b"] }),
    ];
    expect(recentProductCounts(items)).toEqual([
      { id: "a", count: 2 },
      { id: "b", count: 1 },
    ]);
  });

  it("기사가 없으면 빈 목록을 준다", () => {
    expect(recentProductCounts([])).toEqual([]);
  });

  it("기준일을 인자로 주면 그 날짜를 끝으로 센다", () => {
    const items = [
      item({ id: "1", published_at: "2026-12-11", product_ids: ["a"] }),
      item({ id: "2", published_at: "2026-12-05", product_ids: ["a"] }),
      item({ id: "3", published_at: "2026-11-30", product_ids: ["b"] }),
    ];
    expect(recentProductCounts(items, 7, "2026-12-05")).toEqual([
      { id: "a", count: 1 },
      { id: "b", count: 1 },
    ]);
  });

  it("가장 늦은 기사 날짜를 YYYY-MM-DD 로 준다", () => {
    expect(latestPublishedDate([item({ id: "1", published_at: "2026-12-03" }), item({ id: "2", published_at: "2026-12-09" })])).toBe("2026-12-09");
    expect(latestPublishedDate([])).toBeNull();
  });
});
