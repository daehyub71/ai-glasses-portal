// 홈 첫 화면: 사진 머리 · 큰 제목 · 알약 칩 4개 · 버튼 2개. PageBanner 를 쓰지 않는다.
import Image from "next/image";
import Link from "next/link";

export interface HomeHeroCounts {
  krProducts: number;
  stores: number;
  news: number;
  videos: number;
}

const PILL = "inline-flex items-center rounded-full bg-surface px-5 py-2 text-[17px] font-bold text-ink shadow-[0_2px_10px_rgba(0,0,0,0.12)]";

export function HomeHero({ counts }: { counts: HomeHeroCounts }) {
  return (
    <section className="relative flex h-[min(78vh,760px)] flex-col justify-end overflow-hidden bg-ink text-white">
      <Image src="/img/hero-cool.jpg" alt="" fill unoptimized priority sizes="100vw" className="object-cover" />
      <div
        aria-hidden="true"
        className="absolute inset-0"
        style={{
          background:
            "linear-gradient(180deg, rgba(8,20,45,0.55) 0%, rgba(8,20,45,0.05) 26%, rgba(8,20,45,0.10) 38%, rgba(8,20,45,0.72) 55%, rgba(8,20,45,0.90) 100%)",
        }}
      />
      <div className="relative flex flex-col gap-5 px-6 pb-14 sm:px-14">
        <p className="text-[22px] font-medium">어디서 써 보고, 무엇을 고를지</p>
        <h1 className="text-[clamp(56px,7.4vw,108px)] font-black leading-[1.08] tracking-tight drop-shadow-[0_4px_24px_rgba(0,0,0,0.35)]">
          한눈에 보는 <span className="text-photo-accent">AI</span> 안경
        </h1>
        <div className="flex flex-wrap gap-3">
          <span className={PILL}>국내 판매 {counts.krProducts}종</span>
          <span className={PILL}>수도권 매장 {counts.stores}곳</span>
          <span className={PILL}>뉴스 {counts.news}건</span>
          <span className={PILL}>영상 {counts.videos}편</span>
        </div>
        <div className="flex flex-wrap gap-3 pt-2">
          <Link href="/stores/" className="rounded-[14px] bg-accent px-7 py-4 text-lg font-extrabold text-white">
            매장 지도 열기
          </Link>
          <Link href="/products/" className="rounded-[14px] bg-surface px-7 py-4 text-lg font-extrabold text-ink">
            제품 고르기
          </Link>
        </div>
      </div>
      <span className="absolute bottom-3 right-6 text-xs opacity-70">AI 생성 사진</span>
    </section>
  );
}
