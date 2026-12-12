import { describe, expect, it } from "vitest";

import { makeProduct, krPrice, spec } from "@/components/products/fixtures";

import { DELIVERY, TYPE_COMPARE_IDS, specCell, splitSpec, typeCompareTable } from "./typeCompare";

const EMPTY = makeProduct({ id: "empty" }).specs;

describe("splitSpec", () => {
  it("끝의 괄호를 detail 로 떼어 낸다", () => {
    expect(splitSpec("1,200만 화소 HDR 카메라 (프레임 왼쪽)")).toEqual({
      main: "1,200만 화소 HDR 카메라",
      detail: "프레임 왼쪽",
    });
  });

  it("괄호가 없으면 detail 은 null", () => {
    expect(splitSpec("구글 제미나이")).toEqual({ main: "구글 제미나이", detail: null });
  });
});

describe("specCell", () => {
  it("음성 · 카메라형의 렌즈 화면이 null 이면 「없음」(no)", () => {
    expect(specCell(null, "display", "voice_camera")).toEqual({
      main: "없음",
      detail: "음성 · 카메라형은 렌즈 화면이 없다",
      state: "no",
    });
  });

  it("그 밖의 null 은 「확인 중」(unknown)", () => {
    expect(specCell(null, "display", "display")).toEqual({ main: "확인 중", detail: null, state: "unknown" });
    expect(specCell(null, "camera", "voice_camera")).toEqual({ main: "확인 중", detail: null, state: "unknown" });
  });

  it("「없음 (…)」은 no 이고 main 은 종류에 맞는 말, detail 은 괄호 안", () => {
    expect(specCell(spec("없음 (이 제품은 카메라가 없다)"), "camera", "voice_camera")).toEqual({
      main: "카메라 없음",
      detail: "이 제품은 카메라가 없다",
      state: "no",
    });
    expect(specCell(spec("없음"), "display", "display")).toEqual({ main: "렌즈 화면 없음", detail: null, state: "no" });
    expect(specCell(spec("없음"), "assistant", "display")).toEqual({ main: "없음", detail: null, state: "no" });
  });

  it("일반 값은 camera · display 면 yes, assistant 면 plain", () => {
    expect(specCell(spec("1,200만 화소 (프레임 왼쪽)"), "camera", "voice_camera")).toEqual({
      main: "1,200만 화소",
      detail: "프레임 왼쪽",
      state: "yes",
    });
    expect(specCell(spec("단안 디스플레이"), "display", "display").state).toBe("yes");
    expect(specCell(spec("구글 제미나이"), "assistant", "voice_camera")).toEqual({
      main: "구글 제미나이",
      detail: null,
      state: "plain",
    });
  });
});

describe("DELIVERY", () => {
  it("유형마다 정해진 정보 전달 방식을 준다", () => {
    expect(DELIVERY.voice_camera.main).toBe("소리로 안내");
    expect(DELIVERY.display.main).toBe("렌즈에 글자 표시");
  });
});

