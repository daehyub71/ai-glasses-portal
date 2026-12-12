import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { Product } from "@/lib/types";

import { Badge, Card, Chip, ProductPhoto, SectionTitle, SourceNote } from "./ui";

describe("Chip", () => {
  it("클릭하면 onClick 을 부르고 선택 상태를 aria-pressed 로 보여 준다", async () => {
    const onClick = vi.fn();
    render(
      <Chip active onClick={onClick}>
        음악
      </Chip>,
    );
    const button = screen.getByRole("button", { name: "음악" });
    expect(button).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(button);
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("href 가 있으면 링크로 그린다", () => {
    render(<Chip href="/products/">제품</Chip>);
    // trailingSlash 설정은 빌드 때만 적용되므로 끝 슬래시 유무는 둘 다 허용한다.
    expect(screen.getByRole("link", { name: "제품" }).getAttribute("href")).toMatch(/^\/products\/?$/);
  });
});

describe("Card", () => {
  it("자식을 그대로 담는다", () => {
    render(<Card>내용</Card>);
    expect(screen.getByText("내용")).toBeInTheDocument();
  });
});

describe("Badge", () => {
  it("tone 에 맞는 기본 글자를 쓴다", () => {
    const { rerender } = render(<Badge tone="official" />);
    expect(screen.getByText("공식")).toBeInTheDocument();
    rerender(<Badge tone="unknown" />);
    expect(screen.getByText("확인 중")).toBeInTheDocument();
  });

  it("자식이 있으면 자식 글자를 쓴다", () => {
    render(<Badge tone="ok">체험 확인됨</Badge>);
    expect(screen.getByText("체험 확인됨")).toBeInTheDocument();
  });
});

describe("SourceNote", () => {
  it("새 창 링크와 확인 날짜를 보여 준다", () => {
    render(<SourceNote url="https://example.com/a" checkedAt="2026-12-11" label="공식 몰" />);
    const link = screen.getByRole("link", { name: "공식 몰" });
    expect(link).toHaveAttribute("href", "https://example.com/a");
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
    expect(screen.getByText(/확인 2026-12-11/)).toBeInTheDocument();
  });
});

describe("ProductPhoto", () => {
  it("사진이 없으므로 빈 자리와 공식 페이지 링크를 보여 준다", () => {
    const product = {
      name_ko: "로키드 글래스",
      official_url: "https://kr.rokid.com/shop",
      image: null,
    } as Product;
    render(<ProductPhoto product={product} />);
    expect(screen.getByRole("link", { name: "공식 페이지에서 보기" })).toHaveAttribute(
      "href",
      "https://kr.rokid.com/shop",
    );
  });
});

describe("SectionTitle", () => {
  it("번호 · 이름과 제목을 보여 준다", () => {
    render(<SectionTitle no="02" label="PRODUCTS" title="AI 안경, 조건으로 고르기" />);
    expect(screen.getByText("02 · PRODUCTS")).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 2 })).toHaveTextContent("AI 안경, 조건으로 고르기");
  });
});
