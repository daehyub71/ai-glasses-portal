"use client";
// 매장 지도 (react-leaflet). 표식: 체험 = 채운 원(accent), 구매 = 채운 원(sub), 확인 중 = 흰 원 + ink 테두리,
// 제보 · 미확인 = 흰 마름모 ◇ + ink 테두리.
import "leaflet/dist/leaflet.css";
import L from "leaflet";
import Link from "next/link";
import { useEffect } from "react";
import { CircleMarker, MapContainer, Marker, TileLayer, Tooltip, useMap } from "react-leaflet";

import { Badge } from "@/components/ui";
import { productName } from "@/lib/format";
import { chainLabel, type StoreMark } from "@/lib/storeFilter";
import type { Report } from "@/lib/reports";
import type { Product, Store } from "@/lib/types";

import { TILE } from "./basemap";
import { ReportCard } from "./ReportCard";
import { MARK_COLOR, MARK_LABEL, MARK_TONE } from "./markView";

export interface StoreMapItem {
  store: Store;
  mark: StoreMark;
}

/** 지도에 찍는 제보 한 건. 위치는 제보 핀, 없으면 연결된 매장 좌표. */
export interface ReportMarker {
  report: Report;
  lat: number;
  lng: number;
}

export interface StoreMapProps {
  items: readonly StoreMapItem[];
  selectedId: string | null;
  products: readonly Product[];
  onSelect: (id: string) => void;
  onClear: () => void;
  /** 화면 전환 키 (목록 · 지도). 바뀌면 지도 크기를 다시 잰다. */
  layoutKey: string;
  /** 선택 매장으로 옮길 때 쓰는 중심 (없으면 서울 중심). */
  fallbackCenter: [number, number];
  /** 체인 id → 한글 이름. 선택 카드에 이름을 쓴다. */
  chainNames: Readonly<Record<string, string>>;
  /** 지도에 찍을 제보 (필터 · 제보 층 켬 상태를 거친 것). */
  reportMarkers: readonly ReportMarker[];
  /** 선택된 제보 id. */
  selectedReportId: number | null;
  onSelectReport: (id: number) => void;
}

/** 선택된 매장이 바뀌면 그 자리로 옮긴다. */
function FlyToSelected({ target }: { target: [number, number] | null }) {
  const map = useMap();
  useEffect(() => {
    if (target !== null) map.flyTo(target, Math.max(map.getZoom(), 15), { duration: 0.6 });
  }, [map, target]);
  return null;
}

/** 목록 · 지도 전환 때 지도 크기를 다시 잰다 (숨은 상태에서 열면 타일이 비는 문제). */
function ResizeOnLayout({ layoutKey }: { layoutKey: string }) {
  const map = useMap();
  useEffect(() => {
    map.invalidateSize();
  }, [map, layoutKey]);
  return null;
}

/** 표식 원의 모양. 확인 중은 흰 원에 ink 테두리로 구분한다. */
function markStyle(mark: StoreMark, selected: boolean) {
  const ink = "#0b1b33";
  if (mark === "checking") {
    return { color: ink, weight: 3, fillColor: "#ffffff", fillOpacity: 1, radius: selected ? 10 : 8 };
  }
  return { color: "#ffffff", weight: 3, fillColor: MARK_COLOR[mark], fillOpacity: 1, radius: selected ? 12 : 10 };
}

/** 제보 마름모 아이콘 (흰 바탕 · ink 테두리). 두 크기를 한 번씩만 만든다. */
const diamondIcons = new Map<boolean, L.DivIcon>();
function reportIcon(selected: boolean): L.DivIcon {
  const cached = diamondIcons.get(selected);
  if (cached) return cached;
  const size = selected ? 18 : 14;
  const icon = L.divIcon({
    className: "report-pin",
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
    html: `<span style="display:block;width:${size}px;height:${size}px;box-sizing:border-box;background:#ffffff;border:3px solid #0b1b33;transform:rotate(45deg)"></span>`,
  });
  diamondIcons.set(selected, icon);
  return icon;
}

