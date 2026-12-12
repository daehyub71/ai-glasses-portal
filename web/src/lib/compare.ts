// 나란히 비교 (F18 · F19) 의 순수 함수: 고른 목록 · 사양 줄 · 기능 줄 · 다른 점 판정.
import { displayPrice } from "./productView";
import type { FeatureKr, FeatureKey, FeatureStatus, Product, SpecValue } from "./types";

/** 한 번에 비교할 최대 제품 수. */
export const COMPARE_LIMIT = 3;

/** 고른 목록을 기억하는 localStorage 키 (제품 목록 화면이 쓴다). */
export const COMPARE_STORAGE_KEY = "agp.compare";

/** 사양 줄 한 칸: 글자 · 출처 주소 · 확인 날짜. 값이 「확인 중」이면 출처는 null. */
export interface SpecCell {
  text: string;
  sourceUrl: string | null;
  checkedAt: string | null;
}

/** 사양 줄 한 개. */
export interface SpecRow {
  label: string;
  cells: SpecCell[];
}

/** 기능 줄 한 칸: 상태 · 자료 메모 · 출처 주소 · 확인 날짜. */
export interface FeatureCell {
  productId: string;
  status: FeatureStatus;
  note: string;
  sourceUrl: string | null;
  checkedAt: string | null;
}

/** 기능 줄 한 개 (F19). */
export interface FeatureRow {
  feature: FeatureKey;
  label: string;
  cells: FeatureCell[];
}

const UNKNOWN = "확인 중";

/** 기능 줄의 순서와 이름 (화면 표 머리). */
export const FEATURE_ORDER: readonly { feature: FeatureKey; label: string }[] = [
  { feature: "korean_voice_assistant", label: "한국어 음성 비서" },
  { feature: "live_translation", label: "실시간 번역" },
  { feature: "navigation", label: "길 안내" },
  { feature: "photo_video", label: "사진 · 영상" },
  { feature: "calls_messages", label: "통화 · 메시지" },
  { feature: "music", label: "음악" },
  { feature: "companion_app_kr", label: "앱 한국어" },
];

const CATEGORY_LABEL: Record<Product["category"], string> = {
  voice_camera: "음성 · 카메라형",
  display: "디스플레이형",
  reference_xr: "참고용 XR",
};

/** 제품 id 목록을 주소 값에서 읽는다. 모르는 id 는 버리고 중복은 한 번만, 최대 `max` 개. */
export function parseIds(raw: string | null | undefined, products: readonly Product[], max = COMPARE_LIMIT): string[] {
  if (raw === null || raw === undefined || raw === "") return [];
  return pickKnown(raw.split(","), products, max);
}

/** localStorage 의 문자열 배열 JSON 을 읽는다. 모양이 다르면 빈 배열. */
export function parseStoredIds(raw: string | null, products: readonly Product[], max = COMPARE_LIMIT): string[] {
  if (raw === null) return [];
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed) || !parsed.every((item) => typeof item === "string")) return [];
    return pickKnown(parsed as string[], products, max);
  } catch {
    return [];
  }
}

function pickKnown(candidates: readonly string[], products: readonly Product[], max: number): string[] {
  const known = new Set(products.map((product) => product.id));
  const picked: string[] = [];
  for (const raw of candidates) {
    const id = raw.trim();
    if (known.has(id) && !picked.includes(id)) picked.push(id);
    if (picked.length >= max) break;
  }
  return picked;
}

/** 제품을 더한다. 이미 있거나 가득 차면 그대로. */
export function addCompareId(ids: readonly string[], id: string, max = COMPARE_LIMIT): string[] {
  if (ids.includes(id) || ids.length >= max) return [...ids];
  return [...ids, id];
}

/** 제품을 뺀다. */
export function removeCompareId(ids: readonly string[], id: string): string[] {
  return ids.filter((item) => item !== id);
}

/** 고른 목록을 주소로 바꾼다. 없으면 경로만. */
export function buildCompareHref(ids: readonly string[]): string {
  return ids.length === 0 ? "/compare/" : `/compare/?ids=${ids.join(",")}`;
}

