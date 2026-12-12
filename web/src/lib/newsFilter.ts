// 뉴스 칩 · 찾기 · 최근 7일 집계 (순수 함수).
import type { NewsItem } from "./types";

/** 제품별 건수 한 줄. */
export interface ProductCount {
  id: string;
  count: number;
}

/** 뉴스 필터 상태. productId 가 null 이면 전체. */
export interface NewsFilter {
  productId: string | null;
  query: string;
}

/**
 * 항목마다 붙은 제품 id 를 세어 건수 많은 순으로 준다 (같으면 id 순).
 * 한 항목에 같은 제품이 두 번 있어도 한 번만 센다.
 */
export function countProductIds(items: readonly { product_ids: readonly string[] }[]): ProductCount[] {
  const counts = new Map<string, number>();
  for (const item of items) {
    for (const id of new Set(item.product_ids)) {
      counts.set(id, (counts.get(id) ?? 0) + 1);
    }
  }
  return [...counts.entries()]
    .map(([id, count]) => ({ id, count }))
    .sort((a, b) => b.count - a.count || a.id.localeCompare(b.id));
}

/** 최신순 정렬한 사본. 날짜가 같으면 자료 순서를 지킨다. */
export function sortNewsByDate(items: readonly NewsItem[]): NewsItem[] {
  return [...items].sort((a, b) => (a.published_at < b.published_at ? 1 : a.published_at > b.published_at ? -1 : 0));
}

/** 「YYYY-MM-DD」에서 delta 일을 더한 날짜 글자를 돌려준다. */
function shiftDate(iso: string, delta: number): string {
  const [year, month, day] = iso.slice(0, 10).split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day + delta)).toISOString().slice(0, 10);
}

/** 칩 · 찾기 조건으로 뉴스를 거른다. 결과는 최신순. */
export function filterNews(items: readonly NewsItem[], filter: NewsFilter): NewsItem[] {
  const query = filter.query.trim().toLowerCase();
  return sortNewsByDate(items).filter((item) => {
    if (filter.productId !== null && !item.product_ids.includes(filter.productId)) return false;
    if (query === "") return true;
    return item.title.toLowerCase().includes(query) || item.publisher.toLowerCase().includes(query);
  });
}

/** 가장 늦은 기사 날짜(YYYY-MM-DD). 기사가 없으면 null. */
export function latestPublishedDate(items: readonly NewsItem[]): string | null {
  if (items.length === 0) return null;
  const latest = items.reduce((max, item) => (item.published_at > max ? item.published_at : max), "");
  return latest.slice(0, 10);
}

/**
 * 기준일(asOf, 기본은 가장 늦은 기사 날짜)을 끝으로 하는 최근 days 일(끝 날 포함) 안의 제품별 건수.
 * 기사가 없으면 빈 목록. 건수가 0 인 제품은 싣지 않는다.
 */
export function recentProductCounts(
  items: readonly NewsItem[],
  days = 7,
  asOf: string | null = latestPublishedDate(items),
): ProductCount[] {
  if (asOf === null) return [];
  const start = shiftDate(asOf, -(days - 1));
  const recent = items.filter((item) => {
    const day = item.published_at.slice(0, 10);
    return day >= start && day <= asOf;
  });
  return countProductIds(recent).filter((row) => row.count > 0);
}
