// 제품 화면용 표시 값: 대표 가격 · 가격 근거 종류 · 사양 요점 · 기능 이름 · 비교 바구니 규칙.
import { formatPrice } from "./format";
import type { FeatureKey, Product, ProductPrice, ProductSpecs, SourceKind, SpecValue } from "./types";

/** 비교 바구니를 담는 localStorage 키. */
export const COMPARE_KEY = "agp.compare";
/** 비교에 담을 수 있는 최대 제품 수. */
export const MAX_COMPARE = 3;

/** 국내에서 되는 기능 이름. */
export const FEATURE_LABEL: Record<FeatureKey, string> = {
  korean_voice_assistant: "한국어 음성 비서",
  live_translation: "실시간 번역",
  navigation: "길 안내",
  photo_video: "사진 · 영상",
  calls_messages: "통화 · 메시지",
  music: "음악",
  companion_app_kr: "앱 한국어",
};

/** 출처 종류 글자. */
export const SOURCE_KIND_LABEL: Record<SourceKind, string> = {
  official: "공식",
  press: "보도",
  blog: "단서",
};

/** 대표 가격: 국내 가격 줄 가운데 가장 낮은 값. */
export interface RepresentativePrice {
  /** 원 단위 금액 (할인가가 있으면 할인가). */
  amount: number;
  /** 여러 줄이거나 「최저」 표기면 true → 「~부터」. */
  from: boolean;
  /** 가격 줄 출처 종류. sources 에서 찾지 못하면 null (표식 없이 출처만). */
  basis: SourceKind | null;
  sourceUrl: string;
  checkedAt: string;
}

/** 가격 줄 하나의 실제 금액: 할인가가 있으면 할인가. */
export function linePrice(price: ProductPrice): number {
  return price.sale_price ?? price.list_price;
}

/** 가격 줄의 출처 주소가 sources 에 있으면 그 종류를 돌려준다. */
export function basisOf(product: Product, sourceUrl: string): SourceKind | null {
  const source = product.sources.find((item) => item.url === sourceUrl);
  return source ? source.kind : null;
}

const FROM_WORDS = /최저|하한|부터/;

/** 국내 가격 줄 가운데 가장 낮은 줄을 대표 가격으로 고른다. 원화 줄이 없으면 null. */
export function representativePrice(product: Product): RepresentativePrice | null {
  const krw = product.prices.filter((price) => price.currency === "KRW");
  if (krw.length === 0) return null;
  const best = krw.reduce((low, current) => (linePrice(current) < linePrice(low) ? current : low));
  return {
    amount: linePrice(best),
    from: krw.length > 1 || FROM_WORDS.test(best.model),
    basis: basisOf(product, best.source_url),
    sourceUrl: best.source_url,
    checkedAt: best.checked_at,
  };
}

/** 대표 가격의 화면용 한 줄: 「517,500원 ~부터」 · 해외 현지는 「$199 (해외 현지)」. 출처와 확인 날짜를 함께 준다. */
export interface DisplayPrice {
  text: string;
  sourceUrl: string;
  checkedAt: string;
  basis: SourceKind | null;
}

/** 제품 카드 · 홈 · 비교가 쓰는 유일한 가격 글자. 국내 원화 줄이 없으면 첫 해외 현지 줄, 그것도 없으면 null. */
export function displayPrice(product: Product): DisplayPrice | null {
  const krw = representativePrice(product);
  if (krw !== null) {
    return {
      text: `${formatPrice(krw.amount, "KRW")}${krw.from ? " ~부터" : ""}`,
      sourceUrl: krw.sourceUrl,
      checkedAt: krw.checkedAt,
      basis: krw.basis,
    };
  }
  const local = product.prices[0];
  if (local === undefined) return null;
  return {
    text: `${formatPrice(linePrice(local), local.currency)} (해외 현지)`,
    sourceUrl: local.source_url,
    checkedAt: local.checked_at,
    basis: basisOf(product, local.source_url),
  };
}