describe("typeCompareTable", () => {
  it("ids 순서대로 고르되 유형이 같은 것끼리 붙인다(음성 · 카메라 → 화면 → XR 참고)", () => {
    const products = [
      makeProduct({ id: "a", category: "display" }),
      makeProduct({ id: "b", category: "voice_camera" }),
      makeProduct({ id: "c", category: "reference_xr" }),
      makeProduct({ id: "d", category: "voice_camera" }),
    ];
    const table = typeCompareTable(products, ["a", "b", "c", "d"]);
    expect(table.columns.map((column) => column.product.id)).toEqual(["b", "d", "a", "c"]);
  });

  it("같은 유형 안에서는 ids 순서를 지키고, 자료에 없는 id 는 건너뛴다", () => {
    const products = [makeProduct({ id: "x", category: "display" }), makeProduct({ id: "y", category: "display" })];
    expect(typeCompareTable(products, ["y", "zzz", "x"]).columns.map((c) => c.product.id)).toEqual(["y", "x"]);
  });

  it("기본 ids 는 TYPE_COMPARE_IDS 이다", () => {
    expect(TYPE_COMPARE_IDS).toEqual(["samsung-gentle-monster", "ray-ban-meta", "rokid-glasses", "even-g2"]);
  });

  it("유형 묶음 span 은 같은 유형이 이어진 열 수다(2 · 2)", () => {
    const products = [
      makeProduct({ id: "a", category: "voice_camera" }),
      makeProduct({ id: "b", category: "voice_camera" }),
      makeProduct({ id: "c", category: "display" }),
      makeProduct({ id: "d", category: "display" }),
    ];
    const { groups } = typeCompareTable(products, ["a", "b", "c", "d"]);
    expect(groups.map((g) => [g.category, g.title, g.span])).toEqual([
      ["voice_camera", "음성 · 카메라형", 2],
      ["display", "화면형", 2],
    ]);
  });

  it("대표 가격 금액(priceAmount)을 원화로 주고, 가격이 없으면 null", () => {
    const priced = makeProduct({ id: "a", prices: [krPrice(720000, 540000)] });
    const none = makeProduct({ id: "b" });
    const table = typeCompareTable([priced, none], ["a", "b"]);
    expect(table.columns[0].priceAmount).toBe(540000);
    expect(table.columns[0].price?.text).toBe("540,000원");
    expect(table.columns[1].priceAmount).toBeNull();
    expect(table.columns[1].price).toBeNull();
  });

  it("무게는 숫자로 주고 값이 없으면 null", () => {
    const light = makeProduct({ id: "a", specs: { ...EMPTY, weight_g: spec(36) } });
    const none = makeProduct({ id: "b" });
    const table = typeCompareTable([light, none], ["a", "b"]);
    expect(table.columns.map((c) => c.weight)).toEqual([36, null]);
  });

  it("최저 가격 · 가장 가벼움 표식은 값이 2개 이상일 때만, 최솟값 열에 붙는다", () => {
    const cheap = makeProduct({ id: "a", prices: [krPrice(300000)], specs: { ...EMPTY, weight_g: spec(50) } });
    const dear = makeProduct({ id: "b", prices: [krPrice(500000)], specs: { ...EMPTY, weight_g: spec(40) } });
    const table = typeCompareTable([cheap, dear], ["a", "b"]);
    expect(table.columns.map((c) => c.lowestPrice)).toEqual([true, false]);
    expect(table.columns.map((c) => c.lightest)).toEqual([false, true]);
  });

  it("값이 하나뿐이면 표식이 붙지 않고, 동률이면 모두 붙는다", () => {
    const only = makeProduct({ id: "a", prices: [krPrice(300000)], specs: { ...EMPTY, weight_g: spec(40) } });
    const none = makeProduct({ id: "b" });
    const single = typeCompareTable([only, none], ["a", "b"]);
    expect(single.columns.map((c) => c.lowestPrice)).toEqual([false, false]);
    expect(single.columns.map((c) => c.lightest)).toEqual([false, false]);

    const tieA = makeProduct({ id: "a", prices: [krPrice(300000)] });
    const tieB = makeProduct({ id: "b", prices: [krPrice(300000)] });
    expect(typeCompareTable([tieA, tieB], ["a", "b"]).columns.map((c) => c.lowestPrice)).toEqual([true, true]);
  });

  it("maxPrice · maxWeight 는 null 이 아닌 값의 최댓값, 없으면 null", () => {
    const a = makeProduct({ id: "a", prices: [krPrice(300000)], specs: { ...EMPTY, weight_g: spec(50) } });
    const b = makeProduct({ id: "b", prices: [krPrice(500000)], specs: { ...EMPTY, weight_g: spec(40) } });
    const table = typeCompareTable([a, b], ["a", "b"]);
    expect(table.maxPrice).toBe(500000);
    expect(table.maxWeight).toBe(50);
    const empty = typeCompareTable([makeProduct({ id: "c" })], ["c"]);
    expect(empty.maxPrice).toBeNull();
    expect(empty.maxWeight).toBeNull();
  });
});
