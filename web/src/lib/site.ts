// 사이트 공통 상수 · 메뉴 정의.

export const SITE_NAME = "AI 안경 포털";

export const NAV = [
  { href: "/stores/", label: "매장 지도" },
  { href: "/products/", label: "제품" },
  { href: "/compare/", label: "비교" },
  { href: "/prices/", label: "가격 · 관심도" },
  { href: "/videos/", label: "영상" },
  { href: "/news/", label: "뉴스" },
  { href: "/outlook/", label: "출시 예정" },
  { href: "/overseas/", label: "해외 · 직구" },
] as const;

/** 끝 슬래시를 떼어 비교하기 쉽게 만든다. 빈 경로는 「/」. */
function normalize(path: string): string {
  const trimmed = path.replace(/\/+$/, "");
  return trimmed === "" ? "/" : trimmed;
}

/**
 * 현재 경로가 메뉴 항목을 가리키는지 본다. 같은 경로이거나 그 하위 경로면 참.
 * 「/productsx/」 처럼 이름만 같은 경로는 거짓.
 */
export function isActivePath(pathname: string | null, href: string): boolean {
  if (pathname === null) return false;
  const current = normalize(pathname);
  const base = normalize(href);
  if (base === "/") return current === "/";
  return current === base || current.startsWith(`${base}/`);
}
