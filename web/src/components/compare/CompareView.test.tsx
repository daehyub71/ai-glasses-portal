import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Product, ProductSpecs } from "@/lib/types";

import { CompareView } from "./CompareView";

const { replace, router, search } = vi.hoisted(() => {
  const replace = vi.fn();
  return { replace, router: { replace }, search: { current: "" } };
});

vi.mock("next/navigation", () => ({
  useRouter: () => router,
  useSearchParams: () => new URLSearchParams(search.current),
}));

const EMPTY_SPECS: ProductSpecs = {
  weight_g: null,
  battery: null,
  camera: null,
  display: null,
  assistant: null,
  korean_support: null,
  prescription: null,
  companion: null,
};

function makeProduct(id: string, name: string, weight: number): Product {
  return {
    id,
    name_ko: name,
    name_en: id,
    maker: "테스트",
    category: "voice_camera",
    status: "kr_released",
    released_kr: "2026-05-25",
    summary: "테스트용",
    official_url: null,
    specs: { ...EMPTY_SPECS, weight_g: { value: weight, source_url: "https://example.com", checked_at: "2026-12-11" } },
    sellers: [],
    prices: [{ model: "기본", list_price: 500000, sale_price: null, currency: "KRW", source_url: "https://example.com", checked_at: "2026-12-11" }],
    image: null,
    overseas: null,
    sources: [{ url: "https://example.com", kind: "official", note: "" }],
    checked_at: "2026-12-11",
  };
}

const PRODUCTS = [makeProduct("ray", "레이 안경", 51), makeProduct("rokid", "로키 안경", 49)];

describe("CompareView", () => {
  beforeEach(() => {
    replace.mockClear();
    localStorage.clear();
    search.current = "";
  });

  it("주소의 ids 로 고른 제품을 칩과 표에 보인다", () => {
    search.current = "ids=ray,rokid";
    render(<CompareView products={PRODUCTS} features={[]} />);
    expect(screen.getByRole("button", { name: "레이 안경 빼기" })).toBeInTheDocument();
    expect(screen.getAllByRole("columnheader", { name: /로키 안경/ })).not.toHaveLength(0);
    expect(screen.getByText("51g")).toBeInTheDocument();
  });

  it("빼기를 누르면 주소와 localStorage 를 같이 맞춘다", async () => {
    search.current = "ids=ray,rokid";
    render(<CompareView products={PRODUCTS} features={[]} />);
    await userEvent.click(screen.getByRole("button", { name: "레이 안경 빼기" }));
    expect(replace).toHaveBeenCalledWith("/compare/?ids=rokid");
    expect(localStorage.getItem("agp.compare")).toBe('["rokid"]');
  });

  it("주소에 ids 가 없으면 localStorage 목록으로 채운다", async () => {
    localStorage.setItem("agp.compare", JSON.stringify(["rokid"]));
    render(<CompareView products={PRODUCTS} features={[]} />);
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/compare/?ids=rokid"));
    expect(screen.getByRole("button", { name: "로키 안경 빼기" })).toBeInTheDocument();
  });

  it("고른 제품이 없으면 안내와 제품 고르기 링크", () => {
    render(<CompareView products={PRODUCTS} features={[]} />);
    expect(screen.getByText("비교할 제품을 골라 주세요")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "제품 고르기 →" })).toHaveAttribute("href", expect.stringMatching(/^\/products\/?$/));
  });
});
