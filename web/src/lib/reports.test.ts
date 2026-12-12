import { describe, expect, it } from "vitest";

import {
  ACTION_LABEL,
  errorMessage,
  filterReports,
  kstToday,
  parseReports,
  roundPin,
  validateDraft,
  type ReportDraft,
} from "./reports";

const TODAY = "2026-12-11";
const KNOWN = ["ray-ban-meta", "rokid-glasses"];

function row(overrides: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    id: 1,
    store_name: "테스트 안경원",
    address: "서울특별시 중구 세종대로 1",
    product_ids: ["ray-ban-meta"],
    action: "tried",
    visited_on: "2026-12-10",
    memo: "직원이 써 보게 해 줬어요",
    pin: { lat: 37.5, lng: 127.0 },
    store_id: null,
    status: "unverified",
    created_at: "2026-12-10T10:00:00Z",
    ...overrides,
  };
}

function draft(overrides: Partial<ReportDraft> = {}): ReportDraft {
  return {
    store_name: "테스트 안경원",
    address: "서울특별시 중구 세종대로 1",
    product_ids: ["ray-ban-meta"],
    action: "tried",
    visited_on: "2026-12-10",
    memo: "",
    ...overrides,
  };
}

describe("parseReports", () => {
  it("정상 줄은 그대로 읽는다", () => {
    const [report] = parseReports({ reports: [row()] }, KNOWN);
    expect(report.store_name).toBe("테스트 안경원");
    expect(report.pin).toEqual({ lat: 37.5, lng: 127.0 });
    expect(report.status).toBe("unverified");
  });

  it("이상한 줄은 버리고 나머지는 남긴다", () => {
    const reports = parseReports(
      {
        reports: [
          row({ id: 1 }),
          row({ id: 2, action: "stolen" }),
          row({ id: 3, visited_on: "2026-02-30" }),
          row({ id: 4, pin: { lat: 35.0, lng: 127.0 } }),
          row({ id: 5, status: "pending" }),
          row({ id: 6, store_id: "BAD ID" }),
          row({ id: 7, memo: "x".repeat(1001) }),
          row({ id: 8, product_ids: ["no-such-product"] }),
          row({ id: 9, store_name: "가".repeat(41) }),
          "not an object",
          null,
        ],
      },
      KNOWN,
    );
    expect(reports.map((r) => r.id)).toEqual([1]);
  });

  it("모르는 제품 id 는 걸러내고 아는 것만 남긴다", () => {
    const [report] = parseReports({ reports: [row({ product_ids: ["rokid-glasses", "ghost"] })] }, KNOWN);
    expect(report.product_ids).toEqual(["rokid-glasses"]);
  });

  it("<script> 가 든 글 칸이 있는 줄은 버린다(금지 내용, 화면은 글자로만 그린다)", () => {
    const evil = "<script>alert(1)</script>";
    expect(parseReports({ reports: [row({ store_name: evil })] }, KNOWN)).toHaveLength(0);
  });

  it("글 칸은 cleanText 를 거쳐 읽는다(줄바꿈은 공백)", () => {
    const [report] = parseReports({ reports: [row({ memo: "가\n나" })] }, KNOWN);
    expect(report.memo).toBe("가 나");
  });

  it("응답 모양이 아니면 빈 목록", () => {
    expect(parseReports(null, KNOWN)).toEqual([]);
    expect(parseReports({ reports: "x" }, KNOWN)).toEqual([]);
    expect(parseReports("oops", KNOWN)).toEqual([]);
  });
});

