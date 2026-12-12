// 뉴스 (F13): 칩 · 찾기 · 20건씩 더 보기, 옆 카드에 AI 요약 안내와 최근 7일 많이 다룬 제품.
import { NewsBrowser } from "@/components/news/NewsBrowser";
import { PageBanner } from "@/components/PageBanner";
import { getNews, getProducts } from "@/lib/data";
import { latestPublishedDate, recentProductCounts } from "@/lib/newsFilter";

export default function Page() {
  const news = getNews();
  const products = getProducts();
  const names: Record<string, string> = Object.fromEntries(products.map((product) => [product.id, product.name_ko]));
  const asOf = latestPublishedDate(news);
  const recent = recentProductCounts(news, 7, asOf);

  return (
    <>
      <PageBanner
        no="05"
        label="뉴스"
        lead="AI 안경 최신 기사"
        title="최근 소식"
        photo="hero"
      />
      <div className="flex flex-col gap-10 px-6 py-12 sm:px-14 lg:flex-row">
        <div className="min-w-0 flex-[3]">
          <NewsBrowser items={news} names={names} />
        </div>
        <aside className="flex min-w-0 flex-[1] flex-col gap-4">
          <div className="flex flex-col gap-2.5 rounded-[22px] bg-surface p-6 shadow-[0_6px_24px_rgba(8,20,45,0.08)]">
            <span className="text-xs font-semibold text-accent">ABOUT</span>
            <h3 className="text-lg font-black">요약은 AI가 씁니다</h3>
            <p className="text-sm leading-relaxed text-muted">
              제목 · 매체 · 날짜 · 링크는 네이버 뉴스 검색 결과 그대로이고, 한 줄 요약만 AI가 씁니다. 검사를 통과하지 못한 요약은 싣지 않습니다.
            </p>
          </div>
          <div className="flex flex-col gap-2.5 rounded-[22px] bg-surface p-6 shadow-[0_6px_24px_rgba(8,20,45,0.08)]">
            <span className="text-xs font-semibold text-accent">THIS WEEK</span>
            <h3 className="text-lg font-black">최근 7일 많이 다룬 제품</h3>
            <p className="text-xs text-muted">
              {asOf !== null
                ? `최근 수집 7일(가장 늦은 기사 날짜 기준 ${asOf}까지)`
                : "최근 수집 7일(기사 날짜 확인 중)"}
            </p>
            {recent.length === 0 ? (
              <p className="text-sm text-muted">확인 중</p>
            ) : (
              <ul className="flex flex-col gap-1.5 text-sm">
                {recent.map((row) => (
                  <li key={row.id} className="flex justify-between gap-3">
                    <span>{names[row.id] ?? row.id}</span>
                    <span className="font-bold">{row.count}건</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </aside>
      </div>
    </>
  );
}
