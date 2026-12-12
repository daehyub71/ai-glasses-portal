import { describe, expect, it } from "vitest";

import { RECOMMEND_LIMIT, recommend, type RecommendAnswers } from "./recommend";
import type { FeatureKr, Product, ProductSpecs, SpecValue } from "./types";

const EMPTY_SPECS: ProductSpecs = {
  weight_g: null,
  battery: null,
  camera: null,
  display: null,
  assistant: null,
  korean_support: null,
  prescription: null,
  companion: null,
};
const CHECKED = "2026-12-11";

function spec(value: string | number): SpecValue {
  return { value, source_url: "https://example.com/spec", checked_at: CHECKED };
}

function krw(list: number): Product["prices"] {
  return [{ model: "기본", list_price: list, sale_price: null, currency: "KRW", source_url: "https://example.com", checked_at: CHECKED }];
}

function makeProduct(overrides: Partial<Product> & { id: string }): Product {
  return {
    name_ko: `제품 ${overrides.id}`,
    name_en: overrides.id,
    maker: "테스트",
    category: "voice_camera",
    status: "kr_released",
    released_kr: "2026-05-25",
    summary: "테스트용 제품",
    official_url: null,
    specs: { ...EMPTY_SPECS },
    sellers: [],
    prices: krw(500000),
    image: null,
    overseas: null,
    sources: [{ url: "https://example.com", kind: "official", note: "" }],
    checked_at: CHECKED,
    ...overrides,
  };
}

function feat(product_id: string, feature: FeatureKr["feature"], status: FeatureKr["status"]): FeatureKr {
  return {
    product_id,
    feature,
    status,
    note: "",
    source_url: status === "checking" ? null : "https://example.com/f",
    checked_at: CHECKED,
  };
}

const BASE: RecommendAnswers = { use: "translate", budget: "any", wearsGlasses: false, krOnly: false };

describe("recommend 규칙", () => {
  it("예산을 넘는 제품은 뺀다 (60만 원 이하)", () => {
    const cheap = makeProduct({ id: "cheap", prices: krw(550000) });
    const pricey = makeProduct({ id: "pricey", prices: krw(650000) });
    const ids = recommend({ ...BASE, budget: "under_600k" }, [cheap, pricey], []).map((item) => item.product.id);
    expect(ids).toEqual(["cheap"]);
  });

  it("예산 100만 원 이하: 경계값은 포함, 넘으면 뺀다", () => {
    const edge = makeProduct({ id: "edge", prices: krw(1000000) });
    const over = makeProduct({ id: "over", prices: krw(1000001) });
    const ids = recommend({ ...BASE, budget: "under_1m" }, [edge, over], []).map((item) => item.product.id);
    expect(ids).toEqual(["edge"]);
  });

  it("국내 정식 판매만 고르면 국내 판매가 아닌 제품은 뺀다", () => {
    const domestic = makeProduct({ id: "domestic" });
    const overseas = makeProduct({ id: "overseas", status: "overseas_only", released_kr: null, prices: [] });
    const ids = recommend({ ...BASE, krOnly: true }, [domestic, overseas], []).map((item) => item.product.id);
    expect(ids).toEqual(["domestic"]);
  });

  it("직구도 괜찮으면 해외 제품을 남기고 「국내 정식 판매 아님」을 주의 칸에 쓴다", () => {
    const overseas = makeProduct({ id: "overseas", status: "overseas_only", released_kr: null, prices: [] });
    const [only] = recommend({ ...BASE, krOnly: false }, [overseas], []);
    expect(only?.cautions).toContain("국내 정식 판매 아님 — 직구 대상");
  });

  it("화면을 고르면 렌즈 화면이 있는 제품(디스플레이형)이 위로 오고 이유를 쓴다", () => {
    const glass = makeProduct({ id: "glass", category: "display" });
    const camera = makeProduct({ id: "camera", category: "voice_camera" });
    const [first] = recommend({ ...BASE, use: "translate" }, [camera, glass], [feat("glass", "live_translation", "works")]);
    expect(first?.product.id).toBe("glass");
    expect(first?.reasons).toContain("디스플레이형(화면 사양은 확인 중)");
    expect(first?.reasons).toContain("국내에서 실시간 번역 됨");
  });

  it("확인 중인 기능은 가점이 없고 주의 칸에 쓴다", () => {
    const product = makeProduct({ id: "unknown", category: "display" });
    const [only] = recommend({ ...BASE, use: "translate" }, [product], [feat("unknown", "live_translation", "checking")]);
    expect(only?.score).toBe(3);
    expect(only?.reasons).not.toContain("국내에서 실시간 번역 됨");
    expect(only?.cautions).toContain("실시간 번역 국내 가능 여부는 확인 중");
  });

  it("안경을 쓰면 도수 렌즈 자료가 없을 때 맞다고 치지 않고 주의 칸에 쓴다", () => {
    const product = makeProduct({ id: "rx" });
    const [only] = recommend({ ...BASE, wearsGlasses: true }, [product], []);
    expect(only?.score).toBe(0);
    expect(only?.cautions).toContain("도수 렌즈 가능 여부는 확인 중");
  });

  it("안경을 쓰고 도수 렌즈 자료가 있으면 가점과 이유", () => {
    const product = makeProduct({ id: "rx", specs: { ...EMPTY_SPECS, prescription: spec("가능") } });
    const [only] = recommend({ ...BASE, wearsGlasses: true }, [product], []);
    expect(only?.score).toBe(2);
    expect(only?.reasons).toContain("도수 렌즈 가능: 가능");
  });

  it("예산 안이면 국내 가격을 이유에 쓴다", () => {
    const priced = makeProduct({ id: "priced", prices: krw(599000) });
    const [first] = recommend({ ...BASE, budget: "under_600k" }, [priced], []);
    expect(first?.reasons).toContain("국내 가격 599,000원 — 예산 안");
  });

  it("원화 가격이 없으면 직구 예상 합계 가운데 가장 낮은 값으로 예산을 본다", () => {
    const overseas = makeProduct({ id: "overseas", status: "overseas_only", released_kr: null, prices: [] });
    const imports = [
      { product_id: "overseas", model: "m", price: 1, currency: "USD" as const, fx: { krw: 1, as_of: "2026-12-11" }, shipping_assumed: 0, rule_ids: [], estimates: [
        { scenario_id: "zero", label: "0%", duty: 0, vat: 0, total: 582946, exempt: false },
        { scenario_id: "basic8", label: "8%", duty: 0, vat: 0, total: 629581, exempt: false },
      ] },
    ];
    const [kept] = recommend({ ...BASE, budget: "under_600k" }, [overseas], [], imports);
    expect(kept?.reasons).toContain("직구 예상 합계 약 582,946원(예상)");
    expect(recommend({ ...BASE, budget: "under_600k" }, [overseas], [], [])).toEqual([]);
  });

  it("가격도 직구 합계도 없으면 예산이 「상관없음」일 때만 남는다", () => {
    const unknown = makeProduct({ id: "unknown", prices: [] });
    expect(recommend({ ...BASE, budget: "any" }, [unknown], [])).toHaveLength(1);
    expect(recommend({ ...BASE, budget: "under_1m" }, [unknown], [])).toEqual([]);
  });

  it("동점이면 가격 낮은 순", () => {
    const dear = makeProduct({ id: "dear", prices: krw(900000) });
    const cheap = makeProduct({ id: "cheap", prices: krw(400000) });
    const ids = recommend(BASE, [dear, cheap], []).map((item) => item.product.id);
    expect(ids).toEqual(["cheap", "dear"]);
  });

  it("상위 3개만 돌려준다", () => {
    const products = ["a", "b", "c", "d"].map((id, index) => makeProduct({ id, prices: krw(400000 + index) }));
    expect(RECOMMEND_LIMIT).toBe(3);
    expect(recommend(BASE, products, [])).toHaveLength(3);
  });

  it("맞는 제품이 없으면 빈 배열", () => {
    const product = makeProduct({ id: "dear", prices: krw(900000) });
    expect(recommend({ ...BASE, budget: "under_600k" }, [product], [])).toEqual([]);
  });

  it("운동: 무게 50g 이하는 가점, 무게 자료가 없으면 주의", () => {
    const light = makeProduct({ id: "light", specs: { ...EMPTY_SPECS, weight_g: spec(49) } });
    const unknown = makeProduct({ id: "unknown" });
    const result = recommend({ ...BASE, use: "fitness" }, [light, unknown], []);
    expect(result[0]?.product.id).toBe("light");
    expect(result[0]?.score).toBe(2);
    expect(result[1]?.cautions).toContain("무게 확인 중");
  });
});

