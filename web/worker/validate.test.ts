// @vitest-environment node
import { describe, expect, it } from "vitest";

import { validateReport } from "./validate";

const CTX = {
  today: "2026-12-11",
  productIds: new Set(["ray-ban-meta", "even-g2"]),
  storeIds: new Set(["gentle-monster-1a2b3c4d"]),
};

function base(overrides: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    store_name: "테스트 안경점",
    address: "서울 강남구 테헤란로 152 3층",
    product_ids: ["ray-ban-meta"],
    action: "tried",
    visited_on: "2026-12-10",
    memo: "",
    pin: null,
    store_id: null,
    turnstile_token: "t",
    ...overrides,
  };
}

function fieldOf(input: unknown): string | null {
  const r = validateReport(input, CTX);
  return r.ok ? null : r.field;
}

describe("validateReport 정상 입력", () => {
  it("validate_report_accepts_valid_input", () => {
    const r = validateReport(base(), CTX);
    expect(r.ok).toBe(true);
    if (r.ok) {
      expect(r.value.store_name).toBe("테스트 안경점");
      expect(r.value.product_ids).toEqual(["ray-ban-meta"]);
      expect(r.value.pin).toBeNull();
      expect(r.value.memo).toBe("");
    }
  });

  it("validate_report_trims_text_and_rounds_pin", () => {
    const r = validateReport(
      base({ store_name: "  가나다  ", pin: { lat: 37.123456789, lng: 127.0 } }),
      CTX,
    );
    expect(r.ok).toBe(true);
    if (r.ok) {
      expect(r.value.store_name).toBe("가나다");
      expect(r.value.pin).toEqual({ lat: 37.12346, lng: 127 });
    }
  });

  it("validate_report_accepts_every_action", () => {
    for (const action of ["tried", "bought", "displayed", "gone"]) {
      expect(validateReport(base({ action }), CTX).ok).toBe(true);
    }
  });
});

describe("validateReport 형식 · 길이 · 날짜 · pin · 제품", () => {
  it("validate_report_rejects_short_store_name", () => {
    expect(fieldOf(base({ store_name: "가" }))).toBe("store_name");
  });

  it("validate_report_rejects_long_store_name", () => {
    expect(fieldOf(base({ store_name: "가".repeat(41) }))).toBe("store_name");
  });

  it("validate_report_rejects_short_address", () => {
    expect(fieldOf(base({ address: "abc" }))).toBe("address");
  });

  it("validate_report_rejects_memo_over_1000", () => {
    expect(fieldOf(base({ memo: "가".repeat(1001) }))).toBe("memo");
    expect(validateReport(base({ memo: "가".repeat(1000) }), CTX).ok).toBe(true);
  });

  it("validate_report_turns_line_breaks_into_spaces", () => {
    const r = validateReport(base({ memo: "줄\n바꿈" }), CTX);
    expect(r.ok).toBe(true);
    if (r.ok) expect(r.value.memo).toBe("줄 바꿈");
  });

  it("validate_report_rejects_control_characters", () => {
    expect(fieldOf(base({ memo: "가\u0007나" }))).toBe("memo");
  });

  it("validate_report_rejects_unknown_store_id", () => {
    expect(fieldOf(base({ store_id: "no-such-store" }))).toBe("store_id");
  });

  it("validate_report_rejects_unknown_product", () => {
    expect(fieldOf(base({ product_ids: ["no-such-glasses"] }))).toBe("product_ids");
  });

  it("validate_report_rejects_four_products", () => {
    expect(fieldOf(base({ product_ids: ["ray-ban-meta", "even-g2", "ray-ban-meta", "even-g2"] }))).toBe(
      "product_ids",
    );
  });

  it("validate_report_rejects_empty_products", () => {
    expect(fieldOf(base({ product_ids: [] }))).toBe("product_ids");
  });

  it("validate_report_rejects_unknown_action", () => {
    expect(fieldOf(base({ action: "stole" }))).toBe("action");
  });

  it("validate_report_rejects_future_date", () => {
    expect(fieldOf(base({ visited_on: "2026-12-12" }))).toBe("visited_on");
  });

  it("validate_report_accepts_today_and_day_180_ago", () => {
    expect(validateReport(base({ visited_on: "2026-12-11" }), CTX).ok).toBe(true);
    // 2026-12-11 에서 180일 전은 2026-06-14
    expect(validateReport(base({ visited_on: "2026-06-14" }), CTX).ok).toBe(true);
  });

  it("validate_report_rejects_date_older_than_180_days", () => {
    expect(fieldOf(base({ visited_on: "2026-06-13" }))).toBe("visited_on");
  });

  it("validate_report_rejects_impossible_date_and_bad_format", () => {
    expect(fieldOf(base({ visited_on: "2026-02-30" }))).toBe("visited_on");
    expect(fieldOf(base({ visited_on: "2026/12/10" }))).toBe("visited_on");
  });

  it("validate_report_rejects_pin_outside_metro", () => {
    expect(fieldOf(base({ pin: { lat: 35.1, lng: 129.0 } }))).toBe("pin");
    expect(fieldOf(base({ pin: { lat: 37.5, lng: 128.5 } }))).toBe("pin");
  });

  it("validate_report_rejects_bad_store_id", () => {
    expect(fieldOf(base({ store_id: "Bad_ID" }))).toBe("store_id");
    expect(fieldOf(base({ store_id: "" }))).toBe("store_id");
    expect(validateReport(base({ store_id: "gentle-monster-1a2b3c4d" }), CTX).ok).toBe(true);
  });

  it("validate_report_rejects_non_object_body", () => {
    expect(fieldOf("text")).toBe("body");
    expect(fieldOf(null)).toBe("body");
  });
});

describe("validateReport 금지 내용", () => {
  const passAddresses = [
    "서울 강남구 테헤란로 152 3층",
    "경기 성남시 분당구 판교역로 146번길 20",
    "서울 강남구 테헤란로 152 (우 06236)",
  ];
  for (const address of passAddresses) {
    it(`validate_report_passes_address_${address}`, () => {
      expect(validateReport(base({ address }), CTX).ok).toBe(true);
    });
  }

  const blockedTexts = [
    "https://example.test/path",
    "www.example",
    "naver.com 에서 봄",
    "bit.kr 주소",
    "example.net",
    "a://b",
    "010-1234-5678",
    "010 1234 5678",
    "02-123-4567",
    "+82 10 1234 5678",
    "0 1 0 - 1 2 3 4 - 5 6 7 8",
    "ｈｔｔｐ://x",
    "ｗｗｗ．example",
    "user@example",
    "a@b",
    "<b>굵게</b>",
    "꺾쇠 < 가",
    "＜script＞",
    "ｈ​t​t​p 틈",
  ];
  for (const text of blockedTexts) {
    it(`validate_report_blocks_forbidden_${text}`, () => {
      const r = validateReport(base({ memo: text }), CTX);
      expect(r.ok).toBe(false);
      if (!r.ok) {
        expect(r.error).toBe("forbidden_content");
        expect(r.field).toBe("memo");
      }
    });
  }

  it("validate_report_blocks_forbidden_in_store_name_and_address", () => {
    expect(fieldOf(base({ store_name: "가 010-1234-5678" }))).toBe("store_name");
    expect(fieldOf(base({ address: "서울 강남구 example.com" }))).toBe("address");
  });
});
