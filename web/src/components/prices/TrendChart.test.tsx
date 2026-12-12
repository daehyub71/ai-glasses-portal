import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { Trends } from "@/lib/types";

import { TrendChart } from "./TrendChart";

const trends: Trends = {
  source: "네이버 검색어 트렌드 (NAVER API HUB)",
  source_url: "https://datalab.naver.com/keyword/trendSearch.naver",
  checked: "2026-12-11",
  unit: "week",
  start: "2026-11-30",
  end: "2026-12-11",
  last_period_partial: true,
  note: "기간 안 최댓값을 100으로 둔 상대 지수. 실제 검색 횟수가 아니다.",
  series: [
    {
      id: "_topic",
      name: "AI 안경(전체)",
      keywords: ["AI 안경"],
      points: [
        { period: "2026-11-30", ratio: 10 },
        { period: "2026-12-07", ratio: 20 },
      ],
    },
    {
      id: "rokid-glasses",
      name: "로키드 글래스",
      keywords: ["로키드"],
      points: [
        { period: "2026-11-30", ratio: 4 },
        { period: "2026-12-07", ratio: 8 },
      ],
    },
    {
      id: "meta-glasses",
      name: "메타 글래스",
      keywords: ["메타 글래스"],
      sparse: true,
      points: [{ period: "2026-11-30", ratio: 0.001 }],
    },
  ],
};

describe("TrendChart", () => {
  it("기본은 제품끼리 보기이고 전체 계열은 범례에 없다", () => {
    render(<TrendChart trends={trends} />);
    expect(screen.getByRole("button", { name: "제품끼리 보기" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.queryByRole("button", { name: /AI 안경\(전체\)/ })).toBeNull();
    expect(screen.getByRole("button", { name: /로키드 글래스/ })).toHaveAttribute("aria-pressed", "true");
  });

  it("자료가 부족한 계열은 「자료 부족」으로 표시하고 누를 수 없다", async () => {
    render(<TrendChart trends={trends} />);
    const chip = screen.getByRole("button", { name: /메타 글래스/ });
    expect(chip).toHaveTextContent("자료 부족");
    expect(chip).toBeDisabled();
    expect(chip).toHaveAttribute("aria-pressed", "false");
  });

  it("켜진 범례 칩은 aria-pressed 가 true 이고 꺼진 칩은 false 다", async () => {
    render(<TrendChart trends={trends} />);
    expect(screen.getByRole("button", { name: /로키드 글래스/ })).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(screen.getByRole("button", { name: /로키드 글래스/ }));
    expect(screen.getByRole("button", { name: /로키드 글래스/ })).toHaveAttribute("aria-pressed", "false");
  });

  it("범례 칩을 누르면 계열이 꺼지고 aria-pressed 가 바뀐다", async () => {
    render(<TrendChart trends={trends} />);
    const chip = screen.getByRole("button", { name: /로키드 글래스/ });
    await userEvent.click(chip);
    expect(chip).toHaveAttribute("aria-pressed", "false");
  });

  it("전체 검색량과 함께 보기로 바꾸면 전체 계열이 범례에 나온다", async () => {
    render(<TrendChart trends={trends} />);
    await userEvent.click(screen.getByRole("button", { name: "전체 검색량과 함께" }));
    expect(screen.getByRole("button", { name: /AI 안경\(전체\)/ })).toHaveAttribute("aria-pressed", "true");
  });

  it("상대 지수 문구와 출처를 보여 준다", () => {
    render(<TrendChart trends={trends} />);
    expect(screen.getByText("보이는 제품 가운데 최고점을 100으로 맞춘 상대 지수입니다. 실제 검색 횟수가 아닙니다.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: trends.source })).toHaveAttribute("href", trends.source_url);
  });

  it("척도 문구: 제품끼리 보기와 전체 함께 보기가 다르다", async () => {
    const user = userEvent.setup();
    render(<TrendChart trends={trends} />);
    expect(screen.getByText("보이는 제품 가운데 최고점을 100으로 맞춘 상대 지수입니다. 실제 검색 횟수가 아닙니다.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "전체 검색량과 함께" }));
    expect(screen.getByText("전체 검색량의 최고점을 100으로 둔 상대 지수입니다. 실제 검색 횟수가 아닙니다.")).toBeInTheDocument();
  });
});
