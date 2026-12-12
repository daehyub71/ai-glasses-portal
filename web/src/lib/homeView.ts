// 홈 화면 계산 (순수 함수): 제품 요점 · 대표 가격 · 매장 상태 집계 · 미리보기 목록.
import { sortNewsByDate } from "./newsFilter";
import { sortOutlook } from "./outlookView";
import { isYoutubeId, sortVideos } from "./videoFilter";
import type { NewsItem, Outlook, Product, ProductCategory, Store, Video } from "./types";

/** 유형 칸에 쓰는 글자. */
export const CATEGORY_LABEL: Record<ProductCategory, string> = {
  voice_camera: "음성 · 카메라형",
  display: "화면형",
  reference_xr: "XR 참고형",
};

/** 홈 「지금 살 수 있는 다섯」 순서대로 제품을 고른다. 자료에 없는 id 는 건너뛴다. */
export function pickProducts(products: readonly Product[], ids: readonly string[]): Product[] {
  return ids.flatMap((id) => {
    const found = products.find((product) => product.id === id);
    return found === undefined ? [] : [found];
  });
}

/**
 * 카드 요점: 유형 · 렌즈 화면 · 카메라 · AI 비서 · 무게 가운데 값이 있는 것만 싣는다.
 * 하나도 없으면 「확인 중」 한 줄.
 */
export function productPoints(product: Product): string[] {
  const points: string[] = [CATEGORY_LABEL[product.category]];
  const { display, camera, assistant, weight_g } = product.specs;
  if (display !== null) points.push(`렌즈 화면 ${display.value}`);
  if (camera !== null) points.push(`카메라 ${camera.value}`);
  if (assistant !== null) points.push(`AI 비서 ${assistant.value}`);
  if (weight_g !== null) points.push(`무게 ${weight_g.value}g`);
  return points.length > 1 ? points : ["확인 중"];
}

/** 매장 상태별 곳 수. 구매 확인 · 체험 확인은 곳 단위로 세고, 둘 다 없는 곳이 「취급 확인 중」이다. */
export function storeStatusCounts(stores: readonly Store[]): { purchase: number; trial: number; checking: number } {
  let purchase = 0;
  let trial = 0;
  let checking = 0;
  for (const store of stores) {
    const hasPurchase = store.products.some((row) => row.status === "purchase_confirmed");
    const hasTrial = store.products.some((row) => row.status === "trial_confirmed");
    if (hasPurchase) purchase += 1;
    if (hasTrial) trial += 1;
    if (!hasPurchase && !hasTrial) checking += 1;
  }
  return { purchase, trial, checking };
}

/** 홈 영상 미리보기: 쇼츠와 잘못된 id 를 뺀 최신 n편. */
export function latestVideos(videos: readonly Video[], count: number): Video[] {
  return sortVideos(videos.filter((video) => !video.is_short && isYoutubeId(video.id))).slice(0, count);
}

/** 홈 뉴스 미리보기: 최신 n건. */
export function latestNews(items: readonly NewsItem[], count: number): NewsItem[] {
  return sortNewsByDate(items).slice(0, count);
}

/** 홈 출시 예정 미리보기: 시간순 앞 n건. */
export function firstOutlook(items: readonly Outlook[], count: number): Outlook[] {
  return sortOutlook(items).slice(0, count);
}
