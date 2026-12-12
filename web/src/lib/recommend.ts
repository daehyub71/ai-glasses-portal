// 질문으로 추천받기 (F20). AI 호출 없이 점수 규칙을 코드에 고정한다.
// 규칙: 자료에 없거나 「확인 중」인 것은 가점하지 않고 주의 칸에 적는다.
import { formatPrice } from "./format";
import { cameraState, lensState, prescriptionState } from "./productView";
import type { FeatureKr, FeatureKey, ImportCost, Product } from "./types";

/** 추천 결과 최대 개수. */
export const RECOMMEND_LIMIT = 3;

export type UseAnswer = "capture" | "translate" | "audio" | "fitness";
export type BudgetAnswer = "under_600k" | "under_1m" | "any";

/** 질문 넷의 답. */
export interface RecommendAnswers {
  /** ① 주로 무엇에 쓰나. */
  use: UseAnswer;
  /** ② 예산. */
  budget: BudgetAnswer;
  /** ③ 지금 안경을 쓰는가 (도수 렌즈 가능 여부). */
  wearsGlasses: boolean;
  /** ④ 국내 정식 판매만 볼 것인가. */
  krOnly: boolean;
}

/** 추천 결과 한 줄. */
export interface Recommendation {
  product: Product;
  score: number;
  reasons: string[];
  cautions: string[];
}

const BUDGET_LIMIT: Record<BudgetAnswer, number | null> = {
  under_600k: 600000,
  under_1m: 1000000,
  any: null,
};

/** 운동 용도에서 가볍다고 칠 무게(g) 상한. */
const LIGHT_WEIGHT_G = 50;

interface Verdict {
  points: number;
  reason?: string;
  caution?: string;
}

interface Context {
  product: Product;
  features: readonly FeatureKr[];
  answers: RecommendAnswers;
  imports: readonly ImportCost[];
}

/** 예산 비교에 쓰는 금액. 국내 원화 최저가가 있으면 그 값, 없으면 직구 예상 합계 가운데 가장 낮은 값. */
interface Budget {
  amount: number;
  imported: boolean;
}

/** 제품의 국내 최저 가격(할인가 우선). 원화 가격이 없으면 null. */
export function lowestKrwPrice(product: Product): number | null {
  const values = product.prices
    .filter((price) => price.currency === "KRW")
    .map((price) => price.sale_price ?? price.list_price);
  return values.length > 0 ? Math.min(...values) : null;
}

/** 제품의 직구 예상 합계 가운데 가장 낮은 값(원). 예상 계산이 없으면 null. */
export function lowestImportTotal(productId: string, imports: readonly ImportCost[]): number | null {
  const totals = imports
    .filter((item) => item.product_id === productId)
    .flatMap((item) => item.estimates.map((estimate) => estimate.total));
  return totals.length > 0 ? Math.min(...totals) : null;
}

function budgetOf(product: Product, imports: readonly ImportCost[]): Budget | null {
  const krw = lowestKrwPrice(product);
  if (krw !== null) return { amount: krw, imported: false };
  const total = lowestImportTotal(product.id, imports);
  return total === null ? null : { amount: total, imported: true };
}

function featureStatus(ctx: Context, feature: FeatureKey): FeatureKr["status"] | undefined {
  return ctx.features.find((item) => item.product_id === ctx.product.id && item.feature === feature)?.status;
}

/** 기능 상태에 따른 판정: 됨 = 가점, 확인 중 = 가점 없이 주의, 안 됨 = 주의. */
function featureVerdict(ctx: Context, feature: FeatureKey, label: string, points: number): Verdict {
  const status = featureStatus(ctx, feature);
  if (status === "works") return { points, reason: `국내에서 ${label} 됨` };
  if (status === "not") return { points: 0, caution: `국내에서 ${label} 안 됨` };
  return { points: 0, caution: `${label} 국내 가능 여부는 확인 중` };
}

/** 카메라: 사양이 「있음」일 때만 가점. 확인 중이면 주의. */
function cameraVerdict(ctx: Context): Verdict {
  const state = cameraState(ctx.product);
  if (state === "yes") return { points: 2, reason: `카메라 있음 — ${String(ctx.product.specs.camera?.value)}` };
  if (state === "unknown") return { points: 0, caution: "카메라 사양 확인 중" };
  return { points: 0 };
}

/**
 * 렌즈 화면: 사양이 있으면 그 값으로 가점. 사양이 확인 중이면 디스플레이형 유형만 가점(유형은 확인된 자료)하고,
 * 디스플레이형이 아니면 아무 말도 하지 않는다. 사양이 「없음」이면 주의.
 */
function lensVerdict(ctx: Context): Verdict {
  const state = lensState(ctx.product);
  if (state === "yes") return { points: 3, reason: `렌즈 화면 있음 — ${String(ctx.product.specs.display?.value)}` };
  if (state === "unknown") {
    return ctx.product.category === "display"
      ? { points: 3, reason: "디스플레이형(화면 사양은 확인 중)" }
      : { points: 0 };
  }
  return { points: 0, caution: "렌즈 화면 없음" };
}

