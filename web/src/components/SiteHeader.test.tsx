import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { SiteHeader } from "./SiteHeader";

vi.mock("next/navigation", () => ({
  usePathname: () => "/stores/",
}));

describe("SiteHeader", () => {
  it("사이트 이름과 일곱 개 메뉴를 보여 준다", () => {
    render(<SiteHeader />);
    expect(screen.getByText("AI 안경 포털")).toBeInTheDocument();
    for (const label of ["매장 지도", "제품", "가격 · 관심도", "영상", "뉴스", "출시 예정", "해외 · 직구"]) {
      expect(screen.getByRole("link", { name: label })).toBeInTheDocument();
    }
  });

  it("현재 경로의 메뉴만 aria-current 로 강조한다", () => {
    render(<SiteHeader />);
    expect(screen.getByRole("link", { name: "매장 지도" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: "제품" })).not.toHaveAttribute("aria-current");
  });
});
