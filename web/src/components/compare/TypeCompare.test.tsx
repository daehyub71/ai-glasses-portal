import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { makeProduct, krPrice, spec } from "@/components/products/fixtures";
import { typeCompareTable } from "@/lib/typeCompare";

import { TypeCompare } from "./TypeCompare";

const EMPTY = makeProduct({ id: "empty" }).specs;

const table = typeCompareTable(
  [
    makeProduct({
      id: "ray-ban-meta",
      name_ko: "레이밴 메타",
      maker: "메타",
      category: "voice_camera",
      specs: { ...EMPTY, assistant: spec("메타 AI"), camera: spec("1,200만 화소 (프레임 왼쪽)"), weight_g: spec(51.5) },
      prices: [krPrice(740000, 517500)],
    }),
    makeProduct({
      id: "rokid-glasses",
      name_ko: "로키드 글래스",
      maker: "로키드",
      category: "display",
      specs: { ...EMPTY, camera: spec("없음"), display: spec("단안 디스플레이"), weight_g: spec(36) },
      prices: [krPrice(650000)],
    }),
    makeProduct({
      id: "even-g2",
      name_ko: "이븐 G2",
      maker: "이븐",
      category: "display",
      specs: { ...EMPTY, display: spec("양안 Micro-LED") },
    }),
  ],
  ["ray-ban-meta", "rokid-glasses", "even-g2"],
);

/** 항목 머리(th scope=row)의 이름으로 그 줄(tr)을 찾는다. */
function rowOf(container: HTMLElement, label: string): HTMLTableRowElement {
  const head = Array.from(container.querySelectorAll('th[scope="row"]')).find((th) => th.textContent === label);
  if (head === undefined) throw new Error(`항목 없음: ${label}`);
  return head.closest("tr") as HTMLTableRowElement;
}

describe("TypeCompare", () => {
  it("유형 띠(colgroup) 두 개: 음성 · 카메라형, 화면형", () => {
    const { container } = render(<TypeCompare table={table} storeProductIds={[]} />);
    const bands = container.querySelectorAll('th[scope="colgroup"]');
    expect(bands).toHaveLength(2);
    expect(bands[0].textContent).toContain("음성 · 카메라형");
    expect(bands[0]).toHaveAttribute("colspan", "1");
    expect(bands[1]).toHaveAttribute("colspan", "2");
    expect(bands[1].textContent).toContain("화면형");
  });

  it("제품 머리(col)는 제품 수만큼이다", () => {
    const { container } = render(<TypeCompare table={table} storeProductIds={[]} />);
    expect(container.querySelectorAll('th[scope="col"]')).toHaveLength(3);
  });

  it("항목 머리(row)는 가격 · 정보 전달 · 렌즈 화면 · 카메라 · AI 비서 · 무게 여섯이다", () => {
    const { container } = render(<TypeCompare table={table} storeProductIds={[]} />);
    const labels = Array.from(container.querySelectorAll('th[scope="row"]')).map((th) => th.textContent);
    expect(labels).toEqual(["가격", "정보 전달", "렌즈 화면", "카메라", "AI 비서", "무게"]);
  });

  it("sr-only 표 제목에 유형별 종 수가 들어간다", () => {
    render(<TypeCompare table={table} storeProductIds={[]} />);
    expect(screen.getByRole("table", { name: /종류별 대표 제품 비교 — 음성 · 카메라형 1종, 화면형 2종/ })).toBeInTheDocument();
  });

  it("제품 이름은 제품 상세로 가는 링크다", () => {
    render(<TypeCompare table={table} storeProductIds={[]} />);
    const links = screen.getAllByRole("link", { name: "레이밴 메타" });
    // 테스트 환경은 next.config(trailingSlash)를 읽지 않아 끝 / 가 없을 수 있다. 둘 다 같은 제품 상세다.
    expect(links.some((link) => /^\/products\/ray-ban-meta\/?$/.test(link.getAttribute("href") ?? ""))).toBe(true);
  });

  it("가격이 없는 제품은 「가격 확인 중」으로 보인다", () => {
    render(<TypeCompare table={table} storeProductIds={[]} />);
    expect(screen.getByText("가격 확인 중")).toBeInTheDocument();
    expect(screen.getByText("517,500원")).toBeInTheDocument();
  });

  it("「가장 낮은 가격」 표식은 그 열의 가격 칸에만 있다", () => {
    const { container } = render(<TypeCompare table={table} storeProductIds={[]} />);
    const pills = screen.getAllByText("가장 낮은 가격");
    expect(pills).toHaveLength(1);
    const priceCells = rowOf(container, "가격").querySelectorAll("td");
    expect(priceCells[0]).toContainElement(pills[0]);
  });

  it("「가장 가벼움」 표식은 가장 가벼운 열의 무게 칸에만 있다", () => {
    const { container } = render(<TypeCompare table={table} storeProductIds={[]} />);
    const pills = screen.getAllByText("가장 가벼움");
    expect(pills).toHaveLength(1);
    const weightCells = rowOf(container, "무게").querySelectorAll("td");
    expect(weightCells[1]).toContainElement(pills[0]);
  });

  it("카메라 「없음」 제품은 sr-only 「없음」, 있는 제품은 「있음」", () => {
    const { container } = render(<TypeCompare table={table} storeProductIds={[]} />);
    const cameraCells = rowOf(container, "카메라").querySelectorAll("td");
    expect(within(cameraCells[0] as HTMLElement).getByText("있음", { selector: ".sr-only" })).toBeInTheDocument();
    expect(within(cameraCells[1] as HTMLElement).getByText("없음", { selector: ".sr-only" })).toBeInTheDocument();
  });

  it("「매장 찾기」 는 storeProductIds 에 있는 제품에만 나온다", () => {
    render(<TypeCompare table={table} storeProductIds={["ray-ban-meta"]} />);
    const stores = screen.getAllByRole("link", { name: "매장 찾기" });
    expect(stores).toHaveLength(1);
    // 테스트 환경은 trailingSlash 를 읽지 않아 / 가 빠질 수 있다.
    expect(stores[0].getAttribute("href")).toMatch(/^\/stores\/?\?product=ray-ban-meta$/);
  });

  it("항목 이름은 줄바꿈하지 않고, 머리 열 너비는 colgroup 첫 열로 고정한다", () => {
    const { container } = render(<TypeCompare table={table} storeProductIds={[]} />);
    const label = rowOf(container, "정보 전달").querySelector("th span:last-child");
    expect(label).toHaveClass("whitespace-nowrap");
    const cols = container.querySelectorAll("colgroup col");
    expect(cols).toHaveLength(4);
    expect(cols[0]).toHaveClass("md:w-[136px]");
  });

  it("「 ~부터」 는 숫자와 떼어 따로 그린다", () => {
    const multi = typeCompareTable(
      [makeProduct({ id: "a", prices: [krPrice(740000, 517500), krPrice(650000)] })],
      ["a"],
    );
    render(<TypeCompare table={multi} storeProductIds={[]} />);
    expect(screen.getByText("517,500원")).toBeInTheDocument();
    expect(screen.getByText("~부터")).toBeInTheDocument();
  });

  it("좁은 화면 안내 문구는 흰 판 바깥에 있다", () => {
    const { container } = render(<TypeCompare table={table} storeProductIds={[]} />);
    const hint = screen.getByText("← 옆으로 밀어 네 제품을 비교 →");
    expect(container.querySelector(".rounded-\\[28px\\]")?.contains(hint)).toBe(false);
  });
});
