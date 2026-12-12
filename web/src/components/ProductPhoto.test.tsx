import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ProductPhoto } from "./ProductPhoto";

const IMAGE_URL = "https://kr.rokid.com/media/glasses.png";
const SOURCE_URL = "https://kr.rokid.com/rokid-ai-glasses";

describe("ProductPhoto", () => {
  it("공식 사진 주소가 있으면 이미지와 제조사 출처 링크를 그린다", () => {
    render(
      <ProductPhoto
        product={{
          name_ko: "로키드 글래스",
          official_url: "https://kr.rokid.com/shop",
          image: { url: IMAGE_URL, source_url: SOURCE_URL, checked_at: "2026-12-11" },
        }}
      />,
    );
    const img = screen.getByRole("img", { name: "로키드 글래스" });
    expect(img).toHaveAttribute("src", IMAGE_URL);
    expect(img).toHaveAttribute("loading", "lazy");
    expect(img).toHaveAttribute("referrerpolicy", "no-referrer");
    expect(screen.getByText(/사진: 제조사 제공/)).toBeInTheDocument();
    const link = screen.getByRole("link", { name: "출처 보기" });
    expect(link).toHaveAttribute("href", SOURCE_URL);
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
  });

  it("zoom 배율이 있으면 사진을 그만큼 키운다", () => {
    render(
      <ProductPhoto
        product={{
          name_ko: "로키드 글래스",
          official_url: null,
          image: { url: IMAGE_URL, source_url: SOURCE_URL, checked_at: "2026-12-11", zoom: 2.3 },
        }}
      />,
    );
    expect(screen.getByRole("img", { name: "로키드 글래스" })).toHaveStyle({ transform: "scale(2.3)" });
  });

  it("붙기 전에 이미 실패한 사진도 빈 자리로 바꾼다", () => {
    const complete = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, "complete");
    const natural = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, "naturalWidth");
    Object.defineProperty(HTMLImageElement.prototype, "complete", { configurable: true, get: () => true });
    Object.defineProperty(HTMLImageElement.prototype, "naturalWidth", { configurable: true, get: () => 0 });
    try {
      render(
        <ProductPhoto
          product={{
            name_ko: "로키드 글래스",
            official_url: "https://kr.rokid.com/shop",
            image: { url: IMAGE_URL, source_url: SOURCE_URL, checked_at: "2026-12-11" },
          }}
        />,
      );
      expect(screen.getByText("사진 준비 중")).toBeInTheDocument();
    } finally {
      if (complete) Object.defineProperty(HTMLImageElement.prototype, "complete", complete);
      if (natural) Object.defineProperty(HTMLImageElement.prototype, "naturalWidth", natural);
    }
  });

  it("사진 불러오기가 실패하면 빈 자리와 공식 페이지 링크로 바뀐다", () => {
    render(
      <ProductPhoto
        product={{
          name_ko: "로키드 글래스",
          official_url: "https://kr.rokid.com/shop",
          image: { url: IMAGE_URL, source_url: SOURCE_URL, checked_at: "2026-12-11" },
        }}
      />,
    );
    fireEvent.error(screen.getByRole("img", { name: "로키드 글래스" }));
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(screen.queryByText(/사진: 제조사 제공/)).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "공식 페이지에서 보기" })).toHaveAttribute(
      "href",
      "https://kr.rokid.com/shop",
    );
  });

  it("사진 주소가 null 이면 빈 자리와 공식 페이지 링크를 보여 준다", () => {
    render(
      <ProductPhoto
        product={{ name_ko: "로키드 글래스", official_url: "https://kr.rokid.com/shop", image: null }}
      />,
    );
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(screen.getByText("사진 준비 중")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "공식 페이지에서 보기" })).toBeInTheDocument();
  });

  it("tone soft 이면 사진 틀 바탕을 옅은 회청색으로 하고 사진을 곱하기 합성한다", () => {
    render(
      <ProductPhoto
        tone="soft"
        product={{
          name_ko: "로키드 글래스",
          official_url: null,
          image: { url: IMAGE_URL, source_url: SOURCE_URL, checked_at: "2026-12-11" },
        }}
      />,
    );
    const img = screen.getByRole("img", { name: "로키드 글래스" });
    expect(img).toHaveClass("mix-blend-multiply");
    expect(img.parentElement).toHaveClass("bg-[#f2f5f9]");
  });
});
