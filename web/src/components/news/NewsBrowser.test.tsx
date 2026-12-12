import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { NewsItem } from "@/lib/types";

import { NewsBrowser } from "./NewsBrowser";

const items: NewsItem[] = [
  {
    id: "1",
    title: "레이밴 메타 신제품 소식",
    publisher: "매체A",
    published_at: "2026-12-11",
    url: "https://example.com/1",
    product_ids: ["ray-ban-meta"],
    summary: "요약 한 줄",
    summary_source: "gemini",
    checked_at: "2026-12-11",
  },
  {
    id: "2",
    title: "이븐 G2 체험기",
    publisher: "매체B",
    published_at: "2026-12-10",
    url: "https://example.com/2",
    product_ids: ["even-g2"],
    summary: null,
    summary_source: "none",
    checked_at: "2026-12-11",
  },
];

describe("NewsBrowser", () => {
  it("제품 칩을 누르면 그 제품 기사만 남기고 AI 요약 표식은 요약이 있을 때만 보인다", async () => {
    render(<NewsBrowser items={items} names={{ "ray-ban-meta": "레이밴 메타", "even-g2": "이븐 G2" }} />);
    expect(screen.getByText("이븐 G2 체험기")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "레이밴 메타 1" }));
    expect(screen.queryByText("이븐 G2 체험기")).toBeNull();
    expect(screen.getByText("요약 한 줄")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "레이밴 메타 1" })).toHaveAttribute("aria-pressed", "true");
  });

  it("찾기 칸에 입력하면 제목으로 거른다", async () => {
    render(<NewsBrowser items={items} names={{}} />);
    await userEvent.type(screen.getByRole("searchbox"), "체험기");
    expect(screen.queryByText("레이밴 메타 신제품 소식")).toBeNull();
    expect(screen.getByText("이븐 G2 체험기")).toBeInTheDocument();
  });
});
