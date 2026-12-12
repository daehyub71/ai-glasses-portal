// 자료형 — docs/SCHEMA.md 와 data/*.json 실제 값에 맞춘다. 파이프라인이 만든 자료를 읽기만 한다.

/** 출처 종류: 제조사 · 공식 유통사 · 공식 보도자료 / 언론 기사 / 블로그 · 커뮤니티(단서). */
export type SourceKind = "official" | "press" | "blog";

/** 출처 한 줄. */
export interface Source {
  url: string;
  kind: SourceKind;
  note: string;
}

/** 사양 한 칸. 값이 없으면 칸 자체가 null 이다. */
export interface SpecValue {
  value: string | number;
  source_url: string;
  checked_at: string;
}

export interface ProductSpecs {
  weight_g: SpecValue | null;
  battery: SpecValue | null;
  camera: SpecValue | null;
  display: SpecValue | null;
  assistant: SpecValue | null;
  korean_support: SpecValue | null;
  prescription: SpecValue | null;
  companion: SpecValue | null;
}

export type ProductCategory = "voice_camera" | "display" | "reference_xr";
export type ProductStatus = "kr_released" | "upcoming" | "overseas_only";
export type Currency = "KRW" | "USD" | "CNY" | "EUR" | "JPY";

export interface Seller {
  name: string;
  url: string;
}

export interface ProductPrice {
  model: string;
  list_price: number;
  sale_price: number | null;
  currency: Currency;
  source_url: string;
  checked_at: string;
}

/** 제조사 서버의 공식 사진 주소 한 건. 사진은 저장하지 않고 화면이 불러온다(DS4). */
export interface ProductImage {
  url: string;
  source_url: string;
  checked_at: string;
  /** 여백이 큰 사진을 키워 보이는 배율 (선택, 1 초과 4 이하). */
  zoom?: number;
}

export interface Overseas {
  countries: string[];
  note: string;
}

/** 제품 한 종. `released_kr` 는 data 에 kr_released 인데 null 인 줄이 있어(4종) null 을 허용한다. */
export interface Product {
  id: string;
  name_ko: string;
  name_en: string;
  maker: string;
  category: ProductCategory;
  status: ProductStatus;
  released_kr: string | null;
  summary: string;
  official_url: string | null;
  specs: ProductSpecs;
  sellers: Seller[];
  prices: ProductPrice[];
  image: ProductImage | null;
  overseas: Overseas | null;
  sources: Source[];
  checked_at: string;
}

export type FeatureKey =
  | "korean_voice_assistant"
  | "live_translation"
  | "navigation"
  | "photo_video"
  | "calls_messages"
  | "music"
  | "companion_app_kr";
export type FeatureStatus = "works" | "not" | "checking";

/** 국내에서 되는 기능 한 줄 (F19). */
export interface FeatureKr {
  product_id: string;
  feature: FeatureKey;
  status: FeatureStatus;
  note: string;
  source_url: string | null;
  checked_at: string;
}

export type OutlookLabel = "official" | "press" | "rumor";
export type KrLaunch = "yes" | "no" | "unknown";

/** 출시 예정 동향 한 건 (F3). */
export interface Outlook {
  id: string;
  title: string;
  maker: string;
  expected: string;
  kr_launch: KrLaunch;
  label: OutlookLabel;
  summary: string;
  sources: Source[];
  checked_at: string;
}

export type StoreProductStatus = "checking" | "purchase_confirmed" | "trial_confirmed";
export type StoreOrigin = "chain_list" | "report_confirmed" | "official_list";

export interface StoreProduct {
  product_id: string;
  status: StoreProductStatus;
  evidence_url: string | null;
  checked_at: string;
}

export interface StoreGeo {
  lat: number;
  lng: number;
  level: string;
}

/** 매장 한 곳 (F5 · F6). `geo` 가 null 이면 「위치 확인 중」. */
export interface Store {
  id: string;
  name: string;
  chain: string;
  address_road: string;
  sido: string;
  sgg: string;
  geo: StoreGeo | null;
  products: StoreProduct[];
  hours: string | null;
  origin: StoreOrigin;
  source_url: string;
  checked_at: string;
}

