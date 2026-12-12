// 제품 목록 카드: 사진 자리 · 제조사 · 이름 · 사양 요점 · 대표 가격과 근거 · 비교에 담기.
import Link from "next/link";

import { Badge, Card, ProductPhoto } from "@/components/ui";
import { displayPrice, SOURCE_KIND_LABEL, specHighlights } from "@/lib/productView";
import type { Product, SourceKind } from "@/lib/types";

const BASIS_TONE: Record<SourceKind, "official" | "plain" | "rumor"> = {
  official: "official",
  press: "plain",
  blog: "rumor",
};

/** 가격 근거 표식. 출처 종류를 모르면 표식 없이 둔다. */
export function PriceBasisBadge({ basis }: { basis: SourceKind | null }) {
  if (basis === null) return null;
  return <Badge tone={BASIS_TONE[basis]}>{SOURCE_KIND_LABEL[basis]}</Badge>;
}

export interface ProductCardProps {
  product: Product;
  checked: boolean;
  disabled: boolean;
  onToggle: () => void;
}

export function ProductCard({ product, checked, disabled, onToggle }: ProductCardProps) {
  const price = displayPrice(product);
  return (
    <Card>
      <ProductPhoto product={product} />
      <p className="text-xs font-semibold text-accent">{product.maker}</p>
      <h3 className="text-lg font-black leading-snug">
        <Link href={`/products/${product.id}/`} className="border-b border-ink">
          {product.name_ko}
        </Link>
      </h3>
      <p className="text-sm text-muted">{specHighlights(product).join(" · ")}</p>
      <div className="mt-auto flex flex-wrap items-center gap-2 pt-1">
        {price !== null ? (
          <>
            <span className="font-mono text-lg font-bold">{price.text}</span>
            <PriceBasisBadge basis={price.basis} />
          </>
        ) : (
          <span className="text-sm text-muted">국내 가격 확인 중</span>
        )}
      </div>
      <label className="flex min-h-7 items-center gap-2 border-t border-line pt-2.5 text-sm">
        <input
          type="checkbox"
          checked={checked}
          disabled={disabled && !checked}
          onChange={onToggle}
          className="h-[18px] w-[18px]"
        />
        비교에 담기
      </label>
    </Card>
  );
}
