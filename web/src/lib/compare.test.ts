import { describe, expect, it } from "vitest";

import {
  addCompareId,
  buildCompareHref,
  buildFeatureRows,
  buildSpecRows,
  COMPARE_LIMIT,
  isDifferent,
  isFeatureDifferent,
  parseIds,
  parseStoredIds,
  removeCompareId,
  type SpecCell,
  type SpecRow,
} from "./compare";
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
    prices: [],
    image: null,
    overseas: null,
    sources: [{ url: "https://example.com", kind: "official", note: "" }],
    checked_at: CHECKED,
    ...overrides,
  };
}

const RAY = makeProduct({
  id: "ray",
  specs: { ...EMPTY_SPECS, weight_g: spec(51.5), camera: spec("3K 영상") },
  prices: [
    { model: "A", list_price: 740000, sale_price: null, currency: "KRW", source_url: "https://example.com", checked_at: CHECKED },
    { model: "B", list_price: 690000, sale_price: 517500, currency: "KRW", source_url: "https://example.com", checked_at: CHECKED },
  ],
});
const ROKID = makeProduct({
  id: "rokid",
  category: "display",
  specs: { ...EMPTY_SPECS, weight_g: spec(49) },
  prices: [{ model: "기본", list_price: 999000, sale_price: null, currency: "KRW", source_url: "https://example.com", checked_at: CHECKED }],
});
const SOLOS = makeProduct({
  id: "solos",
  status: "overseas_only",
  released_kr: null,
  image: null,
  overseas: { countries: ["판매국 미확인"], note: "" },
  prices: [{ model: "Airgo", list_price: 249, sale_price: null, currency: "USD", source_url: "https://example.com", checked_at: CHECKED }],
});
const PRODUCTS = [RAY, ROKID, SOLOS];

function cellsOf(texts: string[]): SpecCell[] {
  return texts.map((text) => ({ text, sourceUrl: null, checkedAt: null }));
}

function texts(row: SpecRow | undefined): string[] {
  return (row?.cells ?? []).map((cell) => cell.text);
}

function feature(product_id: string, featureKey: FeatureKr["feature"], status: FeatureKr["status"]): FeatureKr {
  return {
    product_id,
    feature: featureKey,
    status,
    note: "",
    source_url: status === "checking" ? null : "https://example.com/f",
    checked_at: CHECKED,
  };
}

describe("parseIds", () => {
  it("쉼표로 나눈 id 를 읽고 모르는 id 는 버린다", () => {
    expect(parseIds("ray,nope,rokid", PRODUCTS)).toEqual(["ray", "rokid"]);
  });

  it("최대 3개까지만 받고 중복은 한 번만 센다", () => {
    expect(parseIds("ray,ray,rokid,solos", PRODUCTS)).toEqual(["ray", "rokid", "solos"]);
    expect(COMPARE_LIMIT).toBe(3);
  });

  it("값이 없으면 빈 배열", () => {
    expect(parseIds(null, PRODUCTS)).toEqual([]);
    expect(parseIds("", PRODUCTS)).toEqual([]);
  });
});

describe("parseStoredIds", () => {
  it("문자열 배열 JSON 만 받고, 깨진 값은 빈 배열", () => {
    expect(parseStoredIds('["solos","ray"]', PRODUCTS)).toEqual(["solos", "ray"]);
    expect(parseStoredIds('{"a":1}', PRODUCTS)).toEqual([]);
    expect(parseStoredIds('[1,2]', PRODUCTS)).toEqual([]);
    expect(parseStoredIds("{깨짐", PRODUCTS)).toEqual([]);
    expect(parseStoredIds(null, PRODUCTS)).toEqual([]);
  });
});

