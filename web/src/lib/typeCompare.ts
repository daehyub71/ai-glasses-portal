// 종류별 대표 제품 비교표 (F25): 대표 제품 고르기 · 유형 묶기 · 칸 값 나누기 · 최저 · 최댓값. 순수 함수.
import { displayPrice, representativePrice, type DisplayPrice } from "./productView";
import { CATEGORY_LABEL } from "./homeView";
import type { Product, ProductCategory, SpecValue } from "./types";

/** 비교표에 싣는 대표 제품 id (ids 순서가 기본 순서). */
export const TYPE_COMPARE_IDS = ["samsung-gentle-monster", "ray-ban-meta", "rokid-glasses", "even-g2"] as const;

/** 칸 상태: 있음 · 없음 · 확인 중 · 표식 없음(글자만). */
export type CellState = "yes" | "no" | "unknown" | "plain";

/** 표 한 칸: 굵은 큰 글자(main) + 작은 설명(detail, 없을 수 있음) + 상태. */
export interface SpecCell {
  main: string;
  detail: string | null;
  state: CellState;
}

/** 유형 머리 띠 글자. */
export const TYPE_HEAD: Record<ProductCategory, { title: string; lead: string }> = {
  voice_camera: { title: "음성 · 카메라형", lead: "귀로 듣는 AI 안경 — 스피커로 알려 주고 카메라로 본다" },
  display: { title: "화면형", lead: "눈으로 읽는 AI 안경 — 렌즈에 글자 · 정보를 띄운다" },
  reference_xr: { title: "XR 참고형", lead: "눈앞에 큰 화면 — 영상 시청용" },
};

/** 정보 전달 방식 (유형에서 정해진다). */
export const DELIVERY: Record<ProductCategory, SpecCell> = {
  voice_camera: { main: "소리로 안내", detail: "스피커 · 화면 없음", state: "plain" },
  display: { main: "렌즈에 글자 표시", detail: "자막 · 번역 · 알림을 눈앞에", state: "plain" },
  reference_xr: { main: "눈앞 큰 화면", detail: "영상 시청용", state: "plain" },
};

/** 비교표 한 열(제품 한 종). */
export interface TypeCompareColumn {
  product: Product;
  categoryLabel: string;
  price: DisplayPrice | null;
  /** 막대 · 최저 표시에 쓰는 원화 금액. 원화 가격이 없으면 null. */
  priceAmount: number | null;
  delivery: SpecCell;
  display: SpecCell;
  camera: SpecCell;
  assistant: SpecCell;
  /** 무게 g. 값이 없으면 null. */
  weight: number | null;
  /** 이 열이 표 안에서 가장 낮은 가격인가 (값이 2개 이상일 때만, 동률이면 모두 true). */
  lowestPrice: boolean;
  /** 이 열이 표 안에서 가장 가벼운가 (값이 2개 이상일 때만, 동률이면 모두 true). */
  lightest: boolean;
}

/** 유형 묶음: 머리 띠 한 칸이 몇 열에 걸치는지. */
export interface TypeGroup {
  category: ProductCategory;
  title: string;
  lead: string;
  span: number;
}

export interface TypeCompareTable {
  columns: TypeCompareColumn[];
  groups: TypeGroup[];
  /** 막대 길이 기준(표 안 최댓값). 값이 하나도 없으면 null. */
  maxPrice: number | null;
  maxWeight: number | null;
}

/** 유형을 표에서 묶는 순서. */
const CATEGORY_ORDER: Record<ProductCategory, number> = {
  voice_camera: 0,
  display: 1,
  reference_xr: 2,
};

/** 끝의 괄호 하나 `(…)` 를 떼어 detail 로 준다(괄호 기호는 뺀다). 괄호가 없으면 detail null. */
export function splitSpec(value: string): { main: string; detail: string | null } {
  const match = /^(.*?)\s*\(([^()]*)\)\s*$/.exec(value.trim());
  if (match === null) return { main: value.trim(), detail: null };
  return { main: match[1].trim(), detail: match[2].trim() };
}