const UNKNOWN_CELL: SpecCell = { text: UNKNOWN, sourceUrl: null, checkedAt: null };

/** 사양 칸: 값이 있으면 그 값과 출처 · 확인 날짜, 없으면 「확인 중」. */
function specCell(value: SpecValue | null, format: (raw: string | number) => string = String): SpecCell {
  if (value === null) return UNKNOWN_CELL;
  return { text: format(value.value), sourceUrl: value.source_url, checkedAt: value.checked_at };
}

/** 국내 대표 가격 칸: 「517,500원 ~부터」 · 해외 현지 · 없으면 「확인 중」. 출처는 가격 줄의 것. */
export function priceCell(product: Product): SpecCell {
  const price = displayPrice(product);
  if (price === null) return UNKNOWN_CELL;
  return { text: price.text, sourceUrl: price.sourceUrl, checkedAt: price.checkedAt };
}

function overseasText(product: Product): string | null {
  return product.overseas === null ? null : `해외 ${product.overseas.countries.join(", ")}`;
}

function otherText(product: Product): string {
  const parts = [
    product.released_kr !== null ? `국내 출시 ${product.released_kr}` : null,
    overseasText(product),
  ].filter((part): part is string => part !== null);
  return parts.length > 0 ? parts.join(" · ") : UNKNOWN;
}

const CATEGORY_CELL = (product: Product): SpecCell => ({ text: CATEGORY_LABEL[product.category], sourceUrl: null, checkedAt: null });

/** 사양 줄 (항목 순서 고정) + 맨 뒤 가격 줄. 렌즈 화면은 사양 값만 쓴다(유형 줄에서 따로 보인다). */
export function buildSpecRows(products: readonly Product[]): SpecRow[] {
  const column = (read: (product: Product) => SpecCell): SpecCell[] => products.map(read);
  return [
    { label: "유형", cells: column(CATEGORY_CELL) },
    { label: "렌즈 화면", cells: column((product) => specCell(product.specs.display)) },
    {
      label: "무게",
      cells: column((product) => specCell(product.specs.weight_g, (raw) => `${raw}g`)),
    },
    { label: "배터리", cells: column((product) => specCell(product.specs.battery)) },
    { label: "카메라", cells: column((product) => specCell(product.specs.camera)) },
    { label: "AI 비서", cells: column((product) => specCell(product.specs.assistant)) },
    { label: "한국어 지원", cells: column((product) => specCell(product.specs.korean_support)) },
    { label: "도수 렌즈", cells: column((product) => specCell(product.specs.prescription)) },
    { label: "연동 기기", cells: column((product) => specCell(product.specs.companion)) },
    { label: "그 밖", cells: column((product) => ({ text: otherText(product), sourceUrl: null, checkedAt: null })) },
    { label: "가격", cells: column(priceCell) },
  ];
}

/** 사양 줄에서 제품마다 값이 다르면 true (다른 점만 보기). */
export function isDifferent(row: SpecRow): boolean {
  return new Set(row.cells.map((cell) => cell.text)).size > 1;
}

/** 기능 줄: 모든 기능을 고정 순서로, 자료가 없는 칸은 「확인 중」(checking). */
export function buildFeatureRows(products: readonly Product[], features: readonly FeatureKr[]): FeatureRow[] {
  return FEATURE_ORDER.map(({ feature, label }) => ({
    feature,
    label,
    cells: products.map((product) => {
      const found = features.find((item) => item.product_id === product.id && item.feature === feature);
      if (found === undefined) {
        return { productId: product.id, status: "checking", note: "", sourceUrl: null, checkedAt: null };
      }
      return {
        productId: product.id,
        status: found.status,
        note: found.note,
        sourceUrl: found.source_url,
        checkedAt: found.checked_at,
      };
    }),
  }));
}

/** 기능 줄에서 상태가 제품마다 다르면 true. */
export function isFeatureDifferent(row: FeatureRow): boolean {
  return new Set(row.cells.map((cell) => cell.status)).size > 1;
}