describe("고른 목록 바꾸기 · 주소", () => {
  it("더하기는 세 개가 차면 바꾸지 않는다", () => {
    expect(addCompareId(["ray", "rokid"], "solos")).toEqual(["ray", "rokid", "solos"]);
    expect(addCompareId(["ray", "rokid", "solos"], "solos")).toEqual(["ray", "rokid", "solos"]);
    expect(addCompareId(["ray", "rokid", "solos"], "ray")).toEqual(["ray", "rokid", "solos"]);
  });

  it("빼기는 해당 id 만 뺀다", () => {
    expect(removeCompareId(["ray", "rokid"], "ray")).toEqual(["rokid"]);
  });

  it("주소는 ids 가 없으면 경로만, 있으면 쉼표 목록을 붙인다", () => {
    expect(buildCompareHref([])).toBe("/compare/");
    expect(buildCompareHref(["ray", "rokid"])).toBe("/compare/?ids=ray,rokid");
  });
});

describe("사양 줄", () => {
  it("항목 순서는 고정이고 값이 없으면 「확인 중」", () => {
    const rows = buildSpecRows([RAY, ROKID]);
    expect(rows.map((row) => row.label)).toEqual([
      "유형",
      "렌즈 화면",
      "무게",
      "배터리",
      "카메라",
      "AI 비서",
      "한국어 지원",
      "도수 렌즈",
      "연동 기기",
      "그 밖",
      "가격",
    ]);
    const weight = rows.find((row) => row.label === "무게");
    expect(texts(weight)).toEqual(["51.5g", "49g"]);
    const battery = rows.find((row) => row.label === "배터리");
    expect(texts(battery)).toEqual(["확인 중", "확인 중"]);
  });

  it("렌즈 화면은 사양 값이 없으면 디스플레이형 분류로만 「있음」, 나머지는 「확인 중」", () => {
    const rows = buildSpecRows([RAY, ROKID]);
    expect(texts(rows.find((row) => row.label === "렌즈 화면"))).toEqual(["확인 중", "확인 중"]);
    expect(texts(rows.find((row) => row.label === "유형"))).toEqual(["음성 · 카메라형", "디스플레이형"]);
  });

  it("가격은 대표 가격 한 규칙: 국내 최저(할인가 우선) 「~부터」, 해외 현지는 「(해외 현지)」", () => {
    const rows = buildSpecRows([RAY, SOLOS]);
    expect(texts(rows.find((row) => row.label === "가격"))).toEqual(["517,500원 ~부터", "$249 (해외 현지)"]);
  });

  it("값마다 출처 주소와 확인 날짜를 싣고, 「확인 중」 칸은 출처가 없다", () => {
    const rows = buildSpecRows([RAY, ROKID]);
    const weight = rows.find((row) => row.label === "무게")?.cells[0];
    expect(weight?.sourceUrl).toBe("https://example.com/spec");
    expect(weight?.checkedAt).toBe(CHECKED);
    const battery = rows.find((row) => row.label === "배터리")?.cells[0];
    expect(battery?.sourceUrl).toBeNull();
    expect(battery?.checkedAt).toBeNull();
  });

  it("다른 점만: 칸이 한 가지 값이면 같은 줄, 둘 이상이면 다른 줄", () => {
    expect(isDifferent({ label: "x", cells: cellsOf(["확인 중", "확인 중"]) })).toBe(false);
    expect(isDifferent({ label: "x", cells: cellsOf(["51.5g", "49g"]) })).toBe(true);
  });
});

describe("기능 줄 (F19)", () => {
  const features = [feature("ray", "live_translation", "works"), feature("rokid", "live_translation", "not")];

  it("자료가 없는 제품은 「확인 중」으로 보이고, 상태가 다르면 다른 줄", () => {
    const rows = buildFeatureRows([RAY, ROKID, SOLOS], features);
    const translate = rows.find((row) => row.feature === "live_translation");
    expect(translate?.cells.map((cell) => cell.status)).toEqual(["works", "not", "checking"]);
    expect(translate?.cells[2]?.note).toBe("");
    expect(isFeatureDifferent(translate!)).toBe(true);
  });

  it("출처가 있는 칸만 출처 링크를 갖는다", () => {
    const rows = buildFeatureRows([RAY, ROKID], features);
    const translate = rows.find((row) => row.feature === "live_translation");
    expect(translate?.cells[0]?.sourceUrl).toBe("https://example.com/f");
    expect(buildFeatureRows([SOLOS], []).find((row) => row.feature === "music")?.cells[0]?.sourceUrl).toBeNull();
  });
});
