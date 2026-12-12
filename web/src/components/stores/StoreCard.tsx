"use client";
// 매장 카드 한 장: 표식 · 체인 · 이름 · 주소 · 영업시간 · 취급 제품별 확인 상태 · 출처.
import { Badge, Card, SourceNote } from "@/components/ui";
import { productName } from "@/lib/format";
import type { Product, Store } from "@/lib/types";
import type { StoreMark } from "@/lib/storeFilter";

import { MARK_LABEL, MARK_TONE } from "./markView";

export interface StoreCardProps {
  store: Store;
  /** 체인 한글 이름 (없으면 id 를 쓴 것과 같다). */
  chainName: string;
  products: readonly Product[];
  mark: StoreMark | null;
  selected: boolean;
  onSelect: (id: string) => void;
}

/** 목록의 매장 카드. 누르면 선택되고 지도가 그 매장으로 옮겨 간다. */
export function StoreCard({ store, chainName, products, mark, selected, onSelect }: StoreCardProps) {
  return (
    <div id={`store-${store.id}`} className="scroll-mt-4">
      <Card className={selected ? "ring-2 ring-accent" : ""}>
        <button
          type="button"
          onClick={() => onSelect(store.id)}
          aria-pressed={selected}
          className="flex flex-col gap-2 text-left"
        >
          <div className="flex flex-wrap items-center gap-2">
            {mark !== null && <Badge tone={MARK_TONE[mark]}>{MARK_LABEL[mark]}</Badge>}
            <span className="text-sm text-muted">{chainName}</span>
          </div>
          <h3 className="text-lg font-black leading-snug">{store.name}</h3>
          <span className="text-sm text-muted">{store.address_road}</span>
          {store.hours !== null && <span className="text-sm text-muted">영업시간 {store.hours}</span>}
        </button>
        <ul className="flex flex-col gap-1.5 text-sm">
          {store.products.map((p) => (
            <li key={p.product_id} className="flex flex-wrap items-center gap-2">
              <span className="font-bold">{productName(products, p.product_id)}</span>
              <Badge tone={MARK_TONE[p.status]}>{MARK_LABEL[p.status]}</Badge>
              {p.evidence_url !== null && (
                <a
                  href={p.evidence_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="border-b border-ink text-ink"
                >
                  근거
                </a>
              )}
            </li>
          ))}
        </ul>
        <SourceNote url={store.source_url} checkedAt={store.checked_at} />
      </Card>
    </div>
  );
}
