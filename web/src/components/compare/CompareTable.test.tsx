import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { buildFeatureRows, buildSpecRows } from "@/lib/compare";
import type { Product } from "@/lib/types";

import { CompareTable } from "./CompareTable";

const product: Product = {
  id: "ray",
  name_ko: "레이밴 메타",
  name_en: "ray",
  maker: "메타",
  category: "voice_camera",
  status: "kr_released",
  released_kr: "2026-01-01",
  summary: "",
  official_url: null,
  specs: {
    weight_g: { value: 51.5, source_url: "https://example.com/weight", checked_at: "2026-12-11" },
    battery: null,
    camera: null,
    display: null,
    assistant: null,
    korean_support: null,
    prescription: null,
    companion: null,
  },
  sellers: [],
  prices: [
    { model: "A", list_price: 740000, sale_price: null, currency: "KRW", source_url: "https://example.com/price", checked_at: "2026-12-11" },
    { model: "B", list_price: 690000, sale_price: 517500, currency: "KRW", source_url: "https://example.com/price", checked_at: "2026-12-11" },
  ],
  image: null,
  overseas: null,
  sources: [{ url: "https://example.com/price", kind: "official", note: "" }],
  checked_at: "2026-12-11",
};

describe("CompareTable 출처", () => {
  it("값이 있는 칸에는 출처 링크(새 창, 확인 날짜)를 붙이고 「확인 중」 칸에는 붙이지 않는다", () => {
    render(<CompareTable products={[product]} specRows={buildSpecRows([product])} featureRows={buildFeatureRows([product], [])} />);
    expect(screen.getByText("51.5g")).toBeInTheDocument();
    expect(screen.getByText("517,500원 ~부터")).toBeInTheDocument();
    const links = screen.getAllByRole("link", { name: "출처" });
    const weightLink = links.find((link) => link.getAttribute("href") === "https://example.com/weight");
    expect(weightLink).toBeDefined();
    expect(weightLink?.getAttribute("target")).toBe("_blank");
    expect(weightLink?.getAttribute("rel")).toBe("noopener noreferrer");
    expect(weightLink?.getAttribute("title")).toBe("확인 2026-12-11");
    expect(links.some((link) => link.getAttribute("href") === "https://example.com/price")).toBe(true);
    expect(screen.getAllByText("확인 중").length).toBeGreaterThan(0);
  });
});
