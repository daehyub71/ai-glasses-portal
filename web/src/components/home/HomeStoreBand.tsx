// 홈 매장 띠: 사진 위에 구매 · 체험 · 확인 중 곳 수와 지도 링크. 사진은 AI 생성.
import Image from "next/image";
import Link from "next/link";

export function HomeStoreBand({ purchase, trial, checking }: { purchase: number; trial: number; checking: number }) {
  return (
    <section className="relative flex min-h-[460px] flex-col justify-end overflow-hidden rounded-[28px] bg-ink p-8 text-white sm:p-11">
      <Image src="/img/store-cool.jpg" alt="" fill unoptimized sizes="100vw" className="object-cover" />
      <div
        aria-hidden="true"
        className="absolute inset-0"
        style={{
          background:
            "linear-gradient(90deg, rgba(8,20,45,0.86) 0%, rgba(8,20,45,0.55) 42%, rgba(8,20,45,0.05) 75%)",
        }}
      />
      <div className="relative flex max-w-xl flex-col gap-4">
        <p className="text-lg font-bold">
          <span className="text-photo-accent">02</span> 매장 지도
        </p>
        <h2 className="text-4xl font-black leading-tight tracking-tight sm:text-5xl">
          직접 <span className="text-photo-accent">써 볼 수 있는 곳</span>
        </h2>
        <div className="flex flex-wrap gap-2.5 text-[15px] font-bold">
          <span className="rounded-full bg-surface px-4 py-2 text-ink">구매 확인됨 {purchase}곳</span>
          <span className="rounded-full bg-surface px-4 py-2 text-ink">체험 확인됨 {trial}곳</span>
          <span className="rounded-full bg-surface px-4 py-2 text-ink">취급 확인 중 {checking}곳</span>
        </div>
        <Link href="/stores/" className="mt-2 self-start rounded-[14px] bg-accent px-6 py-3.5 text-[17px] font-extrabold text-white">
          지도에서 찾기 →
        </Link>
      </div>
      <span className="absolute bottom-3 right-6 text-xs opacity-70">AI 생성 사진</span>
    </section>
  );
}