/** 상세 가격 표에 싣는 줄: 공식 줄이 있으면 공식만, 없으면 보도 줄. 자동 수집 최저가는 싣지 않는다. */
export function publicPriceLines(product: Product): ProductPrice[] {
  const official = product.prices.filter((price) => basisOf(product, price.source_url) === "official");
  if (official.length > 0) return official;
  return product.prices.filter((price) => basisOf(product, price.source_url) === "press");
}

/** 값 판정: 있음 · 없음 · 확인 중. */
export type Tri = "yes" | "no" | "unknown";

const NO_WORDS = ["없음", "불가", "안 됨", "미지원"];

function stateOf(spec: SpecValue | null, noWords: readonly string[]): Tri {
  if (spec === null) return "unknown";
  const text = String(spec.value).trim();
  return noWords.some((word) => text.startsWith(word)) ? "no" : "yes";
}

/** 카메라: 값이 null 이면 확인 중, 「없음」으로 시작하면 없음, 그 밖은 있음. */
export function cameraState(product: Product): Tri {
  return stateOf(product.specs.camera, ["없음"]);
}

/** 렌즈 화면: 사양 값만 본다. 디스플레이형 유형이어도 사양이 null 이면 확인 중. */
export function lensState(product: Product): Tri {
  return stateOf(product.specs.display, ["없음"]);
}

/** 도수 렌즈: 「불가 · 안 됨 · 없음 · 미지원」으로 시작하면 불가. */
export function prescriptionState(product: Product): Tri {
  return stateOf(product.specs.prescription, NO_WORDS);
}

/** 한국어 지원: 사양 칸만 본다. */
export function koreanState(product: Product): Tri {
  return stateOf(product.specs.korean_support, NO_WORDS);
}

const HIGHLIGHT_ORDER: (keyof ProductSpecs)[] = [
  "display",
  "camera",
  "weight_g",
  "assistant",
  "battery",
  "korean_support",
  "prescription",
  "companion",
];

/** 사양 한 칸을 목록에 쓸 짧은 글자로 바꾼다. 뒤의 괄호 설명은 뺀다. */
export function specText(key: keyof ProductSpecs, spec: SpecValue): string {
  if (key === "weight_g") return `${spec.value}g`;
  const text = String(spec.value).replace(/\s*\([^)]*\)\s*$/, "");
  if (key === "display" && text.startsWith("없음")) return "렌즈 화면 없음";
  if (key === "camera" && text.startsWith("없음")) return "카메라 없음";
  return text;
}

/** 사양 요점: 값이 있는 칸 가운데 정해진 순서로 count 개. */
export function specHighlights(product: Product, count = 3): string[] {
  const points: string[] = [];
  for (const key of HIGHLIGHT_ORDER) {
    if (points.length >= count) break;
    const spec = product.specs[key];
    if (spec) points.push(specText(key, spec));
  }
  return points;
}

/** localStorage 에 든 글자를 비교 바구니 목록으로 읽는다. 깨졌으면 빈 목록, 자료에 없는 id 는 버린다. */
export function readBasket(raw: string | null, knownIds: readonly string[]): string[] {
  if (raw === null) return [];
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    const ids = parsed.filter((item): item is string => typeof item === "string" && knownIds.includes(item));
    return [...new Set(ids)].slice(0, MAX_COMPARE);
  } catch {
    return [];
  }
}

/** 담으면 빼고, 없으면 넣는다. 세 개가 찼으면 넣지 않는다. */
export function toggleBasket(basket: readonly string[], id: string): string[] {
  if (basket.includes(id)) return basket.filter((item) => item !== id);
  if (basket.length >= MAX_COMPARE) return [...basket];
  return [...basket, id];
}

/** 비교 화면 주소. */
export function compareHref(ids: readonly string[]): string {
  return `/compare/?ids=${ids.join(",")}`;
}
