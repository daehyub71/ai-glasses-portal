import { describe, expect, it } from "vitest";

import {
  getChainNames,
  getEvents,
  getFeatures,
  getImportCosts,
  getImportRules,
  getLastUpdated,
  getNews,
  getOfflinePrices,
  getOutlook,
  getPriceHistory,
  getPriceLinks,
  getProduct,
  getProducts,
  getStores,
  getTrends,
  getVideos,
} from "./data";

describe("자료 접근 함수", () => {
  it("제품 목록은 열다섯 종이고 id 로 한 종을 찾는다", () => {
    expect(getProducts()).toHaveLength(15);
    expect(getProduct("rokid-glasses")?.name_ko).toBe("로키드 글래스");
    expect(getProduct("no-such-product")).toBeUndefined();
  });

  it("배열 자료는 배열로, 객체 자료는 객체로 돌려준다", () => {
    expect(Array.isArray(getFeatures())).toBe(true);
    expect(Array.isArray(getOutlook())).toBe(true);
    expect(Array.isArray(getStores())).toBe(true);
    expect(Array.isArray(getEvents())).toBe(true);
    expect(Array.isArray(getPriceLinks())).toBe(true);
    expect(Array.isArray(getOfflinePrices())).toBe(true);
    expect(Array.isArray(getPriceHistory())).toBe(true);
    expect(Array.isArray(getImportCosts())).toBe(true);
    expect(Array.isArray(getNews())).toBe(true);
    expect(Array.isArray(getVideos())).toBe(true);
    expect(getImportRules().fx.length).toBeGreaterThan(0);
    expect(getTrends().series.length).toBeGreaterThan(0);
  });

  it("체인 id 마다 한글 이름이 있다", () => {
    const names = getChainNames();
    expect(names["smartglass-visionlab"]).toBe("스마트글래스비전랩");
    for (const store of getStores()) {
      expect(names[store.chain]).toBeDefined();
    }
  });

  it("마지막 갱신 날짜는 YYYY-MM-DD 형식이다", () => {
    expect(getLastUpdated()).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });
});
