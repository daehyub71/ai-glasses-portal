import Link from "next/link";
import { Suspense } from "react";

import { EventSection } from "@/components/stores/EventSection";
import { StoreExplorer } from "@/components/stores/StoreExplorer";
import { PageBanner } from "@/components/PageBanner";
import { getChainNames, getEvents, getProducts, getStores } from "@/lib/data";
import { SectionTitle } from "@/components/ui";

/** 수도권 시도 이름. 자료의 sido 값과 맞춘다. */
const CAPITAL_AREA = new Set(["서울특별시", "경기도", "인천광역시"]);

export default function Page() {
  const stores = getStores();
  const products = getProducts();
  const capitalCount = stores.filter((s) => CAPITAL_AREA.has(s.sido)).length;

  return (
    <>
      <PageBanner
        no="01"
        label="매장 지도"
        lead={`공식 목록으로 확인한 구매 · 체험 매장과, 아직 확인 중인 판매처 매장을 함께 싣습니다. 수도권 ${capitalCount}곳.`}
        title="써 보고 살 수 있는"
        accent="매장"
        photo="store"
      />
      <Suspense fallback={<div className="h-[70vh] w-full rounded-[22px] bg-band md:h-[720px]" />}>
        <StoreExplorer stores={stores} products={products} chainNames={getChainNames()} />
      </Suspense>
      <section className="flex flex-col gap-4 px-6 pb-10 sm:px-14">
        <SectionTitle no="01" label="체험 · 팝업" title="체험 행사 · 팝업 일정" />
        <EventSection events={getEvents()} products={products} />
      </section>
      <p className="px-6 pb-16 text-sm text-muted sm:px-14">
        <Link href="/report/" className="border-b border-ink font-bold text-ink">
          여기에 없는 매장 제보하기 →
        </Link>
      </p>
    </>
  );
}
