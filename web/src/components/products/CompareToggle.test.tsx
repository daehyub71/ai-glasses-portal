import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { COMPARE_KEY } from "@/lib/productView";

import { CompareToggle } from "./CompareToggle";

afterEach(() => {
  window.localStorage.clear();
  vi.restoreAllMocks();
});

describe("CompareToggle", () => {
  it("담으면 저장소에 넣고 담김 표시로 바뀌며, 비교 보기 링크를 준다", async () => {
    const user = userEvent.setup();
    render(<CompareToggle productId="ray-ban-meta" />);
    await user.click(screen.getByRole("button", { name: "비교에 담기" }));
    expect(screen.getByRole("button", { name: /담김/ })).toBeInTheDocument();
    expect(window.localStorage.getItem(COMPARE_KEY)).toBe('["ray-ban-meta"]');
    expect(screen.getByRole("link", { name: "비교 보기 →" }).getAttribute("href")).toMatch(/^\/compare\/?$/);
  });

  it("세 개가 차면 네 번째 제품은 담을 수 없다고 안내한다", () => {
    window.localStorage.setItem(COMPARE_KEY, '["ray-ban-meta","rokid-glasses","even-g2"]');
    render(<CompareToggle productId="oakley-meta-hstn" />);
    expect(screen.getByRole("button", { name: "비교에 담기" })).toBeDisabled();
    expect(screen.getByText(/최대 3개/)).toBeInTheDocument();
  });

  it("저장소가 막혀도 화면이 깨지지 않는다", async () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    const user = userEvent.setup();
    render(<CompareToggle productId="ray-ban-meta" />);
    await user.click(screen.getByRole("button", { name: "비교에 담기" }));
    expect(screen.getByRole("button", { name: /담김/ })).toBeInTheDocument();
  });
});
