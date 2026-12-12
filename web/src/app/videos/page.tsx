// 영상 (F24): 찾기 · 제품 · 종류 칩 · 쇼츠 빼기. ?q= 시작값을 읽으므로 클라이언트 부분은 Suspense 로 감싼다.
import { Suspense } from "react";

import { PageBanner } from "@/components/PageBanner";
import { VideoBrowser } from "@/components/videos/VideoBrowser";
import { getProducts, getVideos } from "@/lib/data";

export default function Page() {
  const products = getProducts();
  const names: Record<string, string> = Object.fromEntries(products.map((product) => [product.id, product.name_ko]));
  return (
    <>
      <PageBanner
        no="04"
        label="영상"
        lead="AI 안경 리뷰 · 비교 · 개봉 영상"
        title="영상으로 보기"
        photo="store"
      />
      <div className="px-6 py-12 sm:px-14">
        <Suspense fallback={<p className="text-muted">불러오는 중</p>}>
          <VideoBrowser videos={getVideos()} names={names} />
        </Suspense>
      </div>
    </>
  );
}
