"use client";

// 비교 바구니 상태: localStorage("agp.compare")에 담아 새로 고쳐도 남긴다.
// 저장소가 막힌 브라우저에서도 화면이 깨지지 않게 읽기 · 쓰기를 감싼다.
import { useCallback, useEffect, useState } from "react";

import { getProducts } from "@/lib/data";
import { COMPARE_KEY, readBasket, toggleBasket } from "@/lib/productView";

/** 자료에 있는 제품 id 만 바구니에 남긴다. */
const KNOWN_IDS = getProducts().map((product) => product.id);

function readStored(): string[] {
  try {
    return readBasket(window.localStorage.getItem(COMPARE_KEY), KNOWN_IDS);
  } catch {
    return [];
  }
}

function writeStored(basket: readonly string[]): void {
  try {
    window.localStorage.setItem(COMPARE_KEY, JSON.stringify(basket));
  } catch {
    // 저장이 막혀도 이번 화면에서는 담긴 상태를 보인다.
  }
}

/** 비교 바구니 목록과 담기 · 빼기. 첫 그림 뒤에 저장소에서 읽는다(정적 내보내기 호환). */
export function useCompareBasket(): { basket: string[]; toggle: (id: string) => void } {
  const [basket, setBasket] = useState<string[]>([]);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    // 외부 저장소(localStorage)에서 한 번 읽는 동기화다. 첫 그림은 빈 바구니로 맞춘다(서버 그림과 어긋나지 않게).
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setBasket(readStored());
    setReady(true);
  }, []);

  useEffect(() => {
    if (ready) writeStored(basket);
  }, [basket, ready]);

  const toggle = useCallback((id: string) => setBasket((prev) => toggleBasket(prev, id)), []);

  return { basket, toggle };
}
