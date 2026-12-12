import Link from "next/link";
import { notFound } from "next/navigation";

import { DetailSection, FeatureTable, NewsList, PriceTable, SourceList, SpecTable, VideoList } from "@/components/products/ProductDetailSections";
import { CompareToggle } from "@/components/products/CompareToggle";
import { Badge, Card, ProductPhoto } from "@/components/ui";
import { PageBanner } from "@/components/PageBanner";
import { getFeatures, getNews, getPriceLinks, getProduct, getProducts, getStores, getVideos } from "@/lib/data";
import { specHighlights } from "@/lib/productView";
import { productVideos } from "@/lib/videoFilter";

// 정적 내보내기: 제품 열다섯 종만 미리 만든다.
export const dynamicParams = false;

export function generateStaticParams() {
  return getProducts().map((product) => ({ id: product.id }));
}

const CATEGORY_LABEL = {
  voice_camera: "음성 · 카메라형",
  display: "디스플레이형",
  reference_xr: "참고 · XR",
} as const;

/** 배너 제목: 마지막 낱말을 강조한다. 낱말이 하나면 강조 없이 그대로. */
function splitTitle(name: string): { title: string; accent?: string } {
  const words = name.split(" ");
  if (words.length < 2) return { title: name };
  return { title: words.slice(0, -1).join(" "), accent: words[words.length - 1] };
}

export default async function ProductPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const product = getProduct(id);
  if (product === undefined) notFound();

  const features = getFeatures().filter((row) => row.product_id === product.id);
  const priceLinks = getPriceLinks().find((set) => set.product_id === product.id);
  // 이 제품을 취급하는 매장: 전체(확인 중 포함)와 상태별 매장 수.
  const productStores = getStores()
    .map((store) => store.products.filter((item) => item.product_id === product.id))
    .filter((items) => items.length > 0);
  const storeCount = productStores.length;
  const trialCount = productStores.filter((items) => items.some((item) => item.status === "trial_confirmed")).length;
  const purchaseCount = productStores.filter((items) => items.some((item) => item.status === "purchase_confirmed")).length;
  // 리뷰 영상: 쇼츠 · 잘못된 id 를 빼고 리뷰 > 비교 > 개봉기 > 그 밖 순으로 6편.
  const videos = productVideos(getVideos(), product.id, 6);
  const news = getNews()
    .filter((item) => item.product_ids.includes(product.id))
    .sort((a, b) => (a.published_at < b.published_at ? 1 : -1))
    .slice(0, 6);
  const heading = splitTitle(product.name_ko);
  const isKr = product.status === "kr_released";

  return (
    <>
      <PageBanner
        no="02"
        label="제품 상세"
        lead={product.summary}
        title={heading.title}
        accent={heading.accent}
        photo="hero"
      />
      <div className="flex flex-col gap-12 px-6 py-10 sm:px-14">
        <div className="flex flex-col gap-8 lg:flex-row lg:items-start">
          <div className="flex min-w-0 flex-1 flex-col gap-3 lg:max-w-[520px]">
            <ProductPhoto product={product} />
          </div>
          <div className="flex min-w-0 flex-1 flex-col gap-4">
            <div className="flex flex-wrap gap-2">
              <Badge tone="plain">{CATEGORY_LABEL[product.category]}</Badge>
              {isKr ? <Badge tone="ok">국내 판매</Badge> : <Badge tone="plain">해외 전용</Badge>}
              <Badge tone="plain">{product.maker}</Badge>
            </div>
            <p className="text-base leading-relaxed">{product.summary}</p>
            <ul className="flex flex-wrap gap-2 text-sm font-bold">
              {specHighlights(product).map((point) => (
                <li key={point} className="rounded-full bg-surface px-3 py-1.5">
                  {point}
                </li>
              ))}
            </ul>
            <DetailSection no="01" label="가격" title="가격 · 판매처">
              <PriceTable product={product} />
              <div className="flex flex-wrap gap-2.5">
                {product.official_url !== null && (
                  <a
                    href={product.official_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="rounded-full bg-accent px-4 py-2.5 font-bold text-white"
                  >
                    공식 페이지에서 보기 ↗
                  </a>
                )}
                {product.sellers.map((seller) => (
                  <a
                    key={seller.url}
                    href={seller.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="rounded-full bg-surface px-4 py-2.5 font-bold shadow-[0_2px_10px_rgba(8,20,45,0.12)]"
                  >
                    {seller.name} ↗
                  </a>
                ))}
              </div>
              {priceLinks !== undefined && (
                <Card>
                  <p className="text-sm text-muted">
                    공식 가격(없으면 보도된 가격)만 싣습니다. 최저가는 가격 비교 사이트 검색 링크로 안내합니다.
                  </p>
                  <div className="flex flex-wrap gap-2.5">
                    {priceLinks.links.map((link) => (
                      <a
                        key={link.url}
                        href={link.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="rounded-full border border-ink px-4 py-2 font-bold"
                      >
                        {link.label} ↗
                      </a>
                    ))}
                  </div>
                </Card>
              )}
              {product.overseas !== null && (
                <Card>
                  <span className="text-xs font-bold text-muted">해외 판매</span>
                  <p className="text-sm">{product.overseas.countries.join(", ")}</p>
                  <p className="text-sm text-muted">{product.overseas.note}</p>
                </Card>
              )}
              <div className="flex flex-wrap gap-2.5 text-sm font-bold">
                {storeCount > 0 && (
                  <>
                    <Link href={`/stores/?product=${product.id}`} className="rounded-full bg-surface px-4 py-2.5 shadow-[0_2px_10px_rgba(8,20,45,0.12)]">
                      취급 매장 {storeCount}곳 (확인 중 포함)
                    </Link>
                    {trialCount + purchaseCount > 0 && (
                      <span className="self-center text-xs font-normal text-muted">
                        체험 확인 {trialCount} · 구매 확인 {purchaseCount}
                      </span>
                    )}
                  </>
                )}
                <CompareToggle productId={product.id} />
              </div>
            </DetailSection>
          </div>
        </div>

        <DetailSection no="02" label="사양" title="사양 · 국내에서 되는 기능">
          <SpecTable specs={product.specs} />
          <p className="text-sm text-muted">출처가 없는 칸은 「확인 중」입니다. 추측으로 채우지 않습니다.</p>
          <FeatureTable rows={features} />
        </DetailSection>

        <div className="grid gap-12 md:grid-cols-2">
          <DetailSection no="03" label="리뷰" title="리뷰 · 비교 영상">
            <VideoList videos={videos} />
          </DetailSection>
          <DetailSection no="04" label="뉴스" title="이 제품 뉴스">
            <NewsList items={news} />
          </DetailSection>
        </div>

        <DetailSection no="05" label="출처" title="출처">
          <SourceList product={product} />
        </DetailSection>
      </div>
    </>
  );
}
