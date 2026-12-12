"use client";

// 뉴스 칩 · 찾기 · 20건씩 더 보기. 맨 위 한 건은 크게 싣는다.
import { useMemo, useState } from "react";

import { Chip } from "@/components/ui";
import { countProductIds, filterNews } from "@/lib/newsFilter";
import type { NewsItem } from "@/lib/types";

import { NewsRow } from "./NewsRow";

const PAGE_SIZE = 20;

export function NewsBrowser({ items, names }: { items: NewsItem[]; names: Record<string, string> }) {
  const [productId, setProductId] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [limit, setLimit] = useState(PAGE_SIZE);

  const productCounts = useMemo(() => countProductIds(items), [items]);
  const filtered = useMemo(() => filterNews(items, { productId, query }), [items, productId, query]);
  const shown = filtered.slice(0, limit);
  const [first, ...rest] = shown;

  const pick = (next: string | null) => {
    setProductId(next);
    setLimit(PAGE_SIZE);
  };

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap gap-2.5">
        <Chip active={productId === null} onClick={() => pick(null)}>
          전체
        </Chip>
        {productCounts.map(({ id, count }) => (
          <Chip key={id} active={productId === id} onClick={() => pick(id)}>
            {names[id] ?? id} {count}
          </Chip>
        ))}
      </div>

      <label className="flex max-w-md flex-col gap-1.5 text-sm font-bold">
        뉴스 찾기 (제목 · 매체)
        <input
          type="search"
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            setLimit(PAGE_SIZE);
          }}
          placeholder="예: 젠틀몬스터 · 매체 이름"
          className="rounded-full bg-surface px-5 py-3 text-base font-normal text-ink shadow-[0_2px_10px_rgba(8,20,45,0.12)]"
        />
      </label>

      <p className="text-sm text-muted">
        {filtered.length}건 중 {shown.length}건
      </p>

      {first !== undefined && (
        <div className="flex flex-col rounded-[22px] bg-surface px-6 shadow-[0_6px_24px_rgba(8,20,45,0.08)]">
          <NewsRow item={first} names={names} big />
          {rest.map((item) => (
            <NewsRow key={item.id} item={item} names={names} />
          ))}
        </div>
      )}

      {filtered.length === 0 && <p className="text-muted">조건에 맞는 기사가 없습니다.</p>}

      {shown.length < filtered.length && (
        <button
          type="button"
          onClick={() => setLimit((value) => value + PAGE_SIZE)}
          className="self-center rounded-full border border-ink px-6 py-3 font-bold text-ink"
        >
          더 보기
        </button>
      )}
    </div>
  );
}
