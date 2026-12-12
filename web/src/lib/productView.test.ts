import { describe, expect, it } from "vitest";

import { makeProduct, krPrice, spec } from "@/components/products/fixtures";

import {
  MAX_COMPARE,
  basisOf,
  cameraState,
  compareHref,
  displayPrice,
  koreanState,
  lensState,
  prescriptionState,
  publicPriceLines,
  readBasket,
  representativePrice,
  specHighlights,
  toggleBasket,
} from "./productView";

describe("representativePrice", () => {
  it("원화 가격 줄이 없으면 null 이다", () => {
    const product = makeProduct({ id: "a", prices: [{ ...krPrice(100), currency: "USD" }] });
    expect(representativePrice(product)).toBeNull();
  });

  it("할인가가 있으면 할인가를 대표 가격으로 쓴다", () => {
    const product = makeProduct({ id: "a", prices: [krPrice(720000, 540000)] });
    expect(representativePrice(product)?.amount).toBe(540000);
  });

  it("원화 줄이 여럿이면 가장 낮은 값이고 「~부터」다", () => {
    const product = makeProduct({
      id: "a",
      prices: [krPrice(740000, null, "Gen 3"), krPrice(690000, 517500, "Gen 2")],
    });
    const price = representativePrice(product);
    expect(price?.amount).toBe(517500);
    expect(price?.from).toBe(true);
  });

  it("원화 줄이 하나이고 최저 표기가 없으면 「~부터」가 아니다", () => {
    const product = makeProduct({ id: "a", prices: [krPrice(599000, null, "기본")] });
    expect(representativePrice(product)?.from).toBe(false);
  });

  it("모델 이름이 최저 표기면 줄이 하나여도 「~부터」다", () => {
    const product = makeProduct({ id: "a", prices: [krPrice(400000, null, "최저 가격(공식 스토어 표기)")] });
    expect(representativePrice(product)?.from).toBe(true);
  });
});

describe("basisOf", () => {
  it("가격 줄의 출처 주소가 sources 에 있으면 그 종류를 준다", () => {
    const product = makeProduct({
      id: "a",
      sources: [{ url: "https://press.example/x", kind: "press", note: "" }],
    });
    expect(basisOf(product, "https://press.example/x")).toBe("press");
  });

  it("sources 에 없으면 null 이다", () => {
    expect(basisOf(makeProduct({ id: "a" }), "https://unknown.example")).toBeNull();
  });
});

describe("specHighlights", () => {
  it("렌즈 화면 · 카메라 · 무게 순으로 최대 3개를 쓴다", () => {
    const product = makeProduct({
      id: "a",
      specs: {
        weight_g: spec(49),
        battery: spec("9시간"),
        camera: spec("12MP (Sony)"),
        display: spec("없음 (리뷰 기준)"),
        assistant: spec("Meta AI"),
        korean_support: null,
        prescription: null,
        companion: null,
      },
    });
    expect(specHighlights(product)).toEqual(["렌즈 화면 없음", "12MP", "49g"]);
  });

  it("값이 없으면 빈 목록이다", () => {
    expect(specHighlights(makeProduct({ id: "a" }))).toEqual([]);
  });
});

describe("비교 바구니", () => {
  it("저장된 값이 없거나 깨졌으면 빈 바구니", () => {
    expect(readBasket(null, ["a"])).toEqual([]);
    expect(readBasket("{not json", ["a"])).toEqual([]);
    expect(readBasket('{"a":1}', ["a"])).toEqual([]);
  });

  it("문자열만 남기고 중복을 없애며 최대 개수까지 자른다", () => {
    expect(readBasket('["a","a",3,"b","c","d"]', ["a", "b", "c", "d"])).toEqual(["a", "b", "c"]);
    expect(MAX_COMPARE).toBe(3);
  });

  it("담지 않은 제품은 넣고 담은 제품은 뺀다", () => {
    expect(toggleBasket(["a"], "b")).toEqual(["a", "b"]);
    expect(toggleBasket(["a", "b"], "a")).toEqual(["b"]);
  });

  it("세 개가 차면 네 번째는 들어가지 않는다", () => {
    expect(toggleBasket(["a", "b", "c"], "d")).toEqual(["a", "b", "c"]);
  });

  it("비교 주소는 ids 를 쉼표로 잇는다", () => {
    expect(compareHref(["a", "b"])).toBe("/compare/?ids=a,b");
  });
});

