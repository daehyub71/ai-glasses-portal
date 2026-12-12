import { describe, expect, it } from "vitest";

import { assumptionTexts, buildImportLines, countryLabel } from "./importView";
import type { DutyScenario, ImportCost, Product } from "./types";

const products = [{ id: "halo", name_ko: "브릴리언트 랩스 헤일로" }] as Product[];

const halo: ImportCost = {
  product_id: "halo",
  model: "Halo",
  price: 399,
  currency: "USD",
  fx: { krw: 1328.2, as_of: "2026-12-11" },
  shipping_assumed: 0,
  estimates: [
    { scenario_id: "zero", label: "관세 0%로 분류될 때", duty: 0, vat: 52995, total: 582946, exempt: false },
    { scenario_id: "basic8", label: "관세 8%로 분류될 때", duty: 42396, vat: 57234, total: 629581, exempt: false },
  ],
  rule_ids: ["customs_fx"],
};

const euro: ImportCost = {
  product_id: "halo",
  model: "EUR 모델",
  price: 899,
  currency: "EUR",
  fx: { krw: 0, as_of: "2026-12-11" },
  shipping_assumed: 0,
  estimates: [],
  rule_ids: [],
  skipped: "환율 없음",
};

describe("buildImportLines", () => {
  it("제품 가격 줄 하나가 경우마다 한 줄이 되고 자료 값을 그대로 쓴다", () => {
    const lines = buildImportLines([halo], products);
    expect(lines).toHaveLength(2);
    expect(lines[0]).toMatchObject({
      productName: "브릴리언트 랩스 헤일로",
      model: "Halo",
      localPrice: "$399",
      scenarioLabel: "관세 0%로 분류될 때",
      duty: "0원",
      vat: "52,995원",
      total: "582,946원",
      exempt: false,
      skipped: false,
    });
    expect(lines[1].duty).toBe("42,396원");
    expect(lines[1].total).toBe("629,581원");
  });

  it("적용 환율과 기준일, 배송비 가정을 글자로 붙인다", () => {
    const [line] = buildImportLines([halo], products);
    expect(line.fxText).toBe("1,328.2원 (기준 2026-12-11)");
    expect(line.shippingText).toBe("$0 운임 가정");
  });

  it("환율이 없는 줄은 건너뛰지 않고 「환율 자료 없음」 한 줄로 둔다", () => {
    const lines = buildImportLines([euro], products);
    expect(lines).toHaveLength(1);
    expect(lines[0]).toMatchObject({ skipped: true, fxText: "환율 자료 없음", duty: "—", total: "—" });
  });

  it("면세 경우는 면세 표식을 켠다", () => {
    const free: ImportCost = {
      ...halo,
      estimates: [{ scenario_id: "zero", label: "관세 0%로 분류될 때", duty: 0, vat: 0, total: 529951, exempt: true }],
    };
    expect(buildImportLines([free], products)[0].exempt).toBe(true);
  });
});

describe("assumptionTexts (배송비 · 관세율 문구는 자료에서)", () => {
  const duties: DutyScenario[] = [
    { id: "zero", label: "관세 0%로 분류될 때", rate: 0, grade: "estimated", note: "" },
    { id: "basic8", label: "관세 8%로 분류될 때", rate: 0.08, grade: "estimated", note: "" },
  ];

  it("배송비가 모두 0 이면 「0으로 가정」, 관세율은 자료의 rate 로 0% · 8%", () => {
    const texts = assumptionTexts(duties, [halo]);
    expect(texts.shippingText).toBe("배송비는 0으로 가정합니다(운임 미포함).");
    expect(texts.dutyText).toBe("0% · 8%");
  });
});

describe("countryLabel", () => {
  it("판매국 자료가 없으면 확인 중, 「미확인」이 들어가면 확인 중", () => {
    expect(countryLabel(null)).toBe("확인 중");
    expect(countryLabel(["판매국 미확인"])).toBe("확인 중");
    expect(countryLabel(["미국", "독일"])).toBe("미국, 독일");
  });
});
