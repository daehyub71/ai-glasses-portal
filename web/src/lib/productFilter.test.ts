import { describe, expect, it } from "vitest";

import { feature, krPrice, makeProduct, spec } from "@/components/products/fixtures";

import { DEFAULT_FILTER, filterProducts, sortProducts, type ProductFilter } from "./productFilter";

const light = makeProduct({
  id: "light",
  name_ko: "가벼운 안경",
  specs: { ...makeProduct({ id: "x" }).specs, weight_g: spec(38.5), camera: spec("12MP") },
  prices: [krPrice(599000)],
});
const heavy = makeProduct({
  id: "heavy",
  name_ko: "무거운 안경",
  specs: { ...makeProduct({ id: "x" }).specs, weight_g: spec(51.5), camera: spec("없음") },
  prices: [krPrice(740000, 690000)],
});
const display = makeProduct({
  id: "display",
  name_ko: "화면 안경",
  category: "display",
  specs: { ...makeProduct({ id: "x" }).specs, camera: null },
  prices: [krPrice(1099000)],
});
const overseas = makeProduct({
  id: "overseas",
  name_ko: "해외 안경",
  status: "overseas_only",
  prices: [{ ...krPrice(199), currency: "USD" }],
});
const unknownRx = makeProduct({ id: "unknown", name_ko: "미확인 안경", prices: [krPrice(450000)] });
const products = [heavy, overseas, display, light, unknownRx];
const features = [feature("light", "live_translation", "works"), feature("heavy", "live_translation", "checking")];

function run(filter: Partial<ProductFilter>) {
  return filterProducts(products, features, { ...DEFAULT_FILTER, ...filter }).map((product) => product.id);
}

describe("filterProducts 판매 · 기본 조건", () => {
  it("기본은 국내 판매만 고르고 가격 낮은 순으로 정렬한다", () => {
    expect(run({})).toEqual(["unknown", "light", "heavy", "display"]);
  });

  it("해외 전용을 고르면 해외 제품만 남는다", () => {
    expect(run({ sale: "overseas" })).toEqual(["overseas"]);
  });

  it("참고 · XR 은 해당 유형이 없으면 빈 목록이다", () => {
    expect(run({ sale: "reference" })).toEqual([]);
  });

  it("유형과 카메라를 조합한다", () => {
    expect(run({ category: "display" })).toEqual(["display"]);
    expect(run({ camera: "no" })).toEqual(["heavy"]);
  });

  it("확인 중인 카메라 칸은 있음 · 없음 어느 쪽을 켜도 빠진다", () => {
    expect(run({ camera: "yes" })).toEqual(["light"]);
  });
});

describe("filterProducts 가격 · 무게 · 기능", () => {
  it("50만 이하 · 50만~80만 · 80만 이상 구간을 국내 가격으로 나눈다", () => {
    expect(run({ priceBand: "under_500" })).toEqual(["unknown"]);
    expect(run({ priceBand: "500_800" })).toEqual(["light", "heavy"]);
    expect(run({ priceBand: "over_800" })).toEqual(["display"]);
  });

  it("무게 50g 이하는 무게 값이 있는 제품만 통과한다", () => {
    expect(run({ lightWeight: true })).toEqual(["light"]);
  });

  it("국내에서 되는 기능을 고르면 그 기능이 「됨」인 제품만 남는다", () => {
    expect(run({ features: ["live_translation"] })).toEqual(["light"]);
  });
});

describe("filterProducts 도수 렌즈 · 한국어", () => {
  it("도수 렌즈 가능을 켜면 확인 중인 제품은 빠진다", () => {
    expect(run({ prescription: true })).toEqual([]);
  });

  it("확인 중 포함을 켜면 확인 중인 제품도 남는다", () => {
    expect(run({ prescription: true, prescriptionUnknownOk: true })).toEqual(["unknown", "light", "heavy", "display"]);
  });

  it("한국어 지원은 사양 칸에 값이 있어야 통과한다 (기능 표의 「됨」만으로는 안 된다)", () => {
    expect(run({ koreanSupport: true })).toEqual([]);
    const korean = makeProduct({
      id: "korean",
      specs: { ...makeProduct({ id: "x" }).specs, korean_support: spec("지원") },
      prices: [krPrice(300000)],
    });
    const picked = filterProducts([korean, light], [feature("light", "korean_voice_assistant", "works")], {
      ...DEFAULT_FILTER,
      koreanSupport: true,
    }).map((product) => product.id);
    expect(picked).toEqual(["korean"]);
  });

  it("렌즈 화면 있음 필터는 사양 값이 있는 제품만 남긴다 (유형만으로는 안 된다)", () => {
    const withSpec = makeProduct({
      id: "lens",
      category: "display",
      specs: { ...makeProduct({ id: "x" }).specs, display: spec("양안 디스플레이") },
      prices: [krPrice(900000)],
    });
    const typeOnly = makeProduct({ id: "typeonly", category: "display", prices: [krPrice(900000)] });
    const picked = filterProducts([typeOnly, withSpec], [], { ...DEFAULT_FILTER, lens: "yes" }).map((p) => p.id);
    expect(picked).toEqual(["lens"]);
  });
});

describe("sortProducts", () => {
  it("가격이 없는 제품은 뒤로 보내고 같은 가격은 이름순이다", () => {
    const sorted = sortProducts([overseas, light, makeProduct({ id: "b", name_ko: "나 안경", prices: [krPrice(599000)] })]);
    expect(sorted.map((product) => product.id)).toEqual(["light", "b", "overseas"]);
  });
});
