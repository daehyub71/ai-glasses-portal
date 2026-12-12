// 바탕 지도 타일 (매장 지도 · 제보 위치 찍기가 같이 쓴다).
// NEXT_PUBLIC_CARTO_KEY 가 있으면 CARTO 밝은 지도, 없으면 OSM 회색조 (sudogwon-onbid-web MapView 와 같은 방식).
const CARTO_KEY = process.env.NEXT_PUBLIC_CARTO_KEY ?? "";
const OSM_ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';

export const TILE = CARTO_KEY
  ? {
      url: `https://basemaps.cartocdn.com/rastertiles/light_all/{z}/{x}/{y}{r}.png?key=${encodeURIComponent(CARTO_KEY)}`,
      attribution: `${OSM_ATTRIBUTION}, &copy; <a href="https://carto.com/attribution/">CARTO</a>`,
      className: undefined,
    }
  : { url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png", attribution: OSM_ATTRIBUTION, className: "tiles-gray" };