describe("validateDraft", () => {
  const opts = { today: TODAY, productIds: KNOWN };

  it("맞는 값은 오류가 없다", () => {
    expect(validateDraft(draft(), opts)).toEqual({});
  });

  it("매장 이름 길이 2~40자", () => {
    expect(validateDraft(draft({ store_name: "가" }), opts).store_name).toBeTruthy();
    expect(validateDraft(draft({ store_name: "가".repeat(41) }), opts).store_name).toBeTruthy();
    expect(validateDraft(draft({ store_name: "  가나  " }), opts).store_name).toBeUndefined();
  });

  it("주소 길이 4~80자", () => {
    expect(validateDraft(draft({ address: "abc" }), opts).address).toBeTruthy();
    expect(validateDraft(draft({ address: "a".repeat(81) }), opts).address).toBeTruthy();
  });

  it("제품은 1~3개, 아는 id 만", () => {
    expect(validateDraft(draft({ product_ids: [] }), opts).product_ids).toBeTruthy();
    expect(validateDraft(draft({ product_ids: ["a", "b", "c", "d"] }), { today: TODAY, productIds: ["a", "b", "c", "d"] }).product_ids).toBeTruthy();
    expect(validateDraft(draft({ product_ids: ["ghost"] }), opts).product_ids).toBeTruthy();
  });

  it("날짜: 오늘 이전 · 180일 이내만", () => {
    expect(validateDraft(draft({ visited_on: "2026-12-12" }), opts).visited_on).toBeTruthy();
    expect(validateDraft(draft({ visited_on: TODAY }), opts).visited_on).toBeUndefined();
    expect(validateDraft(draft({ visited_on: "2026-06-13" }), opts).visited_on).toBeTruthy();
    expect(validateDraft(draft({ visited_on: "2026-06-14" }), opts).visited_on).toBeUndefined();
    expect(validateDraft(draft({ visited_on: "2026/12/10" }), opts).visited_on).toBeTruthy();
  });

  it("한마디 1000자 이하, 제어 문자 금지", () => {
    expect(validateDraft(draft({ memo: "a".repeat(1001) }), opts).memo).toBeTruthy();
    expect(validateDraft(draft({ memo: "가".repeat(1000) }), opts).memo).toBeUndefined();
    expect(validateDraft(draft({ memo: "가\u0007나" }), opts).memo).toBeTruthy();
    expect(validateDraft(draft({ memo: "줄\n바꿈" }), opts).memo).toBeUndefined();
    expect(validateDraft(draft({ memo: "" }), opts).memo).toBeUndefined();
  });

  it("금지 내용: 링크 · 전화번호 · 메일 · 꺾쇠", () => {
    expect(validateDraft(draft({ memo: "https://x.kr" }), opts).memo).toBeTruthy();
    expect(validateDraft(draft({ memo: "www.shop" }), opts).memo).toBeTruthy();
    expect(validateDraft(draft({ memo: "shop.com 보세요" }), opts).memo).toBeTruthy();
    expect(validateDraft(draft({ memo: "010-1234-5678" }), opts).memo).toBeTruthy();
    expect(validateDraft(draft({ store_name: "안경 02 123 4567" }), opts).store_name).toBeTruthy();
    expect(validateDraft(draft({ address: "help@shop 입니다" }), opts).address).toBeTruthy();
    expect(validateDraft(draft({ store_name: "<b>굵게</b>" }), opts).store_name).toBeTruthy();
  });

  it("주소의 번지 · 우편번호(7자리 이하)는 허용", () => {
    expect(validateDraft(draft({ address: "서울 중구 세종대로 110 (04524)" }), opts).address).toBeUndefined();
  });

  it("위치는 수도권 범위 안만", () => {
    expect(validateDraft(draft({ pin: { lat: 37.5, lng: 127.0 } }), opts).pin).toBeUndefined();
    expect(validateDraft(draft({ pin: { lat: 35.1, lng: 129.0 } }), opts).pin).toBeTruthy();
  });

  it("매장 id 는 [a-z0-9-] 1~80자", () => {
    expect(validateDraft(draft({ store_id: "gg-store-12" }), opts).store_id).toBeUndefined();
    expect(validateDraft(draft({ store_id: "Bad_ID" }), opts).store_id).toBeTruthy();
  });
});

describe("filterReports", () => {
  const reports = parseReports({ reports: [row({ id: 1 }), row({ id: 2, product_ids: ["rokid-glasses"], store_name: "로키드 매장" })] }, KNOWN);

  it("제품을 고르면 그 제품이 든 제보만", () => {
    expect(filterReports(reports, { productId: "rokid-glasses", query: "" }).map((r) => r.id)).toEqual([2]);
  });

  it("글자 찾기는 이름 · 주소에서 본다", () => {
    expect(filterReports(reports, { productId: null, query: "로키드" }).map((r) => r.id)).toEqual([2]);
    expect(filterReports(reports, { productId: null, query: "세종대로" }).map((r) => r.id)).toEqual([1, 2]);
  });
});

describe("기타 함수", () => {
  it("kstToday 는 서울 날짜로 센다", () => {
    // 2026-12-10 23:30 UTC = 2026-12-11 08:30 KST
    expect(kstToday(new Date("2026-12-10T23:30:00Z"))).toBe("2026-12-11");
  });

  it("roundPin 은 소수 5자리", () => {
    expect(roundPin(37.1234567)).toBe(37.12346);
  });

  it("ACTION_LABEL 과 errorMessage", () => {
    expect(ACTION_LABEL.tried).toBe("써 볼 수 있었다");
    expect(ACTION_LABEL.gone).toBe("이제 없다");
    expect(errorMessage("rate_limited")).toContain("하루");
    expect(errorMessage("turnstile_failed")).toBeTruthy();
    expect(errorMessage("what-is-this")).toContain("잠시 뒤 다시 시도해 주세요");
  });
});
