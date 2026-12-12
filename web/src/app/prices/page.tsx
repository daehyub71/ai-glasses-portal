import Link from "next/link";

import { PageBanner } from "@/components/PageBanner";
import { PriceBasisBadge } from "@/components/products/ProductCard";
import { TrendChart } from "@/components/prices/TrendChart";
import { Card, SectionTitle, SourceNote } from "@/components/ui";
import {
  getOfflinePrices,
  getPriceHistory,
  getPriceLinks,
  getProducts,
  getStores,
  getTrends,
} from "@/lib/data";
import { formatDate, formatPrice, productName } from "@/lib/format";
import { basisOf, publicPriceLines } from "@/lib/productView";

const METHOD_LABEL = { visit: "매장 방문", phone: "전화", official_notice: "공식 공지" } as const;

export default function Page() {
  const products = getProducts();
  const links = getPriceLinks();
  const stores = getStores();
  const offline = getOfflinePrices();
  const history = getPriceHistory();

  // 가격 줄: 국내 판매 제품의 모델별 정가 · 할인가. 공식 줄이 있으면 공식만, 없으면 보도 줄(표식과 함께).
  const officialRows = products
    .filter((product) => product.status === "kr_released")
    .flatMap((product) =>
      publicPriceLines(product).map((price) => ({ product, price, links: links.find((set) => set.product_id === product.id)?.links ?? [] })),
    );

  return (
    <>
      <PageBanner
        no="03"
        label="가격 · 관심도"
        lead="공식 가격과 확인 날짜. 제품별 검색 관심도도 함께 본다."
        title="얼마에 살 수"
        accent="있나"
        photo="hero"
      />
      <div className="flex flex-col gap-14 px-6 py-12 sm:px-14">
        <section className="flex flex-col gap-5">
          <SectionTitle no="01" label="가격" title="가격" />
          <p className="text-muted">
            공식 가격을 싣고, 공식 가격을 찾지 못한 제품은 보도된 가격을 표식과 함께 싣습니다. 자동으로 모은 최저가는 싣지 않습니다.
          </p>
          <div className="overflow-x-auto rounded-[22px] bg-surface p-4 shadow-[0_6px_24px_rgba(8,20,45,0.08)]">
            <table className="w-full min-w-[720px] text-left text-[15px]">
              <thead>
                <tr className="border-b border-line text-muted">
                  <th className="py-2 pr-3">제품 · 모델</th>
                  <th className="py-2 pr-3">정가</th>
                  <th className="py-2 pr-3">할인가</th>
                  <th className="py-2 pr-3">근거</th>
                  <th className="py-2 pr-3">출처</th>
                  <th className="py-2">가격 비교 사이트</th>
                </tr>
              </thead>
              <tbody>
                {officialRows.map(({ product, price, links: priceLinks }) => (
                  <tr key={`${product.id}:${price.model}`} className="border-b border-line align-top">
                    <td className="py-3 pr-3">
                      <Link href={`/products/${product.id}/`} className="font-bold underline">
                        {product.name_ko}
                      </Link>
                      <div className="text-sm text-muted">{price.model}</div>
                    </td>
                    <td className="py-3 pr-3 font-bold">{formatPrice(price.list_price, price.currency)}</td>
                    <td className="py-3 pr-3">
                      {price.sale_price === null ? "—" : formatPrice(price.sale_price, price.currency)}
                    </td>
                    <td className="py-3 pr-3">
                      <PriceBasisBadge basis={basisOf(product, price.source_url)} />
                    </td>
                    <td className="py-3 pr-3">
                      <SourceNote url={price.source_url} checkedAt={price.checked_at} />
                    </td>
                    <td className="py-3">
                      <div className="flex flex-col gap-1">
                        {priceLinks.map((link) => (
                          <a
                            key={link.url}
                            href={link.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="border-b border-ink"
                          >
                            {link.label} ↗
                          </a>
                        ))}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="flex flex-col gap-5">
          <SectionTitle no="02" label="매장 가격" title="매장에서 조사한 가격" />
          {offline.length === 0 ? (
            <Card>
              <p className="text-muted">조사한 매장 가격이 아직 없습니다.</p>
            </Card>
          ) : (
            <div className="overflow-x-auto rounded-[22px] bg-surface p-4">
              <table className="w-full min-w-[640px] text-left text-[15px]">
                <thead>
                  <tr className="border-b border-line text-muted">
                    <th className="py-2 pr-3">매장</th>
                    <th className="py-2 pr-3">제품 · 모델</th>
                    <th className="py-2 pr-3">가격</th>
                    <th className="py-2 pr-3">조사 방법</th>
                    <th className="py-2">조사일</th>
                  </tr>
                </thead>
                <tbody>
                  {offline.map((row) => (
                    <tr key={`${row.store_id}:${row.product_id}:${row.model}`} className="border-b border-line">
                      <td className="py-2 pr-3">{stores.find((store) => store.id === row.store_id)?.name ?? row.store_id}</td>
                      <td className="py-2 pr-3">
                        {productName(products, row.product_id)} · {row.model}
                      </td>
                      <td className="py-2 pr-3">{formatPrice(row.price, row.currency)}</td>
                      <td className="py-2 pr-3">{METHOD_LABEL[row.method]}</td>
                      <td className="py-2">{formatDate(row.surveyed_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="flex flex-col gap-5">
          <SectionTitle no="03" label="정가 변동" title="공식 정가가 바뀐 기록" />
          {history.length === 0 ? (
            <Card>
              <p className="text-muted">공식 가격이 바뀐 기록이 아직 없습니다.</p>
            </Card>
          ) : (
            <div className="overflow-x-auto rounded-[22px] bg-surface p-4">
              <table className="w-full min-w-[640px] text-left text-[15px]">
                <thead>
                  <tr className="border-b border-line text-muted">
                    <th className="py-2 pr-3">날짜</th>
                    <th className="py-2 pr-3">제품 · 모델</th>
                    <th className="py-2 pr-3">정가</th>
                    <th className="py-2 pr-3">출처</th>
                    <th className="py-2">메모</th>
                  </tr>
                </thead>
                <tbody>
                  {history.map((row) => (
                    <tr key={`${row.product_id}:${row.model}:${row.date}`} className="border-b border-line">
                      <td className="py-2 pr-3">{formatDate(row.date)}</td>
                      <td className="py-2 pr-3">
                        {productName(products, row.product_id)} · {row.model}
                      </td>
                      <td className="py-2 pr-3">{formatPrice(row.list_price, row.currency)}</td>
                      <td className="py-2 pr-3">
                        <a href={row.source_url} target="_blank" rel="noopener noreferrer" className="border-b border-ink">
                          출처
                        </a>
                      </td>
                      <td className="py-2">{row.note}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="flex flex-col gap-5">
          <SectionTitle no="04" label="관심도 추이" title="관심도 추이" />
          <TrendChart trends={getTrends()} />
          {/* 출처 표시: 네이버 데이터랩 검색어 트렌드(NAVER API HUB) — 약관 대조(T8-9) 뒤 추가 */}
          <p className="text-sm text-muted">
            출처: 네이버 데이터랩 검색어 트렌드(NAVER API HUB). 값은 기간 안 최댓값을 100으로 둔 상대 지수이며 검색 횟수가 아닙니다.
          </p>
        </section>
      </div>
    </>
  );
}