/** 용도별 규칙 (표). 한 용도에 여러 규칙이 붙는다. */
const USE_RULES: Record<UseAnswer, (ctx: Context) => Verdict[]> = {
  capture: (ctx) => [cameraVerdict(ctx), featureVerdict(ctx, "photo_video", "사진 · 영상 촬영", 2)],
  translate: (ctx) => [lensVerdict(ctx), featureVerdict(ctx, "live_translation", "실시간 번역", 2)],
  audio: (ctx) => [
    featureVerdict(ctx, "korean_voice_assistant", "한국어 음성 비서", 2),
    featureVerdict(ctx, "calls_messages", "통화 · 메시지", 1),
    featureVerdict(ctx, "music", "음악", 1),
  ],
  fitness: (ctx) => {
    const weight = ctx.product.specs.weight_g;
    const battery = ctx.product.specs.battery;
    return [
      weight === null
        ? { points: 0, caution: "무게 확인 중" }
        : Number(weight.value) <= LIGHT_WEIGHT_G
          ? { points: 2, reason: `무게 ${weight.value}g — 가벼운 편` }
          : { points: 0 },
      battery !== null ? { points: 1, reason: `배터리 ${battery.value}` } : { points: 0 },
    ];
  },
};

/** 안경을 쓰는 사람: 도수 렌즈 가능이면 가점, 불가면 주의, 확인 중이면 주의. */
function prescriptionVerdict(ctx: Context): Verdict[] {
  if (!ctx.answers.wearsGlasses) return [];
  const state = prescriptionState(ctx.product);
  if (state === "yes") return [{ points: 2, reason: `도수 렌즈 가능: ${String(ctx.product.specs.prescription?.value)}` }];
  if (state === "no") return [{ points: 0, caution: "도수 렌즈 불가" }];
  return [{ points: 0, caution: "도수 렌즈 가능 여부는 확인 중" }];
}

/** 예산 규칙: 예산 안이면 이유(국내 가격 또는 직구 예상 합계). 예산을 넘는 제품은 excluded 에서 걸러진다. */
function budgetVerdict(ctx: Context): Verdict[] {
  if (BUDGET_LIMIT[ctx.answers.budget] === null) return [];
  const budget = budgetOf(ctx.product, ctx.imports);
  if (budget === null) return [];
  return [
    {
      points: 0,
      reason: budget.imported
        ? `직구 예상 합계 약 ${formatPrice(budget.amount, "KRW")}(예상)`
        : `국내 가격 ${formatPrice(budget.amount, "KRW")} — 예산 안`,
    },
  ];
}

/** 국내 정식 판매 여부 규칙: 직구를 허용했는데 국내 판매가 아니면 주의. */
function marketVerdict(ctx: Context): Verdict[] {
  if (ctx.product.status === "kr_released") return [];
  return [{ points: 0, caution: "국내 정식 판매 아님 — 직구 대상" }];
}

/** 예산 · 국내 판매의 걸러내기. 걸러지면 true. 예산을 정했는데 금액을 모르면 걸러낸다. */
function excluded(ctx: Context): boolean {
  if (ctx.answers.krOnly && ctx.product.status !== "kr_released") return true;
  const limit = BUDGET_LIMIT[ctx.answers.budget];
  if (limit === null) return false;
  const budget = budgetOf(ctx.product, ctx.imports);
  return budget === null || budget.amount > limit;
}

/** 정렬용 금액: 예산 금액이 없으면 맨 뒤로. */
function sortPrice(product: Product, imports: readonly ImportCost[]): number {
  return budgetOf(product, imports)?.amount ?? Number.MAX_SAFE_INTEGER;
}

function evaluate(ctx: Context): Recommendation {
  const verdicts = [
    ...USE_RULES[ctx.answers.use](ctx),
    ...prescriptionVerdict(ctx),
    ...budgetVerdict(ctx),
    ...marketVerdict(ctx),
  ];
  return {
    product: ctx.product,
    score: verdicts.reduce((sum, verdict) => sum + verdict.points, 0),
    reasons: verdicts.flatMap((verdict) => (verdict.reason !== undefined ? [verdict.reason] : [])),
    cautions: verdicts.flatMap((verdict) => (verdict.caution !== undefined ? [verdict.caution] : [])),
  };
}

/**
 * 답과 제품 자료로 추천 순위를 만든다. 점수 높은 순, 같으면 예산 금액 낮은 순, 상위 3개.
 * 조건에 맞는 제품이 없으면 빈 배열. imports 는 원화 가격이 없는 제품의 직구 예상 합계.
 */
export function recommend(
  answers: RecommendAnswers,
  products: readonly Product[],
  features: readonly FeatureKr[],
  imports: readonly ImportCost[] = [],
): Recommendation[] {
  return products
    .map((product) => ({ answers, product, features, imports }))
    .filter((ctx) => !excluded(ctx))
    .map(evaluate)
    .sort((a, b) => {
      if (b.score !== a.score) return b.score - a.score;
      return sortPrice(a.product, imports) - sortPrice(b.product, imports);
    })
    .slice(0, RECOMMEND_LIMIT);
}
