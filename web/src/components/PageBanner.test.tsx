import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { PageBanner } from "./PageBanner";

describe("PageBanner", () => {
  it("번호 · 이름 · 한 줄 소개 · 제목 · 강조 낱말을 보여 준다", () => {
    render(
      <PageBanner no="01" label="매장 지도" lead="구매 · 체험 매장" title="써 보고 살 수 있는" accent="매장" photo="store">
        <span>칩 자리</span>
      </PageBanner>,
    );
    expect(screen.getByText("01")).toBeInTheDocument();
    expect(screen.getByText(/매장 지도/)).toBeInTheDocument();
    expect(screen.getByText("구매 · 체험 매장")).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("써 보고 살 수 있는 매장");
    expect(screen.getByText("매장", { selector: "span" })).toHaveClass("text-photo-accent");
    expect(screen.getByText("칩 자리")).toBeInTheDocument();
  });

  it("사진 종류에 따라 배경 사진 주소가 정해지고 AI 생성 사진 표기가 있다", () => {
    const { container, rerender } = render(
      <PageBanner no="00" label="홈" lead="소개" title="AI 안경 포털" photo="hero" />,
    );
    expect(container.querySelector("img")?.getAttribute("src")).toContain("hero-cool.jpg");
    expect(screen.getByText("AI 생성 사진")).toBeInTheDocument();

    rerender(<PageBanner no="01" label="매장" lead="소개" title="매장" photo="store" />);
    expect(container.querySelector("img")?.getAttribute("src")).toContain("store-cool.jpg");
  });
});
