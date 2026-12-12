import { describe, expect, it } from "vitest";

import { NAV, isActivePath } from "./site";

describe("NAV", () => {
  it("여덟 개 메뉴를 정해진 순서와 이름으로 둔다", () => {
    expect(NAV.map((item) => item.label)).toEqual([
      "매장 지도",
      "제품",
      "비교",
      "가격 · 관심도",
      "영상",
      "뉴스",
      "출시 예정",
      "해외 · 직구",
    ]);
  });
});

describe("isActivePath", () => {
  it("같은 경로면 강조한다 (끝 슬래시 유무 무관)", () => {
    expect(isActivePath("/stores", "/stores/")).toBe(true);
    expect(isActivePath("/stores/", "/stores/")).toBe(true);
  });

  it("하위 경로도 상위 메뉴를 강조한다", () => {
    expect(isActivePath("/products/rokid-glasses/", "/products/")).toBe(true);
  });

  it("다른 경로나 이름만 같은 경로는 강조하지 않는다", () => {
    expect(isActivePath("/stores/", "/products/")).toBe(false);
    expect(isActivePath("/productsx/", "/products/")).toBe(false);
  });

  it("경로를 알 수 없으면(null) 강조하지 않는다", () => {
    expect(isActivePath(null, "/stores/")).toBe(false);
  });
});