describe("readBasket 아는 제품만", () => {
  it("자료에 없는 제품 id 는 버린다", () => {
    expect(readBasket('["gone","a"]', ["a", "b"])).toEqual(["a"]);
  });
});

describe("displayPrice (대표 가격 한 규칙)", () => {
  it("레이밴 메타 모양: 할인가가 있는 줄이 가장 낮고 「~부터」", () => {
    const product = makeProduct({
      id: "ray",
      prices: [krPrice(740000, null, "Gen 3"), krPrice(690000, 517500, "Gen 2")],
    });
    expect(displayPrice(product)?.text).toBe("517,500원 ~부터");
  });

  it("하한 · 상한 두 줄이면 하한을 「~부터」로", () => {
    const product = makeProduct({
      id: "a",
      prices: [krPrice(650000, null, "하한"), krPrice(900000, null, "상한")],
    });
    expect(displayPrice(product)?.text).toBe("650,000원 ~부터");
  });

  it("국내 가격이 없으면 해외 현지 가격 + 「(해외 현지)」", () => {
    const product = makeProduct({ id: "a", prices: [{ ...krPrice(199), currency: "USD" }] });
    expect(displayPrice(product)?.text).toBe("$199 (해외 현지)");
  });

  it("가격 줄이 없으면 null", () => {
    expect(displayPrice(makeProduct({ id: "a" }))).toBeNull();
  });

  it("출처 주소 · 확인 날짜를 함께 준다", () => {
    const product = makeProduct({ id: "a", prices: [krPrice(599000)] });
    expect(displayPrice(product)?.sourceUrl).toBe("https://example.com/price");
    expect(displayPrice(product)?.checkedAt).toBe("2026-12-11");
  });
});

describe("publicPriceLines", () => {
  it("공식 줄이 있으면 공식 줄만", () => {
    const product = makeProduct({
      id: "a",
      sources: [
        { url: "https://official.example", kind: "official", note: "" },
        { url: "https://press.example", kind: "press", note: "" },
      ],
      prices: [
        { ...krPrice(100), source_url: "https://official.example" },
        { ...krPrice(200), source_url: "https://press.example" },
      ],
    });
    expect(publicPriceLines(product).map((line) => line.list_price)).toEqual([100]);
  });

  it("공식 줄이 없으면 보도 줄을 싣는다", () => {
    const product = makeProduct({
      id: "a",
      sources: [{ url: "https://press.example", kind: "press", note: "" }],
      prices: [{ ...krPrice(200), source_url: "https://press.example" }],
    });
    expect(publicPriceLines(product).map((line) => line.list_price)).toEqual([200]);
  });
});

describe("값 판정 함수", () => {
  it("카메라: null 은 확인 중, 「없음」으로 시작하면 없음, 그 밖은 있음", () => {
    expect(cameraState(makeProduct({ id: "a" }))).toBe("unknown");
    expect(cameraState(makeProduct({ id: "a", specs: { ...makeProduct({ id: "x" }).specs, camera: spec("없음") } }))).toBe("no");
    expect(cameraState(makeProduct({ id: "a", specs: { ...makeProduct({ id: "x" }).specs, camera: spec("12MP") } }))).toBe("yes");
  });

  it("렌즈 화면: 디스플레이형이어도 사양 값이 null 이면 확인 중", () => {
    expect(lensState(makeProduct({ id: "a", category: "display" }))).toBe("unknown");
    expect(lensState(makeProduct({ id: "a", specs: { ...makeProduct({ id: "x" }).specs, display: spec("없음 (리뷰 기준)") } }))).toBe("no");
  });

  it("도수 렌즈 · 한국어: 불가 · 안 됨 · 없음 · 미지원으로 시작하면 불가, null 은 확인 중", () => {
    const base = makeProduct({ id: "a" });
    expect(prescriptionState(base)).toBe("unknown");
    expect(koreanState(base)).toBe("unknown");
    const rx = makeProduct({ id: "a", specs: { ...base.specs, prescription: spec("불가 (공식 확인)") } });
    expect(prescriptionState(rx)).toBe("no");
    const ko = makeProduct({ id: "a", specs: { ...base.specs, korean_support: spec("지원") } });
    expect(koreanState(ko)).toBe("yes");
  });
});
