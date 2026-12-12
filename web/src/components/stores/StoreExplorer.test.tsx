import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { makeProduct } from "@/components/products/fixtures";
import type { Store } from "@/lib/types";

import { StoreExplorer } from "./StoreExplorer";

const query = vi.hoisted(() => ({ product: null as string | null }));

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(query.product === null ? "" : `product=${query.product}`),
}));

vi.mock("next/dynamic", () => ({
  default: () => () => null,
}));

const PRODUCTS = [
  makeProduct({ id: "ray-ban-meta", name_ko: "레이밴 메타" }),
  makeProduct({ id: "oakley-meta-hstn", name_ko: "오클리 메타 HSTN" }),
  makeProduct({ id: "rokid-glasses", name_ko: "로키드" }),
];

const CHECKING = { evidence_url: null, checked_at: "2026-12-11" };

// 레이밴 메타 · 오클리 메타 HSTN 은 같은 매장 목록 (한 칩으로 묶인다).
const STORE_META: Store = {
  id: "s1",
  name: "테스트 매장",
  chain: "chain",
  address_road: "서울시 어딘가",
  sido: "서울특별시",
  sgg: "중구",
  geo: null,
  products: [
    { product_id: "ray-ban-meta", status: "checking", ...CHECKING },
    { product_id: "oakley-meta-hstn", status: "checking", ...CHECKING },
  ],
  hours: null,
  origin: "chain_list",
  source_url: "https://example.com/store",
  checked_at: "2026-12-11",
};

const STORE_ROKID: Store = {
  ...STORE_META,
  id: "s2",
  name: "로키드 매장",
  products: [{ product_id: "rokid-glasses", status: "purchase_confirmed", ...CHECKING }],
};

const STORES = [STORE_META, STORE_ROKID];
const META_CHIP = "레이밴 메타 · 오클리 메타 HSTN";

describe("StoreExplorer 제품 칩 묶기", () => {
  beforeEach(() => {
    query.product = null;
  });

  it("같은 매장 목록의 제품은 칩 하나로 보이고 각각의 단독 칩은 없다", () => {
    render(<StoreExplorer stores={STORES} products={PRODUCTS} chainNames={{}} />);
    expect(screen.getByRole("button", { name: META_CHIP })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "레이밴 메타" })).toBeNull();
    expect(screen.queryByRole("button", { name: "오클리 메타 HSTN" })).toBeNull();
    expect(screen.getByRole("button", { name: "로키드" })).toBeInTheDocument();
  });

  it("묶인 칩을 고르면 안내 한 줄을 보이고, 다른 칩에서는 안 보인다", () => {
    render(<StoreExplorer stores={STORES} products={PRODUCTS} chainNames={{}} />);
    expect(screen.queryByRole("note")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: META_CHIP }));
    const note = screen.getByRole("note");
    expect(note).toHaveTextContent("공식 판매처 안내가 제품별로 나누지 않아 두 제품을 같은 매장 목록으로 보여 줍니다");
    expect(note).toHaveTextContent("「취급 확인 중」");
    expect(screen.getByRole("button", { name: META_CHIP })).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(screen.getByRole("button", { name: "로키드" }));
    expect(screen.queryByRole("note")).toBeNull();
  });

  it("?product=oakley-meta-hstn 으로 들어오면 묶인 칩이 눌린 상태", () => {
    query.product = "oakley-meta-hstn";
    render(<StoreExplorer stores={STORES} products={PRODUCTS} chainNames={{}} />);
    expect(screen.getByRole("button", { name: META_CHIP })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "로키드" })).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByRole("button", { name: "전체 제품" })).toHaveAttribute("aria-pressed", "false");
  });

  it("매장에 걸리지 않은 제품 id 는 무시하고 전체 제품을 고른다", () => {
    query.product = "no-such-product";
    render(<StoreExplorer stores={STORES} products={PRODUCTS} chainNames={{}} />);
    expect(screen.getByRole("button", { name: "전체 제품" })).toHaveAttribute("aria-pressed", "true");
  });

  it("묶인 칩을 고르면 목록은 두 제품 중 하나라도 걸린 매장을 보인다", () => {
    render(<StoreExplorer stores={STORES} products={PRODUCTS} chainNames={{}} />);
    fireEvent.click(screen.getByRole("button", { name: META_CHIP }));
    expect(screen.getByRole("heading", { name: "테스트 매장" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "로키드 매장" })).toBeNull();
  });
});
