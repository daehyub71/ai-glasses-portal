import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { SiteFooter } from "./SiteFooter";

describe("SiteFooter", () => {
  it("출처 원칙 · 광고 없음 · 마지막 갱신 날짜를 보여 준다", () => {
    render(<SiteFooter lastUpdated="2026-12-11" />);
    expect(screen.getByText("출처 · 확인 날짜 없이 싣지 않습니다")).toBeInTheDocument();
    expect(screen.getByText("광고 · 제휴 없음")).toBeInTheDocument();
    expect(screen.getByText("마지막 갱신 2026-12-11")).toBeInTheDocument();
  });
});
