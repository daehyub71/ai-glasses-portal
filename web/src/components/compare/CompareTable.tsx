// 나란히 비교 표: 사양 줄 + 가격 줄, 국내에서 되는 기능 표. 가로로 넘치면 표만 민다.
import Link from "next/link";

import { Badge, type BadgeTone } from "@/components/ui";
import { formatDate } from "@/lib/format";
import type { FeatureCell, FeatureRow, SpecCell, SpecRow } from "@/lib/compare";
import type { FeatureStatus, Product } from "@/lib/types";

const STATUS_TONE: Record<FeatureStatus, BadgeTone> = {
  works: "ok",
  not: "no",
  checking: "unknown",
};

interface CompareTableProps {
  products: Product[];
  specRows: SpecRow[];
  featureRows: FeatureRow[];
}

/** 표 머리: 제조사 · 이름 링크. 사진은 열이 좁아 글자가 꺾이므로 머리에서는 뺀다. */
function ProductHead({ product }: { product: Product }) {
  return (
    <div className="flex flex-col gap-1">
      <span className="text-xs text-muted">{product.maker}</span>
      <Link href={`/products/${product.id}/`} className="font-bold text-ink underline underline-offset-4">
        {product.name_ko}
      </Link>
    </div>
  );
}

/** 사양 · 가격 칸: 값 + 출처 링크(출처가 있을 때만, 확인 날짜는 제목 글에). */
function SpecCellView({ cell }: { cell: SpecCell }) {
  return (
    <span className="flex flex-col gap-1">
      <span>{cell.text}</span>
      {cell.sourceUrl !== null && (
        <a
          href={cell.sourceUrl}
          target="_blank"
          rel="noopener noreferrer"
          title={`확인 ${formatDate(cell.checkedAt ?? "")}`}
          className="w-fit text-sm text-muted underline underline-offset-4"
        >
          출처
        </a>
      )}
    </span>
  );
}

/** 기능 칸: 상태 표식 + 출처 링크(있을 때만). */
function FeatureCellView({ cell }: { cell: FeatureCell }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Badge tone={STATUS_TONE[cell.status]} />
      {cell.sourceUrl !== null && (
        <a
          href={cell.sourceUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="text-sm text-muted underline underline-offset-4"
        >
          출처
        </a>
      )}
    </div>
  );
}

/** 흰 둥근 카드 안의 표 공통 모양: 가로로 넘칠 때만 표를 민다. */
const TABLE_CARD = "overflow-x-auto rounded-[22px] bg-surface p-4 shadow-[0_6px_24px_rgba(8,20,45,0.08)]";

/** 사양 · 가격 표와 기능 표. */
export function CompareTable({ products, specRows, featureRows }: CompareTableProps) {
  return (
    <div className="flex flex-col gap-10">
      <div className={TABLE_CARD}>
        <table className="min-w-[640px] w-full border-separate border-spacing-0 text-[15px]">
          <thead>
            <tr>
              <th scope="col" className="w-[110px] p-3 text-left align-bottom text-sm text-muted">
                항목
              </th>
              {products.map((product) => (
                <th key={product.id} scope="col" className="min-w-[180px] p-3 text-left align-top">
                  <ProductHead product={product} />
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {specRows.map((row) => (
              <tr key={row.label} className="border-t border-line">
                <th scope="row" className="p-3 text-left align-top text-sm font-bold text-muted">
                  {row.label}
                </th>
                {row.cells.map((cell, index) => (
                  <td key={products[index]?.id ?? index} className="p-3 align-top">
                    <SpecCellView cell={cell} />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="flex flex-col gap-3">
        <h3 className="text-xl font-black">국내에서 되는 기능</h3>
        <div className={TABLE_CARD}>
          <table className="min-w-[640px] w-full border-separate border-spacing-0 text-[15px]">
            <thead>
              <tr>
                <th scope="col" className="w-[110px] p-3 text-left align-bottom text-sm text-muted">
                  기능
                </th>
                {products.map((product) => (
                  <th key={product.id} scope="col" className="min-w-[180px] p-3 text-left font-bold">
                    {product.name_ko}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {featureRows.map((row) => (
                <tr key={row.feature} className="border-t border-line">
                  <th scope="row" className="p-3 text-left align-top text-sm font-bold text-muted">
                    {row.label}
                  </th>
                  {row.cells.map((cell) => (
                    <td key={cell.productId} className="p-3 align-top">
                      <FeatureCellView cell={cell} />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-sm text-muted">
          됨 · 안 됨은 출처 링크로 확인한 것, 확인 중은 출처를 찾지 못한 것입니다. 확인 중은 되는지 안 되는지 판단하지 않습니다.
        </p>
      </div>
    </div>
  );
}
