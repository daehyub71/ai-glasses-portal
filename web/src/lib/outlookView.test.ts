import { describe, expect, it } from "vitest";

import { expectedSortKey, filterOutlook, sortOutlook } from "./outlookView";
import type { Outlook } from "./types";

function row(partial: Partial<Outlook> & Pick<Outlook, "id" | "expected">): Outlook {
  return {
    title: "동향",
    maker: "회사",
    kr_launch: "unknown",
    label: "press",
    summary: "요약",
    sources: [],
    checked_at: "2026-12-11",
    ...partial,
  };
}

describe("expectedSortKey", () => {
  it("연도 · 월 · 상반기 · 하반기를 키로 바꾼다", () => {
    expect(expectedSortKey("2027-04-01부터 시작")).toBe(202704);
    expect(expectedSortKey("2027년 상반기 (2026년 하반기에서 연기)")).toBe(202701);
    expect(expectedSortKey("2027년 하반기 ~ 2028년 상반기")).toBe(202707);
    expect(expectedSortKey("2027년 (아마)")).toBe(202700);
  });

  it("연도가 없으면 null 이다", () => {
    expect(expectedSortKey("미정")).toBeNull();
  });
});

describe("sortOutlook", () => {
  it("모든 항목에 연도가 있으면 시간순으로 정렬한다", () => {
    const items = [
      row({ id: "late", expected: "2027년 하반기" }),
      row({ id: "early", expected: "2027년 상반기" }),
      row({ id: "same", expected: "2027년 상반기" }),
    ];
    expect(sortOutlook(items).map((item) => item.id)).toEqual(["early", "same", "late"]);
  });

  it("연도를 못 읽는 항목이 있으면 자료 순서를 지킨다", () => {
    const items = [row({ id: "b", expected: "2028년" }), row({ id: "a", expected: "미정" })];
    expect(sortOutlook(items).map((item) => item.id)).toEqual(["b", "a"]);
  });
});

describe("filterOutlook", () => {
  const items = [
    row({ id: "o", expected: "2027", label: "official", kr_launch: "yes" }),
    row({ id: "p", expected: "2027", label: "press", kr_launch: "unknown" }),
    row({ id: "r", expected: "2027", label: "rumor", kr_launch: "no" }),
  ];

  it("표식 칩은 label 로, 국내 칩은 국내 출시가 아닌 것을 뺀 나머지로 거른다", () => {
    expect(filterOutlook(items, "all")).toHaveLength(3);
    expect(filterOutlook(items, "rumor").map((item) => item.id)).toEqual(["r"]);
    expect(filterOutlook(items, "kr").map((item) => item.id)).toEqual(["o", "p"]);
  });
});