describe("값 판정에 따른 추천 (카메라 · 도수 · 렌즈)", () => {
  it("카메라 사양이 확인 중이면 가점 없이 주의 칸", () => {
    const [only] = recommend({ ...BASE, use: "capture" }, [makeProduct({ id: "a" })], []);
    expect(only?.score).toBe(0);
    expect(only?.cautions).toContain("카메라 사양 확인 중");
  });

  it("카메라 사양이 있으면 가점과 이유", () => {
    const product = makeProduct({ id: "a", specs: { ...EMPTY_SPECS, camera: spec("12MP") } });
    const [only] = recommend({ ...BASE, use: "capture" }, [product], []);
    expect(only?.score).toBe(2);
    expect(only?.reasons).toContain("카메라 있음 — 12MP");
  });

  it("도수 렌즈 불가면 주의 칸에 「도수 렌즈 불가」", () => {
    const product = makeProduct({ id: "a", specs: { ...EMPTY_SPECS, prescription: spec("불가 (공식 확인)") } });
    const [only] = recommend({ ...BASE, wearsGlasses: true }, [product], []);
    expect(only?.score).toBe(0);
    expect(only?.cautions).toContain("도수 렌즈 불가");
  });

  it("렌즈 화면 사양이 있으면 그 값으로 가점, 디스플레이형이 아니고 사양이 없으면 아무 말도 안 한다", () => {
    const withLens = makeProduct({ id: "lens", specs: { ...EMPTY_SPECS, display: spec("단안 디스플레이") } });
    const [lens] = recommend({ ...BASE, use: "translate" }, [withLens], []);
    expect(lens?.score).toBe(3);
    expect(lens?.reasons).toContain("렌즈 화면 있음 — 단안 디스플레이");

    const plain = makeProduct({ id: "plain" });
    const [none] = recommend({ ...BASE, use: "translate" }, [plain], []);
    expect(none?.score).toBe(0);
    expect(none?.cautions).not.toContain("렌즈 화면 없음");
    expect(none?.reasons.join(" ")).not.toContain("렌즈 화면");
  });
});
