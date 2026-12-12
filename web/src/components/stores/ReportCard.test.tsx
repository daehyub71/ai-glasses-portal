import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Report } from "@/lib/reports";

import { ReportCard } from "./ReportCard";

const PRODUCTS = [{ id: "ray-ban-meta", name_ko: "레이밴 메타" }];

function report(overrides: Partial<Report> = {}): Report {
  return {
    id: 1,
    store_name: "테스트 안경원",
    address: "서울특별시 중구 세종대로 1",
    product_ids: ["ray-ban-meta"],
    action: "tried",
    visited_on: "2026-12-10",
    memo: "직원이 써 보게 해 줬어요",
    pin: null,
    store_id: null,
    status: "unverified",
    created_at: "2026-12-10T10:00:00Z",
    ...overrides,
  };
}

describe("ReportCard", () => {
  it("제보 내용을 글자로 그린다(미확인 표식 · 제품 이름 · 행동 · 날짜)", () => {
    render(<ReportCard report={report()} products={PRODUCTS} />);
    expect(screen.getByText("제보 · 미확인")).toBeInTheDocument();
    expect(screen.getByText("레이밴 메타")).toBeInTheDocument();
    expect(screen.getByText("써 볼 수 있었다 · 2026-12-10 다녀옴")).toBeInTheDocument();
  });

  it("확인된 제보는 「제보 · 확인됨」", () => {
    render(<ReportCard report={report({ status: "confirmed" })} products={PRODUCTS} />);
    expect(screen.getByText("제보 · 확인됨")).toBeInTheDocument();
  });

  it("<img onerror> 가 든 글은 글자로만 남고 img 요소가 생기지 않는다", () => {
    const evil = '<img src="x" onerror="alert(1)">';
    const { container } = render(
      <ReportCard report={report({ store_name: evil, memo: '<a href="https://x.kr">링크</a>' })} products={PRODUCTS} />,
    );
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("a")).toBeNull();
    expect(screen.getByText(evil)).toBeInTheDocument();
    expect(screen.getByText('<a href="https://x.kr">링크</a>')).toBeInTheDocument();
  });
});
