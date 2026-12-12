// 제보 규칙 한 벌(reportRules.ts) 시험: 통과 · 차단 표, 정규화, 대조(폼 · Worker 답이 같은지).
import { describe, expect, it } from "vitest";

import { validateReport } from "../../worker/validate";
import { validateDraft } from "./reports";
import { cleanText, findForbidden, forbiddenMessage } from "./reportRules";

const DRAFT_BASE = {
  store_name: "테스트 안경점",
  address: "서울 강남구 테헤란로 152 3층",
  product_ids: ["ray-ban-meta"],
  action: "tried" as const,
  visited_on: "2026-12-10",
};
const WORKER_CTX = {
  today: "2026-12-11",
  productIds: new Set(["ray-ban-meta"]),
  storeIds: new Set<string>(),
};

/** 반드시 통과해야 하는 입력. memo 칸으로 검사한다(길이 제한이 없는 칸). */
const MUST_PASS = [
  "서울 중구 세종대로 110 (04524)",
  "서울특별시 중구 세종대로 110 04524",
  "서울 강남구 테헤란로 152 3층",
  "경기 성남시 분당구 판교역로 146번길 20",
  "152 (우 06236)",
  "2026.12.10에 갔어요",
  "2026. 12. 10. 방문",
  "2026-12-10 방문",
  "가격 599,000원 1,099,000원",
  "3층 302호",
  "10:00~21:00",
  "레이밴 메타 Gen 3 진열",
  "A.Store 강남",
  "이마트 죽전점",
];

/** 반드시 막아야 하는 입력. 전화 · 링크 · 메일 · 연락 · HTML · 보이지 않는 글. */
const MUST_BLOCK: string[] = [
  "010-1234-5678",
  "０１０－１２３４－５６７８",
  "0 1 0 - 1 2 3 4 - 5 6 7 8",
  "010/1234/5678",
  "010,1234,5678",
  "010~1234~5678",
  "02)555-1234",
  "1588-1234",
  "공일공 일이삼사 오육칠팔",
  "010 일이삼사 5678",
  "٠١٠١٢٣٤٥٦٧٨",
  "evil.com",
  "evil．com",
  "evil.shop",
  "evil.site",
  "vo.la/abc",
  "me2.do/abc",
  "bit.ly/abc",
  "예시.com",
  "한글도메인.한국",
  "evil。com",
  "evil 점 com",
  "evil dot com",
  "hxxps[:]//evil[.]com",
  "abc@def",
  "abc＠def",
  "abc(at)def.xyz",
  "＜script＞",
  "카톡 아이디 glasses_sale",
  "텔레그램 glass777",
  "인스타 glasses.sale",
  "​​",
  "ㅤㅤㅤ",
  "⠀⠀",
  "‮moc.live",
  "à́̂b",
];

/** 막아야 하지만 끝내 막지 않아도 되는 입력(한계로 기록). 낱자 띄어쓰기 도메인. */
const KNOWN_LIMIT = ["e v i l . c o m"];

describe("cleanText", () => {
  it("cleantext_nfkc_and_whitespace", () => {
    expect(cleanText("  ＡＢＣ\t가\n나 다 라  ")).toBe("ABC 가 나 다 라");
  });

  it("cleantext_collapses_runs_and_trims", () => {
    expect(cleanText("   서울   중구  ")).toBe("서울 중구");
  });
});

describe("findForbidden 통과 입력", () => {
  for (const text of MUST_PASS) {
    it(`findforbidden_passes_${text}`, () => {
      expect(findForbidden(cleanText(text), "memo")).toBeNull();
    });
  }

  it("findforbidden_empty_memo_is_allowed", () => {
    expect(findForbidden("", "memo")).toBeNull();
  });
});

describe("findForbidden 차단 입력", () => {
  for (const text of MUST_BLOCK) {
    it(`findforbidden_blocks_${text.replace(/[^\p{L}\p{N}]/gu, "_")}`, () => {
      expect(findForbidden(cleanText(text), "memo")).not.toBeNull();
    });
  }

  it("findforbidden_known_limit_is_not_required", () => {
    // 한계로 둔 입력은 결과를 강제하지 않는다. 호출만 되는지 본다.
    for (const text of KNOWN_LIMIT) expect(() => findForbidden(text, "memo")).not.toThrow();
  });

  it("findforbidden_kinds_are_named", () => {
    expect(findForbidden("010-1234-5678", "memo")).toBe("phone");
    expect(findForbidden("evil.com", "memo")).toBe("link");
    expect(findForbidden("abc@def", "memo")).toBe("email");
    expect(findForbidden("카톡 아이디 glasses_sale", "memo")).toBe("contact");
    expect(findForbidden("＜script＞", "memo")).toBe("html");
    expect(findForbidden("a\u0007b", "memo")).toBe("control");
    expect(findForbidden("​​", "store_name")).toBe("invisible");
  });

  it("findforbidden_address_skips_spaced_digit_rule", () => {
    // 주소 칸은 구분자만 낀 숫자열(③)을 막지 않는다. 전화 꼴(①②)은 여전히 막는다.
    expect(findForbidden("서울 중구 1 2 3 4 5 6 7 8 9", "address")).toBeNull();
    expect(findForbidden("서울 중구 010-1234-5678", "address")).toBe("phone");
  });
});

describe("forbiddenMessage", () => {
  it("forbiddenmessage_is_korean_line_per_kind", () => {
    expect(forbiddenMessage("phone", "memo")).toBe("전화번호는 넣을 수 없습니다");
    expect(forbiddenMessage("link", "memo")).toBe("링크는 넣을 수 없습니다 — 점(.)이 든 주소 꼴을 빼 주세요");
    expect(forbiddenMessage("invisible", "store_name")).toBe("보이지 않는 글자가 들어 있습니다");
    expect(forbiddenMessage("contact", "memo")).toBe("연락처 · 메신저 아이디는 넣을 수 없습니다");
  });
});

describe("폼 · Worker 대조", () => {
  it("validators_agree_on_memo_table", () => {
    const table = [...MUST_PASS, ...MUST_BLOCK];
    for (const text of table) {
      const worker = validateReport({ ...DRAFT_BASE, memo: text, pin: null, store_id: null, turnstile_token: "t" }, WORKER_CTX);
      const draft = validateDraft({ ...DRAFT_BASE, memo: text }, { today: "2026-12-11", productIds: ["ray-ban-meta"] });
      const blockedByWorker = !worker.ok && worker.field === "memo";
      const blockedByDraft = draft.memo !== undefined;
      expect(blockedByDraft, `대조 불일치: ${text}`).toBe(blockedByWorker);
      expect(blockedByDraft, `표 기대와 다름: ${text}`).toBe(MUST_BLOCK.includes(text));
    }
  });
});
