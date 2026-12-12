import Link from "next/link";

import { ProductFinder } from "@/components/products/ProductFinder";
import { PageBanner } from "@/components/PageBanner";
import { getFeatures, getProducts } from "@/lib/data";

export default function Page() {
  return (
    <>
      <PageBanner
        no="02"
        label="제품"
        lead="국내 판매 제품을 조건으로 고른다"
        title="AI 안경, 조건으로"
        accent="고르기"
        photo="store"
      />
      {/* 종류별 비교표(F25)로 가는 길: 사용자 요청(12-11) */}
      <section className="px-6 pt-10 sm:px-14">
        <Link
          href="/compare/"
          className="flex flex-wrap items-center justify-between gap-3 rounded-[22px] bg-ink px-6 py-5 text-white shadow-[0_6px_24px_rgba(8,20,45,0.12)]"
        >
          <span className="flex flex-col gap-1">
            <span className="text-xs font-semibold text-photo-accent">한눈에 비교</span>
            <span className="text-xl font-black">음성 · 카메라형 대 화면형 — 대표 제품 넷을 한 표로</span>
          </span>
          <span className="rounded-full bg-white px-4 py-2 text-sm font-bold text-ink">비교표 보기 →</span>
        </Link>
      </section>
      <ProductFinder products={getProducts()} features={getFeatures()} />
    </>
  );
}
