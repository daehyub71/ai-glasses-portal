// 홈 제품 카드: 사진(4:3) · 이름 · 요점 · 대표 국내 가격 · 확인 날짜 · 상세 링크.
// 사진 안의 링크(출처 · 공식 페이지)가 있어 사진은 상세 링크 밖에 둔다(a 안에 a 금지).
import Link from "next/link";

import { ProductPhoto } from "@/components/ProductPhoto";
import { formatDate } from "@/lib/format";
import type { DisplayPrice } from "@/lib/productView";
import type { Product } from "@/lib/types";

export function HomeProductCard({
  product,
  points,
  price,
}: {
  product: Product;
  points: string[];
  price: DisplayPrice | null;
}) {
  return (
    <div className="flex min-w-0 flex-col gap-3 rounded-[22px] bg-surface p-5 text-ink shadow-[0_6px_24px_rgba(8,20,45,0.08)]">
      <ProductPhoto product={product} />
      <Link href={`/products/${product.id}/`} className="flex flex-1 flex-col gap-3">
        <span className="text-xs font-semibold text-muted">{product.maker}</span>
        <h3 className="text-xl font-black leading-snug">{product.name_ko}</h3>
        <ul className="flex flex-col gap-1 text-sm text-muted">
          {points.map((point) => (
            <li key={point} className="break-keep">
              {point}
            </li>
          ))}
        </ul>
        <p className="text-xl font-black text-accent">
          {price !== null ? price.text : "가격 확인 중"}
        </p>
        <span className="text-xs text-muted">
          확인 {formatDate(price !== null ? price.checkedAt : product.checked_at)}
        </span>
        <span className="mt-auto border-t border-line pt-3 text-sm font-bold">자세히 보기 →</span>
      </Link>
    </div>
  );
}
