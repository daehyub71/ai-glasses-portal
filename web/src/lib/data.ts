// 자료 접근 함수 — web/src/data/ 에 복사된 JSON 을 형을 붙여 내보낸다 (복사는 scripts/prepare.ts).
import chainsJson from "@/data/chains.json";
import eventsJson from "@/data/events.json";
import featuresJson from "@/data/features_kr.json";
import importCostsJson from "@/data/import_costs.json";
import importRulesJson from "@/data/import_rules.json";
import newsJson from "@/data/news.json";
import offlinePricesJson from "@/data/offline_prices.json";
import outlookJson from "@/data/outlook.json";
import priceHistoryJson from "@/data/price_history.json";
import priceLinksJson from "@/data/price_links.json";
import productsJson from "@/data/products.json";
import storesJson from "@/data/stores.json";
import trendsJson from "@/data/trends.json";
import videosJson from "@/data/videos.json";

import type {
  EventItem,
  FeatureKr,
  ImportCost,
  ImportRules,
  NewsItem,
  OfflinePrice,
  Outlook,
  PriceHistoryEntry,
  PriceLinkSet,
  Product,
  Store,
  Trends,
  Video,
} from "./types";

const products = productsJson as Product[];

/** 제품 전체 목록 (15종). */
export function getProducts(): Product[] {
  return products;
}

/** id 로 제품 한 종을 찾는다. 없으면 undefined. */
export function getProduct(id: string): Product | undefined {
  return products.find((product) => product.id === id);
}

/** 체인 id → 한글 이름 (sources 폴더의 source.json 에서 scripts/prepare.ts 가 만든다). */
export function getChainNames(): Record<string, string> {
  return chainsJson as Record<string, string>;
}

/** 국내에서 되는 기능 표 (F19). */
export function getFeatures(): FeatureKr[] {
  return featuresJson as FeatureKr[];
}

/** 출시 예정 동향 (F3). */
export function getOutlook(): Outlook[] {
  return outlookJson as Outlook[];
}

/** 매장 목록 (F5 · F6). */
export function getStores(): Store[] {
  return storesJson as Store[];
}

/** 행사 · 팝업 목록 (F22). */
export function getEvents(): EventItem[] {
  return eventsJson as EventItem[];
}

/** 가격 비교 검색 링크 (price_links.json). */
export function getPriceLinks(): PriceLinkSet[] {
  return priceLinksJson as PriceLinkSet[];
}

/** 매장 현장 가격. */
export function getOfflinePrices(): OfflinePrice[] {
  return offlinePricesJson as OfflinePrice[];
}

/** 공식 정가 변동 기록. */
export function getPriceHistory(): PriceHistoryEntry[] {
  return priceHistoryJson as PriceHistoryEntry[];
}

/** 직구 규칙 · 환율 · 관세율 경우. */
export function getImportRules(): ImportRules {
  return importRulesJson as ImportRules;
}

/** 직구 예상 비용 계산 결과. */
export function getImportCosts(): ImportCost[] {
  return importCostsJson as ImportCost[];
}

/** 뉴스 (F9 · F10). */
export function getNews(): NewsItem[] {
  return newsJson as NewsItem[];
}

/** 유튜브 영상 (F16 · F24). */
export function getVideos(): Video[] {
  return videosJson as Video[];
}

/** 관심도 추이 (T4-6). */
export function getTrends(): Trends {
  return trendsJson as Trends;
}

/** 페이지 하단 「마지막 갱신」 날짜: 제품 · 뉴스 · 출시 예정의 가장 늦은 확인 날짜(YYYY-MM-DD). */
export function getLastUpdated(): string {
  const dates = [
    ...products.map((product) => product.checked_at),
    ...getNews().map((item) => item.checked_at),
    ...getOutlook().map((item) => item.checked_at),
  ];
  return dates.reduce((latest, date) => (date > latest ? date : latest));
}
