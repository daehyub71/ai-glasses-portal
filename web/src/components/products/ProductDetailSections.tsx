// 제품 상세 본문 절: 가격 표 · 사양 표 · 국내 기능 표 · 출처 · 영상 · 뉴스. 서버 컴포넌트로 그린다(상호작용 없음).
import { Badge, SectionTitle, SourceNote } from "@/components/ui";
import { formatDate, formatPrice } from "@/lib/format";
import { FEATURE_LABEL, SOURCE_KIND_LABEL, basisOf, publicPriceLines } from "@/lib/productView";
import type { FeatureKr, NewsItem, Product, ProductSpecs, SourceKind, SpecValue, Video } from "@/lib/types";

import type { ReactNode } from "react";

import { PriceBasisBadge } from "./ProductCard";

const SPEC_LABEL: Record<keyof ProductSpecs, string> = {
  weight_g: "무게",
  battery: "배터리",
  camera: "카메라",
  display: "렌즈 화면",
  assistant: "AI 비서",
  korean_support: "한국어",
  prescription: "도수 렌즈",
  companion: "연동 앱",
};

const SPEC_ORDER = Object.keys(SPEC_LABEL) as (keyof ProductSpecs)[];

function specDisplay(key: keyof ProductSpecs, spec: SpecValue): string {
  return key === "weight_g" ? `${spec.value}g` : String(spec.value);
}

/** 표를 가로로 넘길 수 있게 감싼다(360px 좁은 화면). */
function TableWrap({ children }: { children: ReactNode }) {
  return <div className="overflow-x-auto rounded-2xl bg-surface shadow-[0_6px_24px_rgba(8,20,45,0.08)]">{children}</div>;
}

const TH = "whitespace-nowrap px-4 py-3 text-left text-xs font-bold text-muted";
const TD = "border-t border-line px-4 py-3 align-top text-sm";

