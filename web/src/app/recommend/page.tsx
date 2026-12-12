import { RecommendView } from "@/components/recommend/RecommendView";
import { PageBanner } from "@/components/PageBanner";
import { SectionTitle } from "@/components/ui";
import { getFeatures, getImportCosts, getProducts } from "@/lib/data";

export default function Page() {
  return (
    <>
      <PageBanner
        no="02"
        label="추천"
        lead="질문에 답하면 맞는 안경을 고른다"
        title="나에게 맞는 안경"
        accent="찾기"
        photo="hero"
      />
      <section className="flex flex-col gap-8 px-6 py-10 sm:px-14">
        <SectionTitle no="04" label="추천" title="질문 넷으로 고르기" />
        <RecommendView products={getProducts()} features={getFeatures()} importCosts={getImportCosts()} />
      </section>
    </>
  );
}
