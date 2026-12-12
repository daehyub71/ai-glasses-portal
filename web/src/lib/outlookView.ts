// 출시 예정 칩 · 정렬 (순수 함수). expected 는 자유 글이라 연도 · 상반기 · 하반기만 읽는다.
import type { Outlook } from "./types";

/** 칩 종류. kr 은 국내 출시 가능성(kr_launch 가 no 가 아닌 것). */
export type OutlookChip = "all" | "official" | "press" | "rumor" | "kr";

/** 칩 조건으로 거른다. 자료 순서는 sortOutlook 이 정한다. */
export function filterOutlook(items: readonly Outlook[], chip: OutlookChip): Outlook[] {
  return items.filter((item) => {
    switch (chip) {
      case "all":
        return true;
      case "kr":
        return item.kr_launch !== "no";
      default:
        return item.label === chip;
    }
  });
}

/**
 * expected 글자에서 정렬 키를 뽑는다: 첫 연도 × 100 + 월. 「상반기」는 1월, 「하반기」는 7월로 본다.
 * 연도가 없으면 null.
 */
export function expectedSortKey(expected: string): number | null {
  const yearMatch = /(\d{4})/.exec(expected);
  if (yearMatch === null) return null;
  const year = Number(yearMatch[1]);
  const monthMatch = /\d{4}-(\d{2})/.exec(expected);
  if (monthMatch !== null) return year * 100 + Number(monthMatch[1]);
  // 상반기 · 하반기가 둘 다 나오면 먼저 나온 쪽이 이 연도의 시기다.
  const half = [
    { word: "상반기", month: 1 },
    { word: "하반기", month: 7 },
  ]
    .filter((row) => expected.includes(row.word))
    .sort((a, b) => expected.indexOf(a.word) - expected.indexOf(b.word))[0];
  return year * 100 + (half === undefined ? 0 : half.month);
}

/**
 * 시간순 정렬. 모든 항목에 연도가 읽히면 키 순서로, 하나라도 못 읽으면 자료 순서를 그대로 둔다.
 */
export function sortOutlook(items: readonly Outlook[]): Outlook[] {
  const keys = items.map((item) => expectedSortKey(item.expected));
  if (keys.some((key) => key === null)) return [...items];
  return items
    .map((item, index) => ({ item, key: keys[index] as number, index }))
    .sort((a, b) => a.key - b.key || a.index - b.index)
    .map((row) => row.item);
}
