// 제품 목록 조건 필터 · 정렬. 값이 없거나 확인 중인 제품은 그 조건을 켜면 빠진다(도수 렌즈 「확인 중 포함」만 예외).
import type { FeatureKey, FeatureKr, Product, ProductCategory } from "./types";
import {
  cameraState,
  koreanState,
  lensState,
  prescriptionState,
  representativePrice,
  type Tri,
} from "./productView";

/** 판매 구분. 기본은 국내 판매. */
export type SaleFilter = "kr" | "overseas" | "reference";
export type YesNo = "yes" | "no";
/** 국내 가격 구간. 50만 이하 = 500,000 이하, 50만~80만 = 500,000 초과 800,000 이하, 80만 이상 = 800,000 초과. */
export type PriceBand = "under_500" | "500_800" | "over_800";

export interface ProductFilter {
  sale: SaleFilter;
  category: ProductCategory | null;
  camera: YesNo | null;
  lens: YesNo | null;
  priceBand: PriceBand | null;
  lightWeight: boolean;
  koreanSupport: boolean;
  prescription: boolean;
  prescriptionUnknownOk: boolean;
  features: FeatureKey[];
}

export const DEFAULT_FILTER: ProductFilter = {
  sale: "kr",
  category: null,
  camera: null,
  lens: null,
  priceBand: null,
  lightWeight: false,
  koreanSupport: false,
  prescription: false,
  prescriptionUnknownOk: false,
  features: [],
};

/** 무게(g). 숫자로 읽을 수 없으면 null. */
export function weightOf(product: Product): number | null {
  const weight = product.specs.weight_g;
  if (!weight) return null;
  const grams = Number(weight.value);
  return Number.isFinite(grams) ? grams : null;
}

/** 국내 가격 구간. */
export function priceBandOf(amount: number): PriceBand {
  if (amount <= 500000) return "under_500";
  if (amount <= 800000) return "500_800";
  return "over_800";
}

const SALE_MATCH: Record<SaleFilter, (product: Product) => boolean> = {
  kr: (product) => product.status === "kr_released",
  overseas: (product) => product.status === "overseas_only",
  reference: (product) => product.category === "reference_xr",
};

function yesNoPasses(state: Tri, want: YesNo | null): boolean {
  return want === null || state === want;
}

/** 한 제품이 현재 조건을 모두 통과하는지. */
export function matchesFilter(product: Product, features: readonly FeatureKr[], filter: ProductFilter): boolean {
  if (!SALE_MATCH[filter.sale](product)) return false;
  if (filter.category !== null && product.category !== filter.category) return false;
  if (!yesNoPasses(cameraState(product), filter.camera)) return false;
  if (!yesNoPasses(lensState(product), filter.lens)) return false;
  if (filter.priceBand !== null) {
    const price = representativePrice(product);
    if (price === null || priceBandOf(price.amount) !== filter.priceBand) return false;
  }
  if (filter.lightWeight) {
    const grams = weightOf(product);
    if (grams === null || grams > 50) return false;
  }
  if (filter.koreanSupport && koreanState(product) !== "yes") return false;
  if (filter.prescription) {
    const state = prescriptionState(product);
    const ok = state === "yes" || (filter.prescriptionUnknownOk && state === "unknown");
    if (!ok) return false;
  }
  return filter.features.every((key) =>
    features.some((row) => row.product_id === product.id && row.feature === key && row.status === "works"),
  );
}

/** 대표 가격 낮은 순, 가격 없는 제품은 뒤, 같으면 이름순. */
export function sortProducts(products: readonly Product[]): Product[] {
  return [...products].sort((a, b) => {
    const pa = representativePrice(a)?.amount ?? Number.POSITIVE_INFINITY;
    const pb = representativePrice(b)?.amount ?? Number.POSITIVE_INFINITY;
    if (pa !== pb) return pa - pb;
    return a.name_ko.localeCompare(b.name_ko, "ko");
  });
}

/** 조건에 맞는 제품을 정렬해 돌려준다. */
export function filterProducts(
  products: readonly Product[],
  features: readonly FeatureKr[],
  filter: ProductFilter,
): Product[] {
  return sortProducts(products.filter((product) => matchesFilter(product, features, filter)));
}

/** 단일 선택 칩: 같은 값을 다시 누르면 푼다. */
export function toggleOne<T>(current: T | null, value: T): T | null {
  return current === value ? null : value;
}

/** 국내에서 되는 기능 칸 토글. */
export function toggleFeature(features: readonly FeatureKey[], key: FeatureKey): FeatureKey[] {
  return features.includes(key) ? features.filter((item) => item !== key) : [...features, key];
}