/** 사양 한 칸을 표 칸 값으로 바꾼다. null · 「없음」 · 일반 값을 구분한다. */
export function specCell(
  spec: SpecValue | null,
  kind: "camera" | "display" | "assistant",
  category: ProductCategory,
): SpecCell {
  if (spec === null) {
    if (kind === "display" && category === "voice_camera") {
      return { main: "없음", detail: "음성 · 카메라형은 렌즈 화면이 없다", state: "no" };
    }
    return { main: "확인 중", detail: null, state: "unknown" };
  }
  const { main, detail } = splitSpec(String(spec.value));
  if (main.startsWith("없음")) {
    const noMain = kind === "camera" ? "카메라 없음" : kind === "display" ? "렌즈 화면 없음" : "없음";
    return { main: noMain, detail, state: "no" };
  }
  return { main, detail, state: kind === "assistant" ? "plain" : "yes" };
}

/** 무게 사양을 숫자로. 값이 없거나 숫자가 아니면 null. */
function weightOf(product: Product): number | null {
  const weight = product.specs.weight_g;
  if (weight === null) return null;
  const value = Number(weight.value);
  return Number.isNaN(value) ? null : value;
}

/** 값이 2개 이상일 때만 최솟값과 같은 열을 true 로 표시한다. */
function markLowest(values: (number | null)[]): boolean[] {
  const present = values.filter((value): value is number => value !== null);
  if (present.length < 2) return values.map(() => false);
  const low = Math.min(...present);
  return values.map((value) => value !== null && value === low);
}

/** 이어진 같은 유형을 묶어 머리 띠 칸을 만든다. */
function groupsOf(columns: TypeCompareColumn[]): TypeGroup[] {
  const groups: TypeGroup[] = [];
  for (const column of columns) {
    const { category } = column.product;
    const last = groups[groups.length - 1];
    if (last !== undefined && last.category === category) {
      last.span += 1;
    } else {
      groups.push({ category, ...TYPE_HEAD[category], span: 1 });
    }
  }
  return groups;
}

/** 표 값이 있는 것 가운데 최댓값. 없으면 null. */
function maxOf(values: (number | null)[]): number | null {
  const present = values.filter((value): value is number => value !== null);
  return present.length === 0 ? null : Math.max(...present);
}

/**
 * ids 순서대로 대표 제품을 고르고(자료에 없는 id 는 건너뜀), 유형이 같은 것끼리 붙도록 안정 정렬한 뒤 표를 만든다.
 * 같은 유형 안에서는 ids 순서를 지킨다.
 */
export function typeCompareTable(
  products: readonly Product[],
  ids: readonly string[] = TYPE_COMPARE_IDS,
): TypeCompareTable {
  const picked = ids.flatMap((id) => {
    const found = products.find((product) => product.id === id);
    return found === undefined ? [] : [found];
  });
  const sorted = [...picked].sort((a, b) => CATEGORY_ORDER[a.category] - CATEGORY_ORDER[b.category]);

  const priceAmounts = sorted.map((product) => representativePrice(product)?.amount ?? null);
  const weights = sorted.map(weightOf);
  const lowest = markLowest(priceAmounts);
  const lightest = markLowest(weights);

  const columns: TypeCompareColumn[] = sorted.map((product, index) => {
    const { category } = product;
    const { specs } = product;
    return {
      product,
      categoryLabel: CATEGORY_LABEL[category],
      price: displayPrice(product),
      priceAmount: priceAmounts[index],
      delivery: DELIVERY[category],
      display: specCell(specs.display, "display", category),
      camera: specCell(specs.camera, "camera", category),
      assistant: specCell(specs.assistant, "assistant", category),
      weight: weights[index],
      lowestPrice: lowest[index],
      lightest: lightest[index],
    };
  });

  return {
    columns,
    groups: groupsOf(columns),
    maxPrice: maxOf(priceAmounts),
    maxWeight: maxOf(weights),
  };
}