/** 행사 · 팝업 한 건 (F22). 자료는 아직 비어 있다. */
export interface EventItem {
  id: string;
  title: string;
  place: string;
  address_road: string | null;
  store_id: string | null;
  products: string[];
  starts: string;
  ends: string | null;
  source_url: string;
  checked_at: string;
}

export type PriceLinkSite = "danawa" | "enuri" | "naver";

export interface PriceLink {
  label: string;
  site: PriceLinkSite | string;
  url: string;
}

/** 공식 가격 범위. 가격이 없으면 `official` 자체가 null. */
export interface OfficialPriceRange {
  currency: "KRW";
  min: number;
  max: number;
  sale_min: number | null;
}

/** 가격 비교 검색 링크 한 묶음 (price_links.json). */
export interface PriceLinkSet {
  product_id: string;
  query: string;
  links: PriceLink[];
  official: OfficialPriceRange | null;
}

export type OfflineMethod = "visit" | "phone" | "official_notice";

/** 매장 현장 가격 (손으로 조사). 자료는 아직 비어 있다. */
export interface OfflinePrice {
  store_id: string;
  product_id: string;
  model: string;
  price: number;
  currency: "KRW";
  surveyed_at: string;
  method: OfflineMethod;
  note: string;
}

/** 공식 정가 변동 기록. 자료는 아직 비어 있다. */
export interface PriceHistoryEntry {
  product_id: string;
  model: string;
  date: string;
  list_price: number;
  currency: Currency;
  source_url: string;
  note: string;
}

export type RuleGrade = "verified" | "estimated";

export interface ImportFx {
  currency: Currency;
  krw: number;
  as_of: string;
  basis: string;
  source_url: string;
}

export interface ImportRule {
  id: string;
  value: number | null;
  unit: string | null;
  grade: RuleGrade;
  article: string;
  effective: string;
  source_url: string;
  text: string;
}

export interface DutyScenario {
  id: string;
  label: string;
  rate: number;
  grade: RuleGrade;
  note: string;
}

/** 직구 규칙 · 환율 · 관세율 경우 (import_rules.json). */
export interface ImportRules {
  checked_at: string;
  fx: ImportFx[];
  rules: ImportRule[];
  duty_scenarios: DutyScenario[];
}

export interface ImportEstimate {
  scenario_id: string;
  label: string;
  duty: number;
  vat: number;
  total: number;
  exempt: boolean;
}

/** 제품 가격 한 줄의 직구 예상 비용 (import_costs.json). 환율이 없으면 `skipped` 가 붙고 estimates 는 빈 배열. */
export interface ImportCost {
  product_id: string;
  model: string;
  price: number;
  currency: Currency;
  fx: { krw: number; as_of: string };
  shipping_assumed: number;
  estimates: ImportEstimate[];
  rule_ids: string[];
  skipped?: string;
}

export type NewsSummarySource = "gemini" | "haiku" | "none";

/** 뉴스 기사 한 줄 (F9 · F10). */
export interface NewsItem {
  id: string;
  title: string;
  publisher: string;
  published_at: string;
  url: string;
  product_ids: string[];
  summary: string | null;
  summary_source: NewsSummarySource;
  checked_at: string;
}

export type VideoKind = "short" | "compare" | "unboxing" | "review" | "news" | "other";

/** 유튜브 영상 한 편 (F16 · F24). 조회수 · 썸네일 주소는 저장하지 않는다. */
export interface Video {
  id: string;
  title: string;
  channel: string | null;
  channel_url: string | null;
  published_approx: string | null;
  seconds: number | null;
  kind: VideoKind;
  is_short: boolean;
  lang: "ko" | "en" | "other";
  product_ids: string[];
  found_at: string;
  queries: string[];
}

export interface TrendPoint {
  period: string;
  ratio: number;
}

/** 관심도 추이 한 계열. 「_topic」은 전체 기준 계열. */
export interface TrendSeries {
  id: string;
  name: string;
  keywords: string[];
  points: TrendPoint[];
  sparse?: boolean;
}

/** 검색어 트렌드 상대 지수 (trends.json). 실제 검색 횟수가 아니다. */
export interface Trends {
  source: string;
  source_url: string;
  checked: string;
  unit: string;
  start: string | null;
  end: string | null;
  last_period_partial?: boolean;
  note: string;
  series: TrendSeries[];
}
