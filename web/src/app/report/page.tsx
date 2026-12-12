import { Suspense } from "react";

import { PageBanner } from "@/components/PageBanner";
import { ReportForm } from "@/components/report/ReportForm";
import { Card } from "@/components/ui";
import { getProducts, getStores } from "@/lib/data";

/** 매장 제보 쪽. 제품 · 매장 목록은 서버에서 id · 이름 · 주소만 추려 넘긴다. */
export default function Page() {
  const products = getProducts().map((p) => ({ id: p.id, name_ko: p.name_ko }));
  const stores = getStores().map((s) => ({ id: s.id, name: s.name, address_road: s.address_road }));

  return (
    <>
      <PageBanner
        no="01"
        label="매장 제보"
        lead="지도에 없는 매장을 알려 주세요. 1분이면 됩니다."
        title="여기서 써"
        accent="봤어요"
        photo="store"
      />
      <div className="flex flex-col gap-8 px-6 py-10 sm:px-14 lg:flex-row lg:items-start">
        <section className="min-w-0 flex-1">
          <Suspense fallback={<div className="h-[480px] w-full rounded-[22px] bg-band" />}>
            <ReportForm products={products} stores={stores} />
          </Suspense>
        </section>
        <aside className="flex w-full flex-col gap-4 lg:w-[360px] lg:shrink-0">
          <Card>
            <h3 className="text-lg font-black">제보는 이렇게 쓰입니다</h3>
            <p className="text-[15px] leading-relaxed">
              올리면 바로 지도에 『제보 · 미확인』 표식으로 보입니다. 공지나 직접 확인으로 맞다고 확인되면 『체험 확인됨』 ·
              『구매 확인됨』으로 바뀝니다.
            </p>
          </Card>
          <Card>
            <h3 className="text-lg font-black">받지 않는 것</h3>
            <p className="text-sm text-muted">
              이름 · 전화번호 · 이메일 같은 연락처는 받지 않습니다. 링크와 광고 문구가 든 글은 올라가지 않습니다.
            </p>
          </Card>
          <Card>
            <h3 className="text-lg font-black">하루 횟수 제한</h3>
            <p className="text-sm text-muted">같은 곳에서 하루에 올릴 수 있는 횟수에 제한이 있습니다.</p>
          </Card>
        </aside>
      </div>
    </>
  );
}
