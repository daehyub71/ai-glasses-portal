// 직구 예상 비용 화면 줄 만들기. 금액은 다시 계산하지 않고 자료(import_costs.json)의 값을 글자로만 바꾼다.
import { formatPrice, productName } from "./format";
import type { DutyScenario, ImportCost, Product } from "./types";

/** 표의 한 줄: 제품 가격 한 줄의 경우 하나(관세율 경우). 환율이 없으면 skipped 한 줄. */
export interface ImportLine {
  key: string;
  productName: string;
  model: string;
  localPrice: string;
  fxText: string;
  shippingText: string;
  scenarioLabel: string;
  duty: string;
  vat: string;
  total: string;
  exempt: boolean;
  skipped: boolean;
}

/** 직구 예상 비용 자료를 화면 줄로 바꾼다. 제품 이름은 products 에서 찾는다. */
export function buildImportLines(costs: readonly ImportCost[], products: readonly Product[]): ImportLine[] {
  const lines: ImportLine[] = [];
  for (const cost of costs) {
    const base = {
      key: `${cost.product_id}:${cost.model}`,
      productName: productName(products, cost.product_id),
      model: cost.model,
      localPrice: formatPrice(cost.price, cost.currency),
      shippingText: `${formatPrice(cost.shipping_assumed, cost.currency)} 운임 가정`,
    };
    if (cost.skipped !== undefined || cost.estimates.length === 0) {
      lines.push({
        ...base,
        key: `${base.key}:skipped`,
        fxText: "환율 자료 없음",
        scenarioLabel: "",
        duty: "—",
        vat: "—",
        total: "—",
        exempt: false,
        skipped: true,
      });
      continue;
    }
    const fxText = `${formatPrice(cost.fx.krw, "KRW")} (기준 ${cost.fx.as_of})`;
    for (const estimate of cost.estimates) {
      lines.push({
        ...base,
        key: `${base.key}:${estimate.scenario_id}`,
        fxText,
        scenarioLabel: estimate.label,
        duty: formatPrice(estimate.duty, "KRW"),
        vat: formatPrice(estimate.vat, "KRW"),
        total: formatPrice(estimate.total, "KRW"),
        exempt: estimate.exempt,
        skipped: false,
      });
    }
  }
  return lines;
}

/** 화면 문구: 배송비는 자료의 shipping_assumed 값, 관세율 경우는 duty_scenarios 의 rate 로 만든다. */
export function assumptionTexts(
  duties: readonly DutyScenario[],
  costs: readonly ImportCost[],
): { shippingText: string; dutyText: string } {
  const shipping = [...new Set(costs.map((cost) => formatPrice(cost.shipping_assumed, cost.currency)))];
  const allZero = costs.every((cost) => cost.shipping_assumed === 0);
  const shippingText = allZero
    ? "배송비는 0으로 가정합니다(운임 미포함)."
    : `배송비는 ${shipping.join(" · ")}으로 가정합니다(운임 미포함).`;
  const dutyText = duties.map((duty) => `${Math.round(duty.rate * 100)}%`).join(" · ");
  return { shippingText, dutyText };
}

/** 출시 국가 글자: 자료가 없거나 「미확인」이 들어가면 「확인 중」. */
export function countryLabel(countries: readonly string[] | null): string {
  if (countries === null || countries.some((country) => country.includes("미확인"))) return "확인 중";
  return countries.join(", ");
}
