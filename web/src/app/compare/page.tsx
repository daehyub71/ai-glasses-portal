import { Suspense } from "react";

import { CompareView } from "@/components/compare/CompareView";
import { TypeCompare } from "@/components/compare/TypeCompare";
import { PageBanner } from "@/components/PageBanner";
import { SectionTitle } from "@/components/ui";
import { getFeatures, getProducts, getStores } from "@/lib/data";
import { typeCompareTable } from "@/lib/typeCompare";

// 매장 찾기 버튼은 매장 자료에 그 제품이 있을 때만 보인다(중복 없이).
const STORE_PRODUCT_IDS = [...new Set(getStores().flatMap((store) => store.products.map((item) => item.product_id)))];

export default function Page() {
  return (
    <>
      <PageBanner
        no="02"
        label="비교"
        lead="고른 제품을 나란히 본다"
        title="제품 나란히"
        accent="비교"
        photo="store"
      />
      <section className="flex flex-col gap-8 px-6 py-10 sm:px-14">
        <SectionTitle no="01" label="종류부터" title="AI 안경 두 종류 · 대표 제품" />
        <p className="text-muted">
          소리로 알려 주는 음성 · 카메라형과 렌즈에 글자를 띄우는 화면형, 대표 제품 넷을 같은 줄에서 견줍니다. 값은 제품 자료에서
          가져오고, 없는 값은 「확인 중」으로 둡니다.
        </p>
        <TypeCompare table={typeCompareTable(getProducts())} storeProductIds={STORE_PRODUCT_IDS} />
      </section>
      <section className="flex flex-col gap-8 px-6 py-10 sm:px-14">
        <SectionTitle no="02" label="비교" title="사양 · 가격 · 기능" />
        <p className="text-muted">같은 항목을 같은 줄에 놓습니다. 값이 없는 칸은 「확인 중」입니다.</p>
        <Suspense fallback={<p className="text-muted">불러오는 중</p>}>
          <CompareView products={getProducts()} features={getFeatures()} />
        </Suspense>
      </section>
    </>
  );
}
