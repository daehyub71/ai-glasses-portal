import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { ImportLine } from "@/lib/importView";
import type { ImportRule } from "@/lib/types";

import { ImportTable } from "./ImportTable";

const lines: ImportLine[] = [
  {
    key: "halo:Halo:zero",
    productName: "브릴리언트 랩스 헤일로",
    model: "Halo",
    localPrice: "$399",
    fxText: "1,328.2원 (기준 2026-12-11)",
    shippingText: "$0 운임 가정",
    scenarioLabel: "관세 0%로 분류될 때",
    duty: "0원",
    vat: "52,995원",
    total: "582,946원",
    exempt: false,
    skipped: false,
  },
  {
    key: "euro:skipped",
    productName: "예시 제품",
    model: "EUR 모델",
    localPrice: "€899",
    fxText: "환율 자료 없음",
    shippingText: "€0 운임 가정",
    scenarioLabel: "",
    duty: "—",
    vat: "—",
    total: "—",
    exempt: false,
    skipped: true,
  },
];

const rules: ImportRule[] = [
  {
    id: "radio_personal",
    value: null,
    unit: null,
    grade: "verified",
    article: "전파법 제58조의3 · 전파법 시행령 제77조의7",
    effective: "2026-07-31",
    source_url: "https://www.law.go.kr/",
    text: "개인이 사용할 목적으로 반입하는 기자재 1대는 적합성평가 면제",
  },
];

describe("ImportTable", () => {
  it("예상 비용이라는 문구와 관세율 경우 표시를 보여 준다", () => {
    render(<ImportTable lines={lines} rules={rules} />);
    expect(screen.getByText("예상 비용입니다. 실제 세액은 통관 때 정해집니다.")).toBeInTheDocument();
    expect(screen.getByText("관세 0%로 분류될 때")).toBeInTheDocument();
    expect(screen.getByText("582,946원")).toBeInTheDocument();
  });

  it("환율이 없는 줄은 「환율 자료 없음」으로 보여 준다", () => {
    render(<ImportTable lines={lines} rules={rules} />);
    expect(screen.getByText("환율 자료 없음")).toBeInTheDocument();
  });

  it("계산에 쓴 규칙 목록을 조문과 함께 보여 준다", () => {
    render(<ImportTable lines={lines} rules={rules} />);
    expect(screen.getByText("전파법 제58조의3 · 전파법 시행령 제77조의7")).toBeInTheDocument();
    expect(screen.getByText("확인됨")).toBeInTheDocument();
  });
});
