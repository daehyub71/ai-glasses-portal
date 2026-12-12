"use client";

// 제품 상세의 「비교에 담기」: 담고 빼기, 세 개가 차면 안내, 옆에 비교 화면 링크.
import Link from "next/link";

import { MAX_COMPARE } from "@/lib/productView";

import { useCompareBasket } from "./useCompareBasket";

export function CompareToggle({ productId }: { productId: string }) {
  const { basket, toggle } = useCompareBasket();
  const checked = basket.includes(productId);
  const full = !checked && basket.length >= MAX_COMPARE;

  return (
    <div className="flex flex-wrap items-center gap-2.5 text-sm font-bold">
      <button
        type="button"
        aria-pressed={checked}
        disabled={full}
        onClick={() => toggle(productId)}
        className="rounded-full bg-surface px-4 py-2.5 shadow-[0_2px_10px_rgba(8,20,45,0.12)] disabled:cursor-not-allowed disabled:opacity-40"
      >
        {checked ? "담김 · 빼기" : "비교에 담기"}
      </button>
      {full && (
        <span className="text-xs font-normal text-muted">비교는 최대 {MAX_COMPARE}개입니다. 하나를 빼고 담으세요.</span>
      )}
      <Link href="/compare/" className="rounded-full border border-ink px-4 py-2.5">
        비교 보기 →
      </Link>
    </div>
  );
}
