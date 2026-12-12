import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { feature, krPrice, makeProduct } from "./fixtures";
import { ProductFinder } from "./ProductFinder";

const products = [
  makeProduct({
    id: "light",
    name_ko: "가벼운 안경",
    prices: [krPrice(599000)],
    specs: {
      weight_g: { value: 38.5, source_url: "https://example.com/s", checked_at: "2026-12-11" },
      battery: null,
      camera: null,
      display: null,
      assistant: null,
      korean_support: null,
      prescription: null,
      companion: null,
    },
  }),
  makeProduct({ id: "heavy", name_ko: "무거운 안경", prices: [krPrice(740000)] }),
  makeProduct({ id: "abroad", name_ko: "해외 안경", status: "overseas_only", prices: [krPrice(100)] }),
];
const features = [feature("light", "music", "works")];

describe("ProductFinder", () => {
  it("기본은 국내 판매만 보여 주고 카드에 제조사 · 이름 · 가격을 낸다", () => {
    render(<ProductFinder products={products} features={features} />);
    expect(screen.getByText("국내 판매 2종 · 조건에 맞는 제품 2종")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "가벼운 안경" }).getAttribute("href")).toMatch(/^\/products\/light\/?$/);
    expect(screen.getByText("599,000원")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "해외 안경" })).not.toBeInTheDocument();
  });

  it("무게 50g 이하 칩을 누르면 조건에 맞는 수가 바뀐다", async () => {
    render(<ProductFinder products={products} features={features} />);
    await userEvent.click(screen.getByRole("button", { name: "50g 이하" }));
    expect(screen.getByText("국내 판매 2종 · 조건에 맞는 제품 1종")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "50g 이하" })).toHaveAttribute("aria-pressed", "true");
  });

  it("조건 지우기를 누르면 기본 조건으로 돌아간다", async () => {
    render(<ProductFinder products={products} features={features} />);
    await userEvent.click(screen.getByRole("button", { name: "50g 이하" }));
    await userEvent.click(screen.getByRole("button", { name: "조건 지우기" }));
    expect(screen.getByText("국내 판매 2종 · 조건에 맞는 제품 2종")).toBeInTheDocument();
  });

  it("비교에 담으면 아래 띠에 이름이 나오고 비교 주소가 붙는다", async () => {
    render(<ProductFinder products={products} features={features} />);
    const card = screen.getByRole("link", { name: "무거운 안경" }).closest("div") as HTMLElement;
    await userEvent.click(within(card).getByRole("checkbox", { name: "비교에 담기" }));
    expect(screen.getByText(/비교에 담은 제품 1개/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "나란히 비교 →" }).getAttribute("href")).toMatch(/^\/compare\/?\?ids=heavy$/);
  });
});
