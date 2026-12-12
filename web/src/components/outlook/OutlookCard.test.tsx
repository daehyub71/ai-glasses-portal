import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Outlook } from "@/lib/types";

import { OutlookCard } from "./OutlookCard";

const ITEM: Outlook = {
  id: "x",
  title: "차세대 안경",
  maker: "테스트",
  expected: "2027년 상반기",
  kr_launch: "unknown",
  label: "press",
  summary: "요약",
  sources: [
    { url: "https://example.com/first", kind: "press", note: "첫 보도" },
    { url: "https://example.com/second", kind: "official", note: "공식" },
  ],
  checked_at: "2026-12-11",
};

describe("OutlookCard 출처", () => {
  it("홈(compact)에서는 첫 출처 링크 1개와 확인 날짜를 보인다", () => {
    render(<OutlookCard item={ITEM} compact />);
    const link = screen.getByRole("link", { name: "출처" });
    expect(link).toHaveAttribute("href", "https://example.com/first");
    expect(link).toHaveAttribute("target", "_blank");
    expect(screen.getByText(/확인 2026-12-11/)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "공식" })).toBeNull();
  });
});
