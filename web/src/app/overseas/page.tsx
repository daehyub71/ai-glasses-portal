import Link from "next/link";

import { PageBanner } from "@/components/PageBanner";
import { ImportTable } from "@/components/overseas/ImportTable";
import { Badge, Card, ProductPhoto, SectionTitle, SourceNote } from "@/components/ui";
import { getImportCosts, getImportRules, getProducts } from "@/lib/data";
import { formatPrice } from "@/lib/format";
import { assumptionTexts, buildImportLines, countryLabel } from "@/lib/importView";

export default function Page() {
  const products = getProducts();
  const overseasProducts = products.filter((product) => product.status === "overseas_only");
  const rules = getImportRules();
  const costs = getImportCosts();
  const lines = buildImportLines(costs, products);
  const assumptions = assumptionTexts(rules.duty_scenarios, costs);
  // 유의점 카드는 자료에 근거가 있을 때만 만든다.
  const radioRule = rules.rules.find((rule) => rule.id === "radio_personal");
  const koreanNotes = overseasProducts.filter((product) => product.overseas?.note.includes("한국어") === true);

  return (
    <>
      <PageBanner
        no="07"
        label="해외 · 직구"
        lead="해외 전용 제품과 예상 비용"
        title="해외에서만 파는"
        accent="제품"
        photo="store"
      />
      <div className="flex flex-col gap-14 px-6 py-12 sm:px-14">
        <section className="flex flex-col gap-5">
          <SectionTitle no="01" label="해외 전용" title="국내에서 정식으로 팔지 않는 제품" />
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {overseasProducts.map((product) => {
              return (
                <Card key={product.id}>
                  <ProductPhoto product={product} />
                  <span className="text-xs font-semibold uppercase text-muted">{product.maker}</span>
                  <Link href={`/products/${product.id}/`} className="text-xl font-black underline">
                    {product.name_ko}
                  </Link>
                  <Badge tone="no">국내 정식 판매 확인 안 됨</Badge>
                  <div className="flex flex-col gap-1 text-[15px]">
                    {product.prices.map((price) => (
                      <span key={price.model}>
                        <span className="text-muted">{price.model}</span>{" "}
                        <span className="font-bold">
                          {price.sale_price === null
                            ? formatPrice(price.list_price, price.currency)
                            : `${formatPrice(price.list_price, price.currency)} → ${formatPrice(price.sale_price, price.currency)}`}
                        </span>
                      </span>
                    ))}
                  </div>
                  <p className="text-[15px]">
                    <span className="font-bold">출시 국가</span> {countryLabel(product.overseas?.countries ?? null)}
                  </p>
                  <p className="text-[15px]">
                    <span className="font-bold">한국어 지원</span> {product.specs.korean_support?.value ?? "확인 중"}
                  </p>
                  {product.overseas !== null && (
                    <p className="text-sm text-muted">유의점: {product.overseas.note}</p>
                  )}
                  {product.sources[0] !== undefined && (
                    <SourceNote url={product.sources[0].url} checkedAt={product.checked_at} />
                  )}
                </Card>
              );
            })}
          </div>
        </section>

        <section className="flex flex-col gap-5">
          <SectionTitle no="02" label="직구 예상 비용" title="직구하면 얼마가 드나" />
          <div className="rounded-[22px] bg-surface p-4 text-sm text-muted">
            <p>
              적용 환율:{" "}
              {rules.fx.map((fx) => (
                <span key={fx.currency} className="mr-3">
                  1 {fx.currency} = {formatPrice(fx.krw, "KRW")} (기준 {fx.as_of}) ·{" "}
                  <a href={fx.source_url} target="_blank" rel="noopener noreferrer" className="border-b border-ink">
                    {fx.basis}
                  </a>
                </span>
              ))}
            </p>
            <p className="mt-2">
              {assumptions.shippingText} 관세율 경우: {assumptions.dutyText}(품목분류에 따라 달라짐, 예상).
            </p>
          </div>
          <ImportTable lines={lines} rules={rules.rules} />
        </section>

        <section className="flex flex-col gap-5">
          <SectionTitle no="03" label="사기 전에" title="사기 전에 따져 볼 것" />
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {radioRule !== undefined && (
              <Card>
                <h3 className="text-lg font-black">전파 인증</h3>
                <p className="text-[15px]">{radioRule.text}</p>
                <p className="text-sm text-muted">{radioRule.article}</p>
                <a
                  href={radioRule.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="w-fit border-b border-ink text-sm font-bold"
                >
                  조문 보기 ↗
                </a>
              </Card>
            )}
            {koreanNotes.length > 0 && (
              <Card>
                <h3 className="text-lg font-black">국내에서 되는 기능</h3>
                <p className="text-[15px]">
                  한국어 지원 여부가 자료에서 확인되지 않은 제품이 있습니다. 제품별 「유의점」을 확인하세요.
                </p>
              </Card>
            )}
          </div>
        </section>
      </div>
    </>
  );
}
