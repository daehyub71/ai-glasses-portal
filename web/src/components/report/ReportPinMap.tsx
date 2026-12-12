"use client";
// 제보 위치 찍기 지도. 누른 자리에 표식 하나. 수도권 범위 검사는 폼(ReportForm)이 한다.
import "leaflet/dist/leaflet.css";
import { CircleMarker, MapContainer, TileLayer, useMapEvents } from "react-leaflet";

import { TILE } from "@/components/stores/basemap";
import type { ReportPin } from "@/lib/reports";

/** 수도권 기본 중심 (서울시청). */
const CENTER: [number, number] = [37.5665, 126.978];

export interface ReportPinMapProps {
  pin: ReportPin | null;
  onPick: (lat: number, lng: number) => void;
}

/** 지도를 누르면 그 자리를 알린다. */
function ClickToPick({ onPick }: { onPick: (lat: number, lng: number) => void }) {
  useMapEvents({
    click: (e) => onPick(e.latlng.lat, e.latlng.lng),
  });
  return null;
}

export default function ReportPinMap({ pin, onPick }: ReportPinMapProps) {
  return (
    <div className="h-[280px] w-full overflow-hidden rounded-[22px] md:h-[320px]">
      <MapContainer center={CENTER} zoom={10} scrollWheelZoom className="h-full w-full">
        <TileLayer url={TILE.url} attribution={TILE.attribution} className={TILE.className} />
        <ClickToPick onPick={onPick} />
        {pin !== null && (
          <CircleMarker
            center={[pin.lat, pin.lng]}
            radius={10}
            pathOptions={{ color: "#ffffff", weight: 3, fillColor: "#6a3df0", fillOpacity: 1 }}
          />
        )}
      </MapContainer>
    </div>
  );
}
