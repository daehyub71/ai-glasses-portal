import { render, screen, within, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { makeProduct } from "@/components/products/fixtures";
import type { Store } from "@/lib/types";

import { StoreExplorer } from "./StoreExplorer";

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(""),
}));

vi.mock("next/dynamic", () => ({
  default: () => () => null,
}));

const PRODUCTS = [makeProduct({ id: "ray-ban-meta", name_ko: "레이밴 메타" })];

const STORE: Store = {
  id: "s1",
  name: "정적 매장",
  chain: "chain",
  address_road: "서울시 어딘가",
  sido: "서울특별시",
  sgg: "중구",
  geo: null,
  products: [{ product_id: "ray-ban-meta", status: "purchase_confirmed", evidence_url: null, checked_at: "2026-12-11" }],
  hours: null,
  origin: "chain_list",
  source_url: "https://example.com/store",
  checked_at: "2026-12-11",
};

const REPORT_ROW = {
  id: 7,
  store_name: "제보 매장",
  address: "경기도 수원시 팔달구 정조로 1",
  product_ids: ["ray-ban-meta"],
  action: "bought",
  visited_on: "2026-12-10",
  memo: "",
  pin: null,
  store_id: null,
  status: "unverified",
  created_at: "2026-12-10T10:00:00Z",
};

describe("StoreExplorer 제보 층 (N6)", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("제보 요청이 실패해도 정적 매장 목록은 그대로 뜨고 제보 칩은 없다", async () => {
    vi.mocked(fetch).mockRejectedValue(new TypeError("network down"));
    render(<StoreExplorer stores={[STORE]} products={PRODUCTS} chainNames={{}} />);
    expect(screen.getByRole("heading", { name: "정적 매장" })).toBeInTheDocument();
    await waitFor(() => expect(fetch).toHaveBeenCalledWith("/api/reports", expect.anything()));
    expect(screen.queryByRole("button", { name: "제보 · 미확인" })).toBeNull();
    expect(screen.getByRole("heading", { name: "정적 매장" })).toBeInTheDocument();
  });

  it("404 면 아무것도 바뀌지 않는다", async () => {
    vi.mocked(fetch).mockResolvedValue(new Response("{}", { status: 404 }));
    render(<StoreExplorer stores={[STORE]} products={PRODUCTS} chainNames={{}} />);
    await waitFor(() => expect(fetch).toHaveBeenCalled());
    expect(screen.getByRole("heading", { name: "정적 매장" })).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "제보 목록" })).toBeNull();
  });

  it("제보가 오면 칩과 제보 묶음 카드를 보이고, 글은 글자로 그린다", async () => {
    // 꺾쇠가 든 줄은 규칙에 걸려 버리고, 특수 글자만 있는 줄은 글자 그대로 보인다.
    const special = { ...REPORT_ROW, store_name: `A&B "가" 'x'` };
    const evil = { ...REPORT_ROW, id: 8, store_name: '<img src="x" onerror="alert(1)">' };
    vi.mocked(fetch).mockResolvedValue(
      new Response(JSON.stringify({ reports: [special, evil] }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    const { container } = render(<StoreExplorer stores={[STORE]} products={PRODUCTS} chainNames={{}} />);
    expect(await screen.findByRole("button", { name: "제보 · 미확인" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("region", { name: "제보 목록" })).toBeInTheDocument();
    expect(screen.getByText(`A&B "가" 'x'`)).toBeInTheDocument();
    expect(screen.queryByText(/onerror/)).toBeNull();
    expect(container.querySelector("img")).toBeNull();
  });
  it("제보 묶음은 매장 카드보다 위에 놓인다", async () => {
    vi.mocked(fetch).mockResolvedValue(
      new Response(JSON.stringify({ reports: [REPORT_ROW] }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    render(<StoreExplorer stores={[STORE]} products={PRODUCTS} chainNames={{}} />);
    const region = await screen.findByRole("region", { name: "제보 목록" });
    const list = screen.getByRole("region", { name: "매장 목록" });
    const firstStore = within(list).getByText(STORE.name);
    expect(region.compareDocumentPosition(firstStore) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
});
