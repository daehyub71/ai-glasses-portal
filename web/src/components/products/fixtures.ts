// 테스트용 제품 자료 만들기. 실제 자료 대신 고정된 작은 값을 쓴다.
import type { FeatureKr, Product, ProductPrice, ProductSpecs, SpecValue } from "@/lib/types";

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

/** 테스트용 제품 한 종. 빠진 칸은 기본값(국내 판매 · 음성 · 카메라형)으로 채운다. */
export function makeProduct(overrides: Partial<Product> & { id: string }): Product {
  return {
    name_ko: overrides.id,
    name_en: overrides.id,
    maker: "테스트 제조사",
    category: "voice_camera",
    status: "kr_released",
    released_kr: "2026-01-01",
    summary: "테스트 요약",
    official_url: null,
    specs: { ...EMPTY_SPECS },
    sellers: [],
    prices: [],
    image: null,
    overseas: null,
    sources: [{ url: "https://example.com/price", kind: "official", note: "테스트" }],
    checked_at: "2026-12-11",
    ...overrides,
  };
}

/** 사양 한 칸. */
export function spec(value: string | number): SpecValue {
  return { value, source_url: "https://example.com/spec", checked_at: "2026-12-11" };
}

/** 원화 가격 한 줄. */
export function krPrice(list: number, sale: number | null = null, model = "기본"): ProductPrice {
  return {
    model,
    list_price: list,
    sale_price: sale,
    currency: "KRW",
    source_url: "https://example.com/price",
    checked_at: "2026-12-11",
  };
}

/** 기능 한 줄. */
export function feature(productId: string, key: FeatureKr["feature"], status: FeatureKr["status"]): FeatureKr {
  return {
    product_id: productId,
    feature: key,
    status,
    note: "테스트",
    source_url: null,
    checked_at: "2026-12-11",
  };
}
