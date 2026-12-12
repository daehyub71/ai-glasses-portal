"use client";

// 제품 사진 부품: 제조사 서버의 공식 사진 주소를 불러온다(사진은 저장하지 않는다 — DS4).
// 주소가 없거나 불러오기에 실패하면 빈 자리 + 공식 페이지 링크를 보여 준다.
import { useState } from "react";

import type { Product } from "@/lib/types";

type ProductPhotoProps = {
  product: Pick<Product, "name_ko" | "official_url" | "image">;
  /** 사진 틀 바탕. plain 은 흰 바탕(기본), soft 는 옅은 회청색 바탕에 사진을 곱하기로 합성해 여러 사진의 바탕을 맞춘다. */
  tone?: "plain" | "soft";
};

/** 사진이 없을 때의 빈 자리: 「사진 준비 중」 과 공식 페이지 링크. */
function EmptyPhoto({ officialUrl }: { officialUrl: string | null }) {
  return (
    <div className="flex aspect-[4/3] w-full flex-col items-center justify-center gap-2 rounded-2xl bg-band text-sm text-muted">
      <span>사진 준비 중</span>
      {officialUrl !== null && (
        <a
          href={officialUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="border-b border-ink font-bold text-ink"
        >
          공식 페이지에서 보기
        </a>
      )}
    </div>
  );
}

/** 제품 사진. 불러오기에 실패한 주소는 기억해 두고 빈 자리로 바꾼다. */
export function ProductPhoto({ product, tone = "plain" }: ProductPhotoProps) {
  // 실패한 주소를 저장한다. 다른 제품으로 바뀌면 주소가 달라져 자동으로 다시 시도한다.
  const [failedUrl, setFailedUrl] = useState<string | null>(null);
  const image = product.image;

  if (image === null || failedUrl === image.url) {
    return <EmptyPhoto officialUrl={product.official_url} />;
  }

  return (
    <figure className="flex w-full flex-col gap-1.5">
      <div
        className={`flex aspect-[4/3] w-full items-center justify-center overflow-hidden rounded-2xl ${
          tone === "soft" ? "bg-[#f2f5f9]" : "bg-white"
        }`}
      >
        {/* next/image 는 외부 주소마다 허용 목록과 서버 최적화가 필요해 쓰지 않는다. 정적 내보내기에서 */}
        {/* 제조사 주소를 그대로 불러오고, 실패하면 onError 로 빈 자리에 바꾼다. (no-img-element 경고만 끈다) */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={image.url}
          alt={product.name_ko}
          loading="lazy"
          decoding="async"
          referrerPolicy="no-referrer"
          onError={() => setFailedUrl(image.url)}
          // 화면이 준비(hydration)되기 전에 불러오기가 이미 실패했으면 onError 가 불리지 않는다 — 붙는 순간 한 번 확인한다.
          ref={(el) => {
            if (el !== null && el.complete && el.naturalWidth === 0) setFailedUrl(image.url);
          }}
          className={`h-full w-full object-contain ${tone === "soft" ? "mix-blend-multiply" : ""}`}
          // 여백이 큰 카탈로그 사진은 자료의 zoom 배율만큼 키워 다른 제품 사진과 크기를 맞춘다.
          style={image.zoom !== undefined ? { transform: `scale(${image.zoom})` } : undefined}
        />
      </div>
      <figcaption className="text-[11px] text-muted">
        사진: 제조사 제공 ·{" "}
        <a
          href={image.source_url}
          target="_blank"
          rel="noopener noreferrer"
          className="underline"
        >
          출처 보기
        </a>
      </figcaption>
    </figure>
  );
}
