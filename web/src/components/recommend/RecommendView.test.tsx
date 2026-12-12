import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { Product, ProductSpecs } from "@/lib/types";

import { RecommendView } from "./RecommendView";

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

function makeProduct(id: string, name: string, category: Product["category"], price: number): Product {
  return {
    id,
    name_ko: name,
    name_en: id,
    maker: "테스트",
    category,
    status: "kr_released",
    released_kr: "2026-05-25",
    summary: "테스트용",
    official_url: null,
    specs: { ...EMPTY_SPECS },
    sellers: [],
    prices: [{ model: "기본", list_price: price, sale_price: null, currency: "KRW", source_url: "https://example.com", checked_at: "2026-12-11" }],
    image: null,
    overseas: null,
    sources: [{ url: "https://example.com", kind: "official", note: "" }],
    checked_at: "2026-12-11",
  };
}

const PRODUCTS = [
  makeProduct("glass", "디스플레이 안경", "display", 900000),
  makeProduct("camera", "카메라 안경", "voice_camera", 500000),
];

describe("RecommendView", () => {
  it("질문 넷에 답하기 전에는 결과를 보이지 않는다", () => {
    render(<RecommendView products={PRODUCTS} features={[]} />);
    expect(screen.getByText("질문 넷에 모두 답하면 맞는 제품이 아래에 나옵니다.")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "추천 결과" })).not.toBeInTheDocument();
  });

  it("네 질문에 답하면 점수 순 결과와 이유 · 주의 칸을 보인다", async () => {
    render(<RecommendView products={PRODUCTS} features={[]} />);
    await userEvent.click(screen.getByRole("button", { name: "번역 · 정보를 눈앞에서 보기" }));
    await userEvent.click(screen.getByRole("button", { name: "상관없음" }));
    await userEvent.click(screen.getByRole("button", { name: "안 쓴다" }));
    await userEvent.click(screen.getByRole("button", { name: "직구도 괜찮다" }));

    const results = screen.getByRole("region", { name: "추천 결과" });
    const names = results.querySelectorAll("h3");
    expect(names[0]?.textContent).toBe("디스플레이 안경");
    expect(screen.getByText("디스플레이형(화면 사양은 확인 중)")).toBeInTheDocument();
    expect(screen.getByText("이 2개 비교하기")).toBeInTheDocument();
    expect(screen.getByText("추천 규칙은 코드로 고정돼 있고 AI가 고르지 않습니다. 광고 · 제휴 없음.")).toBeInTheDocument();
  });
});
