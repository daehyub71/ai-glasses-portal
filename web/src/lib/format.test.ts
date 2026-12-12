import { describe, expect, it } from "vitest";

import { formatDate, formatPrice, productName } from "./format";
import type { Product } from "./types";

describe("formatPrice", () => {
  it("KRW 는 천 단위 쉼표와 원을 붙인다", () => {
    expect(formatPrice(1234000, "KRW")).toBe("1,234,000원");
  });

  it("KRW 한 자리 수도 그대로 원을 붙인다", () => {
    expect(formatPrice(0, "KRW")).toBe("0원");
  });

  it("USD 는 달러 기호와 값을 붙인다", () => {
    expect(formatPrice(399, "USD")).toBe("$399");
  });

  it("EUR · JPY 는 통화 기호를 쓰고 그 밖의 통화는 코드를 앞에 붙인다", () => {
    expect(formatPrice(249, "EUR")).toBe("€249");
    expect(formatPrice(3000, "JPY")).toBe("¥3,000");
    expect(formatPrice(1999, "CNY")).toBe("¥1,999");
  });
});

describe("formatDate", () => {
  it("YYYY-MM-DD 는 그대로 쓴다", () => {
    expect(formatDate("2026-12-11")).toBe("2026-12-11");
  });

  it("시각이 붙은 값은 앞 10자만 쓴다", () => {
    expect(formatDate("2026-12-11T09:00:00+09:00")).toBe("2026-12-11");
  });
});

describe("productName", () => {
  const products = [
    { id: "rokid-glasses", name_ko: "로키드 글래스" },
  ] as Product[];

  it("id 로 찾은 제품의 한글 이름을 돌려준다", () => {
    expect(productName(products, "rokid-glasses")).toBe("로키드 글래스");
  });

  it("목록에 없으면 id 를 그대로 돌려준다", () => {
    expect(productName(products, "unknown-id")).toBe("unknown-id");
  });
});
