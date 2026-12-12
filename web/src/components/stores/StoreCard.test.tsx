import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { Product, Store } from "@/lib/types";

import { StoreCard } from "./StoreCard";

const store: Store = {
  id: "s1",
  name: "블링크 망원점",
  chain: "blink",
  address_road: "서울특별시 마포구 포은로 93-1",
  sido: "서울특별시",
  sgg: "마포구",
  geo: { lat: 37.55, lng: 126.9, level: "building" },
  products: [{ product_id: "even-g2", status: "purchase_confirmed", evidence_url: null, checked_at: "2026-12-11" }],
  hours: null,
  origin: "official_list",
  source_url: "https://example.com/store",
  checked_at: "2026-12-11",
};

const products = [{ id: "even-g2", name_ko: "이븐 G2" }] as Product[];

describe("StoreCard", () => {
  it("이름 · 표식 · 제품별 확인 상태를 보여 주고, 누르면 그 id 를 넘긴다", async () => {
    const onSelect = vi.fn();
    render(<StoreCard store={store} chainName="블링크 안경" products={products} mark="purchase_confirmed" selected={false} onSelect={onSelect} />);
    expect(screen.getAllByText("구매 확인됨").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("이븐 G2")).toBeInTheDocument();
    expect(screen.getByText("블링크 안경")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /블링크 망원점/ }));
    expect(onSelect).toHaveBeenCalledWith("s1");
  });
});
