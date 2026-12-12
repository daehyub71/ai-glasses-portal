// 홈 (DS1 포털 허브 · 홈 D): 사진 머리 → 제품 5 → 매장 → 영상 → 뉴스 → 출시 예정 → 관심도 · 해외.
import Link from "next/link";

import { HomeHero } from "@/components/home/HomeHero";
import { HomeProductCard } from "@/components/home/HomeProductCard";
import { HomeStoreBand } from "@/components/home/HomeStoreBand";
import { NewsRow } from "@/components/news/NewsRow";
import { OutlookCard } from "@/components/outlook/OutlookCard";
import { SectionTitle } from "@/components/ui";
import { VideoCard } from "@/components/videos/VideoCard";
import { getNews, getOutlook, getProducts, getStores, getVideos } from "@/lib/data";
import { displayPrice } from "@/lib/productView";
import { firstOutlook, latestNews, latestVideos, pickProducts, productPoints, storeStatusCounts } from "@/lib/homeView";

/** 「지금 살 수 있는 다섯」 제품 id (DS6). */
const FEATURED_IDS = [
  "samsung-gentle-monster",
  "ray-ban-meta",
  "oakley-meta-hstn",
  "rokid-glasses",
  "even-g2",
] as const;

export default function Page() {
  const products = getProducts();
  const stores = getStores();
  const news = getNews();
  const videos = getVideos();
  const outlook = getOutlook();

  const featured = pickProducts(products, FEATURED_IDS);
  const krCount = products.filter((product) => product.status === "kr_released").length;
  const otherKrCount = krCount - featured.filter((product) => product.status === "kr_released").length;
  const storeCounts = storeStatusCounts(stores);
  const names: Record<string, string> = Object.fromEntries(products.map((product) => [product.id, product.name_ko]));

  return (
    <>
      <HomeHero
        counts={{ krProducts: krCount, stores: stores.length, news: news.length, videos: videos.length }}
      />

      <section className="flex flex-col gap-8 px-6 py-16 sm:px-14">
        <SectionTitle no="01" label="지금 살 수 있는 것" title="국내에서 바로 살 수 있는 AI 안경 다섯" />
        <div className="grid grid-cols-[repeat(auto-fit,minmax(230px,1fr))] gap-4">
          {featured.map((product) => (
            <HomeProductCard
              key={product.id}
              product={product}
              points={productPoints(product)}
              price={displayPrice(product)}
            />
          ))}
        </div>
        <div className="flex flex-wrap gap-x-6 gap-y-2">
          <Link href="/products/" className="self-start text-[15px] font-bold text-ink">
            이 밖에 국내 판매 기종 {otherKrCount}종 · 제품 전체 →
          </Link>
          <Link href="/compare/" className="self-start text-[15px] font-bold text-ink">
            종류별 비교표 보기 →
          </Link>
        </div>
      </section>

      <section className="px-6 sm:px-14">
        <HomeStoreBand
          purchase={storeCounts.purchase}
          trial={storeCounts.trial}
          checking={storeCounts.checking}
        />
      </section>

      <section className="flex flex-col gap-8 px-6 py-16 sm:px-14">
        <SectionTitle no="03" label="영상으로 먼저" title="써 본 사람들의 리뷰 · 비교 영상" />
        <form action="/videos/" method="get" className="flex max-w-xl gap-3">
          <label className="flex min-w-0 flex-1 flex-col gap-1.5 text-sm font-bold">
            영상 찾기 (제목 · 채널)
            <input
              type="search"
              name="q"
              placeholder="예: 레이밴 메타 번역"
              className="rounded-full bg-surface px-5 py-3 text-base font-normal text-ink shadow-[0_2px_10px_rgba(8,20,45,0.12)]"
            />
          </label>
        </form>
        <div className="grid grid-cols-[repeat(auto-fit,minmax(260px,1fr))] gap-5">
          {latestVideos(videos, 4).map((video) => (
            <VideoCard key={video.id} video={video} names={names} />
          ))}
        </div>
        <Link href="/videos/" className="self-start text-[15px] font-bold text-ink">
          영상 전체 →
        </Link>
      </section>

      <section className="flex flex-col gap-8 px-6 py-16 sm:px-14">
        <SectionTitle no="04" label="오늘의 소식" title="제목과 한 줄 요약으로 보는 AI 안경 뉴스" />
        <div className="flex flex-col rounded-[24px] bg-surface px-6 shadow-[0_6px_24px_rgba(8,20,45,0.06)] sm:px-8">
          {latestNews(news, 6).map((item) => (
            <NewsRow key={item.id} item={item} names={names} />
          ))}
          <Link href="/news/" className="py-4 text-[15px] font-bold text-accent">
            뉴스 {news.length}건 전체 →
          </Link>
        </div>
      </section>

      <section className="flex flex-col gap-8 px-6 py-16 sm:px-14">
        <SectionTitle no="05" label="로드맵" title="출시 예정 · 전망" />
        <div className="grid grid-cols-[repeat(auto-fit,minmax(260px,1fr))] gap-4">
          {firstOutlook(outlook, 4).map((item) => (
            <OutlookCard key={item.id} item={item} compact />
          ))}
        </div>
        <Link href="/outlook/" className="self-start text-[15px] font-bold text-ink">
          전체 보기 →
        </Link>
      </section>

      <section className="grid grid-cols-[repeat(auto-fit,minmax(260px,1fr))] gap-4 px-6 pb-20 sm:px-14">
        <Link href="/prices/" className="flex flex-col gap-2 rounded-[22px] bg-surface p-6 text-ink shadow-[0_6px_24px_rgba(8,20,45,0.08)]">
          <span className="text-xs font-semibold text-accent">06 · 관심도 · 해외</span>
          <span className="text-xl font-black">검색 관심도 추이</span>
          <span className="text-sm text-muted">가격 · 관심도 화면 →</span>
        </Link>
        <Link href="/overseas/" className="flex flex-col gap-2 rounded-[22px] bg-surface p-6 text-ink shadow-[0_6px_24px_rgba(8,20,45,0.08)]">
          <span className="text-xs font-semibold text-accent">06 · 관심도 · 해외</span>
          <span className="text-xl font-black">해외 전용 제품 · 직구 예상 비용</span>
          <span className="text-sm text-muted">해외 · 직구 화면 →</span>
        </Link>
      </section>
    </>
  );
}
