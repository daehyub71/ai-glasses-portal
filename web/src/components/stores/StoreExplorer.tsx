"use client";
// 매장 지도 화면의 본체: 제품 · 상태 · 지역 · 찾기 필터, 목록 ↔ 지도 연동, 「내 위치 근처」.
import dynamic from "next/dynamic";
import { useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { Chip } from "@/components/ui";
import { type LatLng } from "@/lib/geo";
import { filterReports } from "@/lib/reports";
import {
  ALL_MARKS,
  chainLabel,
  filterStores,
  markFor,
  productChips,
  regionOptions,
  sortStores,
  splitByGeo,
  type StoreFilter,
  type StoreMark,
} from "@/lib/storeFilter";
import type { Product, Store } from "@/lib/types";

import { ReportCard } from "./ReportCard";
import { StoreCard } from "./StoreCard";
import { MARK_LABEL } from "./markView";
import type { ReportMarker, StoreMapItem } from "./StoreMap";
import { useReports } from "./useReports";

// 지도는 브라우저에서만 그린다 (leaflet 은 서버에서 로드하지 않는다).
const StoreMap = dynamic(() => import("./StoreMap"), {
  ssr: false,
  loading: () => <div className="h-[70vh] w-full rounded-[22px] bg-band md:h-[720px]" />,
});

/** 한 번에 보여 주는 목록 개수. */
const PAGE = 30;
/** 수도권 기본 지도 중심 (서울시청). */
const FALLBACK_CENTER: [number, number] = [37.5665, 126.978];
const STATUS_ORDER: StoreMark[] = ["trial_confirmed", "purchase_confirmed", "checking"];

export interface StoreExplorerProps {
  stores: Store[];
  products: Product[];
  /** 체인 id → 한글 이름 (없으면 id 를 쓴다). */
  chainNames: Record<string, string>;
}

/** 매장 목록 · 지도 화면. 자료는 서버 컴포넌트에서 넘겨받는다. */
export function StoreExplorer({ stores, products, chainNames }: StoreExplorerProps) {
  // 제품 칩: 매장에 걸린 제품만, 매장 집합이 같은 제품은 한 칩으로 묶는다.
  const chips = useMemo(() => productChips(stores, products.map((p) => p.id)), [stores, products]);
  const chipName = (id: string) => products.find((p) => p.id === id)?.name_ko ?? id;

  // 제품 상세의 「취급 매장」 링크(?product=id): 그 id 를 품은 칩을 처음 선택으로 연다.
  const requested = useSearchParams().get("product");
  const requestedKey = requested === null ? null : (chips.find((c) => c.ids.includes(requested))?.key ?? null);
  const [selectedKey, setSelectedKey] = useState<string | null>(requestedKey);
  const selectedChip = chips.find((c) => c.key === selectedKey) ?? null;
  const productIds = selectedChip === null ? null : selectedChip.ids;
  const [marks, setMarks] = useState<ReadonlySet<StoreMark>>(ALL_MARKS);
  const [sido, setSido] = useState<string | null>(null);
  const [sgg, setSgg] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [view, setView] = useState<"list" | "map">("list");
  const [limit, setLimit] = useState(PAGE);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedReportId, setSelectedReportId] = useState<number | null>(null);
  // 제보 · 미확인 층: 기본 켬. 제보가 한 건도 없으면 칩 자체가 보이지 않는다.
  const [reportsOn, setReportsOn] = useState(true);
  const reports = useReports();
  const [origin, setOrigin] = useState<LatLng | null>(null);
  const [locating, setLocating] = useState(false);
  const [geoError, setGeoError] = useState<string | null>(null);

  const regions = useMemo(() => regionOptions(stores, sido), [stores, sido]);

  const filter: StoreFilter = { productIds, marks, sido, sgg, query };
  const sorted = sortStores(filterStores(stores, filter, chainNames), origin, productIds);
  const { mapped, unlocated } = splitByGeo(sorted);

  // 지도 점 = 좌표 있는 매장 + 표식.
  const mapItems: StoreMapItem[] = mapped.flatMap((store) => {
    const mark = markFor(store, productIds);
    return mark === null ? [] : [{ store, mark }];
  });

  // 제보: 제품 · 글자로 거른 뒤, 층이 켜져 있을 때만 보인다. 위치는 핀, 없으면 연결된 매장 좌표.
  const visibleReports = reportsOn
    ? filterReports(reports, { productId: null, query }).filter(
        (r) => productIds === null || r.product_ids.some((id) => productIds.includes(id)),
      )
    : [];
  const storeById = new Map(stores.map((s) => [s.id, s] as const));
  const reportMarkers: ReportMarker[] = visibleReports.flatMap((report) => {
    const point = report.pin ?? (report.store_id !== null ? storeById.get(report.store_id)?.geo ?? null : null);
    return point === null ? [] : [{ report, lat: point.lat, lng: point.lng }];
  });

  const visibleMapped = mapped.slice(0, limit);
  const visibleUnlocated = unlocated.slice(0, Math.max(0, limit - mapped.length));
  const total = sorted.length;
  const hasMore = total > limit;

  // 지도 점을 누르면 목록의 그 카드가 보이도록 한 페이지 넓힌 뒤 스크롤.
  useEffect(() => {
    if (selectedId === null) return;
    const el = document.getElementById(`store-${selectedId}`);
    el?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [selectedId]);

  function handleSelect(id: string) {
    const index = sorted.findIndex((s) => s.id === id);
    if (index >= limit) setLimit(Math.ceil((index + 1) / PAGE) * PAGE);
    setSelectedReportId(null);
    setSelectedId(id);
  }

  function handleSelectReport(id: number) {
    setSelectedId(null);
    setSelectedReportId(id);
  }

  function clearSelection() {
    setSelectedId(null);
    setSelectedReportId(null);
  }

  // 필터를 바꾸면 목록은 다시 처음 30개부터.
  function changeProduct(key: string | null) {
    setSelectedKey(key);
    setLimit(PAGE);
  }

  function changeQuery(value: string) {
    setQuery(value);
    setLimit(PAGE);
  }

  function changeSgg(value: string | null) {
    setSgg(value);
    setLimit(PAGE);
  }

  function toggleMark(mark: StoreMark) {
    setLimit(PAGE);
    setMarks((prev) => {
      const next = new Set(prev);
      if (next.has(mark)) next.delete(mark);
      else next.add(mark);
      return next;
    });
  }

  function handleSido(value: string) {
    setSido(value === "" ? null : value);
    changeSgg(null);
  }

  /** 「내 위치 근처」를 누른 때만 위치를 한 번 받는다. 저장 · 전송하지 않는다. */
  function handleLocate() {
    setGeoError(null);
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setGeoError("이 기기에서는 위치를 쓸 수 없습니다. 지역 고르기를 써 주세요.");
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLocating(false);
        setOrigin({ lat: pos.coords.latitude, lng: pos.coords.longitude });
      },
      () => {
        setLocating(false);
        setGeoError("위치를 가져오지 못했습니다(허용 안 함 또는 실패). 지역 고르기를 써 주세요.");
      },
      { timeout: 10000, maximumAge: 60000 },
    );
  }

  return (
    <div className="flex flex-col gap-6 px-6 py-8 sm:px-14">
      {/* 제품 칩 줄 */}
      <div className="flex gap-2.5 overflow-x-auto pb-1 sm:flex-wrap" role="group" aria-label="제품 고르기">
        <Chip active={selectedKey === null} onClick={() => changeProduct(null)}>
          전체 제품
        </Chip>
        {chips.map((c) => (
          <Chip key={c.key} active={selectedKey === c.key} onClick={() => changeProduct(c.key)}>
            {c.ids.map(chipName).join(" · ")}
          </Chip>
        ))}
      </div>
      {selectedChip !== null && selectedChip.ids.length > 1 && (
        <p role="note" className="rounded-2xl bg-band px-4 py-3 text-sm text-ink">
          공식 판매처 안내가 제품별로 나누지 않아 {selectedChip.ids.length === 2 ? "두 제품" : `${selectedChip.ids.length}개 제품`}을
          같은 매장 목록으로 보여 줍니다(전부 「취급 확인 중」).
        </p>
      )}

      {/* 상태 칩 줄 (여러 개 켜고 끄기) */}
      <div className="flex gap-2.5 overflow-x-auto pb-1 sm:flex-wrap" role="group" aria-label="확인 상태 고르기">
        {STATUS_ORDER.map((mark) => (
          <Chip key={mark} active={marks.has(mark)} onClick={() => toggleMark(mark)}>
            {MARK_LABEL[mark]}
          </Chip>
        ))}
        {reports.length > 0 && (
          <Chip active={reportsOn} onClick={() => setReportsOn((on) => !on)}>
            제보 · 미확인
          </Chip>
        )}
      </div>

      {/* 지역 · 찾기 */}
      <div className="flex flex-wrap gap-3">
        <label className="flex flex-col gap-1 text-sm font-bold">
          시도
          <select
            className="rounded-xl bg-surface px-3 py-2.5 text-[15px] font-normal shadow-[0_2px_10px_rgba(8,20,45,0.08)]"
            value={sido ?? ""}
            onChange={(e) => handleSido(e.target.value)}
          >
            <option value="">전체</option>
            {regions.sido.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-sm font-bold">
          시군구
          <select
            className="rounded-xl bg-surface px-3 py-2.5 text-[15px] font-normal shadow-[0_2px_10px_rgba(8,20,45,0.08)]"
            value={sgg ?? ""}
            onChange={(e) => changeSgg(e.target.value === "" ? null : e.target.value)}
          >
            <option value="">전체</option>
            {regions.sgg.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <label className="flex min-w-[220px] flex-1 flex-col gap-1 text-sm font-bold">
          매장 찾기
          <input
            type="search"
            value={query}
            onChange={(e) => changeQuery(e.target.value)}
            placeholder="이름 · 주소 · 체인으로 찾기"
            className="rounded-xl bg-surface px-3 py-2.5 text-[15px] font-normal shadow-[0_2px_10px_rgba(8,20,45,0.08)]"
          />
        </label>
      </div>

      {/* 요약 · 내 위치 · 모바일 전환 */}
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <span className="font-bold">
          조건에 맞는 매장 {total}곳 · {origin !== null ? "내 위치에서 가까운 순" : "확인된 매장 먼저"}
        </span>
        <button
          type="button"
          onClick={origin !== null ? () => setOrigin(null) : handleLocate}
          disabled={locating}
          aria-pressed={origin !== null}
          className="rounded-full bg-surface px-4 py-2 font-bold shadow-[0_2px_10px_rgba(8,20,45,0.12)] disabled:opacity-60"
        >
          {locating ? "위치 찾는 중…" : origin !== null ? "위치 기준 끄기" : "내 위치 근처"}
        </button>
        {geoError !== null && <span role="status" className="text-muted">{geoError}</span>}
        <div className="ml-auto flex gap-2 md:hidden" role="group" aria-label="화면 전환">
          <Chip active={view === "list"} onClick={() => setView("list")}>
            목록
          </Chip>
          <Chip active={view === "map"} onClick={() => setView("map")}>
            지도
          </Chip>
        </div>
      </div>

      {/* 본문: 목록 + 지도 */}
      <div className="flex flex-col gap-5 md:flex-row md:items-start">
        <section
          aria-label="매장 목록"
          className={`${view === "map" ? "hidden" : "flex"} w-full flex-col gap-3 md:flex md:h-[720px] md:w-[420px] md:shrink-0 md:overflow-y-auto md:pr-1`}
        >
          {/* 제보는 매장 카드보다 위에 — 위치가 없는 제보도 바로 보이게(12-13 사용자). */}
          {visibleReports.length > 0 && (
            <section aria-label="제보 목록" className="flex flex-col gap-3 border-b border-line pb-4">
              <h3 className="pt-2 text-sm font-bold text-muted">
                제보 · 미확인 {visibleReports.length}건 (방문자 제보, 직접 확인 전)
              </h3>
              {visibleReports.map((report) => {
                const placed = reportMarkers.some((m) => m.report.id === report.id);
                return (
                  <div key={report.id} className="flex flex-col gap-1">
                    <ReportCard report={report} products={products} />
                    {!placed && <span className="px-1 text-sm text-muted">위치 확인 중</span>}
                  </div>
                );
              })}
            </section>
          )}
          {total === 0 && (
            <p className="rounded-[22px] bg-surface p-6 text-muted">조건에 맞는 매장이 없습니다. 조건을 넓혀 보세요.</p>
          )}
          {visibleMapped.map((store) => (
            <StoreCard
              key={store.id}
              store={store}
              chainName={chainLabel(chainNames, store.chain)}
              products={products}
              mark={markFor(store, productIds)}
              selected={store.id === selectedId}
              onSelect={handleSelect}
            />
          ))}
          {visibleUnlocated.length > 0 && (
            <>
              <h3 className="pt-2 text-sm font-bold text-muted">위치 확인 중 · {unlocated.length}곳 (지도에는 아직 없음)</h3>
              {visibleUnlocated.map((store) => (
                <StoreCard
                  key={store.id}
                  store={store}
                  chainName={chainLabel(chainNames, store.chain)}
                  products={products}
                  mark={markFor(store, productIds)}
                  selected={store.id === selectedId}
                  onSelect={handleSelect}
                />
              ))}
            </>
          )}
          {hasMore && (
            <button
              type="button"
              onClick={() => setLimit((n) => n + PAGE)}
              className="rounded-full bg-surface px-5 py-3 font-bold shadow-[0_2px_10px_rgba(8,20,45,0.12)]"
            >
              더 보기 (남은 {total - limit}곳)
            </button>
          )}
        </section>

        <section
          aria-label="매장 지도"
          className={`${view === "list" ? "hidden" : "flex"} min-w-0 flex-1 flex-col md:flex`}
        >
          <StoreMap
            items={mapItems}
            selectedId={selectedId}
            products={products}
            onSelect={handleSelect}
            onClear={clearSelection}
            layoutKey={view}
            fallbackCenter={FALLBACK_CENTER}
            chainNames={chainNames}
            reportMarkers={reportMarkers}
            selectedReportId={selectedReportId}
            onSelectReport={handleSelectReport}
          />
        </section>
      </div>
    </div>
  );
}