/** 지도 본체. 점을 누르면 목록의 카드가 선택되고, 마름모(제보)를 누르면 제보 카드가 뜬다. */
export default function StoreMap({
  items,
  selectedId,
  products,
  onSelect,
  onClear,
  layoutKey,
  fallbackCenter,
  chainNames,
  reportMarkers,
  selectedReportId,
  onSelectReport,
}: StoreMapProps) {
  const selected = items.find((item) => item.store.id === selectedId) ?? null;
  const selectedReport = reportMarkers.find((m) => m.report.id === selectedReportId)?.report ?? null;
  const target: [number, number] | null =
    selected?.store.geo != null ? [selected.store.geo.lat, selected.store.geo.lng] : null;

  return (
    <div className="relative h-[70vh] w-full overflow-hidden rounded-[22px] md:h-[720px]">
      <MapContainer center={fallbackCenter} zoom={11} scrollWheelZoom className="h-full w-full">
        <TileLayer url={TILE.url} attribution={TILE.attribution} className={TILE.className} />
        <FlyToSelected target={target} />
        <ResizeOnLayout layoutKey={layoutKey} />
        {items.map(({ store, mark }) => {
          if (store.geo === null) return null;
          const style = markStyle(mark, store.id === selectedId);
          return (
            <CircleMarker
              key={store.id}
              center={[store.geo.lat, store.geo.lng]}
              radius={style.radius}
              pathOptions={{
                color: style.color,
                weight: style.weight,
                fillColor: style.fillColor,
                fillOpacity: style.fillOpacity,
              }}
              eventHandlers={{ click: () => onSelect(store.id) }}
            >
              <Tooltip>{store.name}</Tooltip>
            </CircleMarker>
          );
        })}
        {reportMarkers.map(({ report, lat, lng }) => (
          <Marker
            key={`report-${report.id}`}
            position={[lat, lng]}
            icon={reportIcon(report.id === selectedReportId)}
            eventHandlers={{ click: () => onSelectReport(report.id) }}
          >
            <Tooltip>{report.store_name}</Tooltip>
          </Marker>
        ))}
      </MapContainer>

      <div className="pointer-events-none absolute right-4 top-4 z-[500] flex flex-col gap-1.5 rounded-2xl bg-surface p-3 text-xs shadow-[0_6px_24px_rgba(8,20,45,0.12)]">
        <span className="flex items-center gap-2">
          <i className="inline-block h-3 w-3 rounded-full" style={{ background: MARK_COLOR.trial_confirmed }} />
          체험 확인됨
        </span>
        <span className="flex items-center gap-2">
          <i className="inline-block h-3 w-3 rounded-full" style={{ background: MARK_COLOR.purchase_confirmed }} />
          구매 확인됨
        </span>
        <span className="flex items-center gap-2">
          <i className="inline-block h-3 w-3 rounded-full border-[3px] border-ink bg-white" />
          취급 확인 중
        </span>
        {reportMarkers.length > 0 && (
          <span className="flex items-center gap-2">
            <i className="inline-block h-2.5 w-2.5 rotate-45 border-[3px] border-ink bg-white" />
            제보 · 미확인
          </span>
        )}
      </div>

      {selectedReport !== null && (
        <div className="absolute bottom-4 left-4 right-4 z-[500] flex flex-col gap-2 rounded-[22px] bg-surface p-4 shadow-[0_6px_24px_rgba(8,20,45,0.16)] sm:right-auto sm:w-[340px]">
          <ReportCard report={selectedReport} products={products} />
          <button
            type="button"
            onClick={onClear}
            className="self-start rounded-full bg-band px-4 py-2 text-sm font-bold text-ink"
          >
            닫기
          </button>
        </div>
      )}

      {selectedReport === null && selected !== null && (
        <div className="absolute bottom-4 left-4 right-4 z-[500] flex flex-col gap-2 rounded-[22px] bg-surface p-5 shadow-[0_6px_24px_rgba(8,20,45,0.16)] sm:right-auto sm:w-[340px]">
          <Badge tone={MARK_TONE[selected.mark]}>{MARK_LABEL[selected.mark]}</Badge>
          <h3 className="text-base font-black">{selected.store.name}</h3>
          <span className="text-sm text-muted">{chainLabel(chainNames, selected.store.chain)}</span>
          <span className="text-sm text-muted">
            {selected.store.products
              .filter((p) => p.status !== "checking")
              .map((p) => `${productName(products, p.product_id)}(${p.status === "trial_confirmed" ? "써 볼 수 있음" : "살 수 있음"})`)
              .join(" · ") || "써 볼 · 살 수 있는 제품은 아직 확인 중"}
          </span>
          <span className="text-sm text-muted">확인 {selected.store.checked_at}</span>
          <div className="flex flex-wrap gap-2">
            <a
              href={`https://map.naver.com/p/search/${encodeURIComponent(selected.store.name)}`}
              target="_blank"
              rel="noopener noreferrer"
              className="rounded-full bg-accent px-4 py-2 text-sm font-bold text-white"
            >
              길 찾기
            </a>
            <a
              href={selected.store.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="rounded-full bg-band px-4 py-2 text-sm font-bold text-ink"
            >
              출처 보기
            </a>
            <Link
              href={`/report/?store=${encodeURIComponent(selected.store.id)}`}
              className="rounded-full bg-band px-4 py-2 text-sm font-bold text-ink"
            >
              정보가 달라요
            </Link>
            <button
              type="button"
              onClick={onClear}
              className="rounded-full bg-band px-4 py-2 text-sm font-bold text-ink"
            >
              닫기
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