export function PriceTable({ product }: { product: Product }) {
  const lines = publicPriceLines(product);
  if (lines.length === 0) {
    return <p className="text-muted">확인된 가격이 없습니다.</p>;
  }
  return (
    <TableWrap>
      <table className="w-full min-w-[520px]">
        <thead>
          <tr>
            <th className={TH}>모델</th>
            <th className={TH}>정가</th>
            <th className={TH}>할인가</th>
            <th className={TH}>근거</th>
            <th className={TH}>확인</th>
          </tr>
        </thead>
        <tbody>
          {lines.map((price) => {
            const basis: SourceKind | null = basisOf(product, price.source_url);
            return (
              <tr key={`${price.model}-${price.list_price}`}>
                <td className={TD}>{price.model}</td>
                <td className={`${TD} font-mono`}>{formatPrice(price.list_price, price.currency)}</td>
                <td className={`${TD} font-mono font-bold`}>
                  {price.sale_price !== null ? formatPrice(price.sale_price, price.currency) : "—"}
                </td>
                <td className={TD}>
                  <span className="flex flex-wrap items-center gap-2">
                    <PriceBasisBadge basis={basis} />
                    <a href={price.source_url} target="_blank" rel="noopener noreferrer" className="border-b border-ink">
                      출처
                    </a>
                  </span>
                </td>
                <td className={`${TD} text-muted`}>{formatDate(price.checked_at)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </TableWrap>
  );
}

export function SpecTable({ specs }: { specs: ProductSpecs }) {
  return (
    <TableWrap>
      <table className="w-full min-w-[520px]">
        <thead>
          <tr>
            <th className={TH}>항목</th>
            <th className={TH}>값</th>
            <th className={TH}>출처</th>
          </tr>
        </thead>
        <tbody>
          {SPEC_ORDER.map((key) => {
            const spec = specs[key];
            return (
              <tr key={key}>
                <td className={`${TD} font-bold`}>{SPEC_LABEL[key]}</td>
                {spec ? (
                  <>
                    <td className={TD}>{specDisplay(key, spec)}</td>
                    <td className={TD}>
                      <SourceNote url={spec.source_url} checkedAt={formatDate(spec.checked_at)} label="출처" />
                    </td>
                  </>
                ) : (
                  <>
                    <td className={`${TD} text-muted`}>확인 중</td>
                    <td className={`${TD} text-muted`}>—</td>
                  </>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </TableWrap>
  );
}

const FEATURE_BADGE = {
  works: <Badge tone="ok" />,
  not: <Badge tone="no" />,
  checking: <Badge tone="unknown" />,
} as const;

export function FeatureTable({ rows }: { rows: FeatureKr[] }) {
  if (rows.length === 0) {
    return <p className="text-muted">확인된 자료가 없습니다.</p>;
  }
  return (
    <TableWrap>
      <table className="w-full min-w-[420px]">
        <thead>
          <tr>
            <th className={TH}>기능</th>
            <th className={TH}>국내</th>
            <th className={TH}>메모 · 출처</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.feature}>
              <td className={`${TD} font-bold`}>{FEATURE_LABEL[row.feature]}</td>
              <td className={TD}>{FEATURE_BADGE[row.status]}</td>
              <td className={TD}>
                <span className="flex flex-col gap-1">
                  <span>{row.note}</span>
                  {row.source_url !== null ? (
                    <SourceNote url={row.source_url} checkedAt={formatDate(row.checked_at)} />
                  ) : (
                    <span className="text-muted">출처 없음</span>
                  )}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableWrap>
  );
}

export function VideoList({ videos }: { videos: Video[] }) {
  if (videos.length === 0) return <p className="text-muted">모은 리뷰 영상이 없습니다.</p>;
  return (
    <ul className="flex flex-col gap-4">
      {videos.map((video) => (
        <li key={video.id} className="grid grid-cols-[150px_1fr] items-center gap-3.5">
          {/* 유튜브 미리보기 주소는 next/image 설정 없이 그린다(정적 내보내기). */}
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={`https://i.ytimg.com/vi/${video.id}/mqdefault.jpg`}
            alt=""
            loading="lazy"
            className="aspect-video w-full rounded-xl bg-band object-cover"
          />
          <div className="flex min-w-0 flex-col gap-1">
            <a
              href={`https://www.youtube.com/watch?v=${video.id}`}
              target="_blank"
              rel="noopener noreferrer"
              className="text-[15px] font-bold leading-snug"
            >
              {video.title}
            </a>
            <span className="text-sm text-muted">
              {video.channel_url !== null && video.channel !== null ? (
                <a href={video.channel_url} target="_blank" rel="noopener noreferrer" className="border-b border-muted">
                  {video.channel}
                </a>
              ) : (
                (video.channel ?? "채널 미상")
              )}
              {video.published_approx !== null ? ` · ${video.published_approx}` : ""}
            </span>
          </div>
        </li>
      ))}
    </ul>
  );
}

export function NewsList({ items }: { items: NewsItem[] }) {
  if (items.length === 0) return <p className="text-muted">모은 뉴스가 없습니다.</p>;
  return (
    <ul className="flex flex-col gap-4">
      {items.map((item) => (
        <li key={item.id} className="flex flex-col gap-1 border-b border-line pb-3">
          <a href={item.url} target="_blank" rel="noopener noreferrer" className="text-[16px] font-bold leading-snug">
            {item.title}
          </a>
          {item.summary !== null && <p className="text-sm">{item.summary}</p>}
          <span className="text-sm text-muted">
            {item.publisher} · {formatDate(item.published_at)}
          </span>
        </li>
      ))}
    </ul>
  );
}

export function SourceList({ product }: { product: Product }) {
  return (
    <ul className="flex flex-col gap-3">
      {product.sources.map((source) => (
        <li key={source.url} className="flex flex-wrap items-center gap-2 text-sm">
          <PriceBasisBadge basis={source.kind} />
          <a href={source.url} target="_blank" rel="noopener noreferrer" className="border-b border-ink break-all">
            {source.note || SOURCE_KIND_LABEL[source.kind]}
          </a>
        </li>
      ))}
    </ul>
  );
}

/** 절 제목 묶음: 제목 줄과 본문을 함께 쓰는 자리. */
export function DetailSection({
  no,
  label,
  title,
  children,
}: {
  no: string;
  label: string;
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="flex min-w-0 flex-col gap-4">
      <SectionTitle no={no} label={label} title={title} />
      {children}
    </section>
  );
}
