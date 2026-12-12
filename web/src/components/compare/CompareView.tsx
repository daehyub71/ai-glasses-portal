"use client";

// 나란히 비교 화면의 상태: 고른 목록(주소 ?ids= 와 localStorage 를 같이 맞춘다), 칩, 더하기, 다른 점만 보기.
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, useSyncExternalStore } from "react";

import { Chip } from "@/components/ui";
import {
  addCompareId,
  buildCompareHref,
  buildFeatureRows,
  buildSpecRows,
  COMPARE_LIMIT,
  COMPARE_STORAGE_KEY,
  isDifferent,
  isFeatureDifferent,
  parseIds,
  parseStoredIds,
  removeCompareId,
} from "@/lib/compare";
import type { FeatureKr, Product } from "@/lib/types";

import { CompareTable } from "./CompareTable";

interface CompareViewProps {
  products: Product[];
  features: FeatureKr[];
}

/** 같은 탭에서 목록이 바뀌었음을 알리는 사건 이름 (storage 사건은 다른 탭에만 온다). */
const CHANGE_EVENT = "agp-compare-change";

function subscribe(onChange: () => void): () => void {
  window.addEventListener("storage", onChange);
  window.addEventListener(CHANGE_EVENT, onChange);
  return () => {
    window.removeEventListener("storage", onChange);
    window.removeEventListener(CHANGE_EVENT, onChange);
  };
}

function readStorage(): string | null {
  try {
    return localStorage.getItem(COMPARE_STORAGE_KEY);
  } catch {
    return null;
  }
}

/** 제품 목록을 칩 · 표로 보여 주는 클라이언트 화면. */
export function CompareView({ products, features }: CompareViewProps) {
  const router = useRouter();
  const raw = useSearchParams().get("ids");
  // 고른 목록의 원천: 주소(있으면) → 없으면 localStorage. 서버 렌더에서는 빈 목록.
  const storedRaw = useSyncExternalStore(subscribe, readStorage, () => null);
  const storedIds = parseStoredIds(storedRaw, products);
  const ids = raw !== null ? parseIds(raw, products) : storedIds;
  const [pickerOpen, setPickerOpen] = useState(false);
  const [diffOnly, setDiffOnly] = useState(false);

  // 주소에 ids 가 없는데 저장된 목록이 있으면 주소를 그 목록으로 맞춘다.
  useEffect(() => {
    const stored = parseStoredIds(storedRaw, products);
    if (raw === null && stored.length > 0) router.replace(buildCompareHref(stored));
  }, [raw, storedRaw, products, router]);

  function update(next: string[]) {
    try {
      localStorage.setItem(COMPARE_STORAGE_KEY, JSON.stringify(next));
    } catch {
      // 저장이 막혀도 주소로는 같은 목록을 보여 준다.
    }
    window.dispatchEvent(new Event(CHANGE_EVENT));
    router.replace(buildCompareHref(next));
  }

  const selected = ids.flatMap((id) => products.filter((product) => product.id === id));
  const candidates = products.filter((product) => !ids.includes(product.id));
  const full = ids.length >= COMPARE_LIMIT;

  const specRows = buildSpecRows(selected);
  const featureRows = buildFeatureRows(selected, features);
  const shownSpecRows = diffOnly ? specRows.filter(isDifferent) : specRows;
  const shownFeatureRows = diffOnly ? featureRows.filter(isFeatureDifferent) : featureRows;

  if (selected.length === 0) {
    return (
      <div className="flex flex-col items-start gap-4">
        <p className="text-lg font-bold">비교할 제품을 골라 주세요</p>
        <Link href="/products/" className="rounded-full bg-accent px-5 py-3 font-bold text-white">
          제품 고르기 →
        </Link>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-wrap items-center gap-2.5">
        {selected.map((product) => (
          <span
            key={product.id}
            className="inline-flex items-center gap-2 rounded-full bg-accent py-2 pl-4 pr-2 text-[15px] font-bold text-white"
          >
            {product.name_ko}
            <button
              type="button"
              aria-label={`${product.name_ko} 빼기`}
              onClick={() => update(removeCompareId(ids, product.id))}
              className="rounded-full px-2 hover:bg-white/20"
            >
              ✕
            </button>
          </span>
        ))}
        <button
          type="button"
          disabled={full}
          aria-expanded={pickerOpen}
          onClick={() => setPickerOpen((open) => !open)}
          className="inline-flex items-center rounded-full border border-dashed border-ink px-4 py-2 text-[15px] font-bold text-ink disabled:cursor-not-allowed disabled:opacity-40"
        >
          + 제품 더하기
        </button>
        <Chip active={diffOnly} onClick={() => setDiffOnly((on) => !on)}>
          다른 점만 보기
        </Chip>
        <span className="text-sm text-muted">최대 {COMPARE_LIMIT}개</span>
      </div>

      {pickerOpen && !full && (
        <div className="flex flex-wrap gap-2.5 rounded-[22px] bg-surface p-5 shadow-[0_6px_24px_rgba(8,20,45,0.08)]">
          {candidates.map((product) => (
            <Chip
              key={product.id}
              onClick={() => {
                update(addCompareId(ids, product.id));
                setPickerOpen(false);
              }}
            >
              {product.name_ko}
            </Chip>
          ))}
        </div>
      )}

      <CompareTable products={selected} specRows={shownSpecRows} featureRows={shownFeatureRows} />
    </div>
  );
}
