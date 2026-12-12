// 종류별 대표 제품 비교표 (F25): 제품이 열, 항목이 줄. 좁은 화면은 같은 표를 가로로 민다. 서버 부품(상태 없음).
import Link from "next/link";
import type { ReactNode } from "react";

import { ProductPhoto } from "@/components/ProductPhoto";
import { formatDate } from "@/lib/format";
import type { CellState, SpecCell, TypeCompareColumn, TypeCompareTable } from "@/lib/typeCompare";
import type { ProductCategory } from "@/lib/types";

interface TypeCompareProps {
  table: TypeCompareTable;
  /** 매장 찾기 버튼을 보일 제품 id 목록. */
  storeProductIds: string[];
}

/** 유형별 색 묶음: 띠 · 열 바탕 · 아이콘 글자 · 칩 테두리 · 막대. */
interface Tone {
  band: string;
  solid: string;
  column: string;
  text: string;
  chip: string;
  bar: string;
}

const TONE: Record<ProductCategory, Tone> = {
  voice_camera: {
    band: "bg-accent text-white",
    solid: "bg-accent",
    column: "bg-[#f6f3ff]",
    text: "text-accent",
    chip: "border-accent",
    bar: "bg-accent",
  },
  display: {
    band: "bg-[#d6246f] text-white",
    solid: "bg-[#d6246f]",
    column: "bg-[#fff3f9]",
    text: "text-sub",
    chip: "border-sub",
    bar: "bg-sub",
  },
  reference_xr: {
    band: "bg-ink text-white",
    solid: "bg-ink",
    column: "bg-[#f4f7fb]",
    text: "text-ink",
    chip: "border-ink",
    bar: "bg-ink",
  },
};

/** 아이콘 모양 (24×24 선 그림, 선 굵기 2). 장식 이모지는 쓰지 않는다. */
const ICON_PATHS = {
  tag: (
    <>
      <path d="M3 12V4a1 1 0 0 1 1-1h8l9 9-9 9-9-9z" />
      <circle cx="7.5" cy="7.5" r="1.5" />
    </>
  ),
  speech: <path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.4A8 8 0 1 1 21 12z" />,
  speaker: (
    <>
      <path d="M4 9h4l5-4v14l-5-4H4z" />
      <path d="M16 8.5a5 5 0 0 1 0 7" />
      <path d="M18.5 6a8.5 8.5 0 0 1 0 12" />
    </>
  ),
  lens: (
    <>
      <rect x="3" y="7" width="18" height="10" rx="3" />
      <path d="M7 11h6M7 14h4" />
    </>
  ),
  camera: (
    <>
      <path d="M4 8h3l2-3h6l2 3h3v11H4z" />
      <circle cx="12" cy="13" r="3.5" />
    </>
  ),
  spark: <path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z" />,
  scale: (
    <>
      <path d="M12 3v3M5 8h14" />
      <path d="M7 8l-3 7a3 3 0 0 0 6 0z" />
      <path d="M17 8l-3 7a3 3 0 0 0 6 0z" />
    </>
  ),
  check: <path d="M5 12.5l4.5 4.5L19 7.5" />,
  cross: <path d="M6 6l12 12M18 6L6 18" />,
};

type IconName = keyof typeof ICON_PATHS;

/** 장식용 아이콘 (화면 읽기에서는 건너뛴다). */
function Icon({ name, size = 24, className = "" }: { name: IconName; size?: number; className?: string }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      width={size}
      height={size}
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={`shrink-0 ${className}`}
    >
      {ICON_PATHS[name]}
    </svg>
  );
}

/** 유형이 바뀌는 열의 왼쪽에 흰 굵은 틈을 줘서 묶음이 갈라져 보이게 한다. */
function boundaryClass(columns: TypeCompareColumn[], index: number): string {
  if (index === 0) return "";
  return columns[index - 1].product.category === columns[index].product.category ? "" : "border-l-4 border-white";
}

/** 막대 길이 비율(0~100). 값이나 기준이 없으면 null (막대를 그리지 않는다). */
function ratioOf(value: number | null, max: number | null): number | null {
  if (value === null || max === null || max <= 0) return null;
  return (value / max) * 100;
}

/** 값 막대: 열 색으로 채운다. 숫자가 글자로 이미 있어 화면 읽기에서는 건너뛴다. */
function Bar({ ratio, bar }: { ratio: number | null; bar: string }) {
  if (ratio === null) return null;
  return (
    <div aria-hidden="true" className="h-2 w-full overflow-hidden rounded-full bg-band">
      <div className={`h-full rounded-full ${bar}`} style={{ width: `${ratio}%` }} />
    </div>
  );
}

/** 있음 · 없음 · 확인 중 표식(원). 글자만인 칸(plain)은 표식이 없다. */
function StateMark({ state, solid }: { state: CellState; solid: string }) {
  if (state === "yes") {
    return (
      <span className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-white ${solid}`}>
        <Icon name="check" size={14} />
        <span className="sr-only">있음</span>
      </span>
    );
  }
  if (state === "no") {
    return (
      <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-ink/10 text-muted">
        <Icon name="cross" size={14} />
        <span className="sr-only">없음</span>
      </span>
    );
  }
  if (state === "unknown") {
    return (
      <span
        aria-hidden="true"
        className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full border-2 border-dashed border-muted text-xs font-bold text-muted"
      >
        ?
      </span>
    );
  }
  return null;
}

/** 사양 칸: 표식 + 큰 글자 + 줄 아래 작은 설명. */
function SpecView({ cell, solid }: { cell: SpecCell; solid: string }) {
  const muted = cell.state === "no" || cell.state === "unknown";
  const indent = cell.state === "plain" ? "" : "pl-8";
  return (
    <div className="flex flex-col gap-1 break-keep">
      <div className="flex items-center gap-2">
        <StateMark state={cell.state} solid={solid} />
        <span className={`text-[17px] font-extrabold ${muted ? "text-muted" : "text-ink"}`}>{cell.main}</span>
      </div>
      {cell.detail !== null && <span className={`text-[13px] text-muted ${indent}`}>{cell.detail}</span>}
    </div>
  );
}

/** 「 ~부터」 는 따로 떼어 작게 그린다. */
function splitFrom(text: string): { main: string; from: string | null } {
  return text.endsWith(" ~부터") ? { main: text.slice(0, -4), from: "~부터" } : { main: text, from: null };
}

/** 표식 자리: 높이를 고정해 네 열의 숫자 · 막대 줄이 같은 높이에 놓이게 한다. 표식이 없으면 빈 칸. */
function BadgeSlot({ children }: { children?: ReactNode }) {
  return <div className="flex h-6 items-center">{children}</div>;
}

const BADGE = "whitespace-nowrap rounded-full bg-ink px-2.5 py-0.5 text-xs font-bold text-white";

/** 가격 칸: 표식 슬롯 · 큰 숫자(+ 작은 「~부터」) · 막대 · 확인 날짜와 출처. */
function PriceView({ column, tone, maxPrice }: { column: TypeCompareColumn; tone: Tone; maxPrice: number | null }) {
  const { price, lowestPrice } = column;
  const parts = price === null ? null : splitFrom(price.text);
  return (
    <div className="flex flex-col gap-2">
      <BadgeSlot>{lowestPrice && price !== null && <span className={BADGE}>가장 낮은 가격</span>}</BadgeSlot>
      {parts === null ? (
        <div className="flex min-h-9 items-center">
          <span className="text-lg text-muted">가격 확인 중</span>
        </div>
      ) : (
        <div className="flex min-h-9 flex-wrap items-baseline gap-x-1">
          <span className="text-[20px] font-black leading-tight text-ink md:text-[28px]">{parts.main}</span>
          {parts.from !== null && <span className="text-base text-muted">{parts.from}</span>}
        </div>
      )}
      <Bar ratio={ratioOf(column.priceAmount, maxPrice)} bar={tone.bar} />
      {price !== null && (
        <span className="text-xs text-muted">
          확인 {formatDate(price.checkedAt)} ·{" "}
          <a href={price.sourceUrl} target="_blank" rel="noopener noreferrer" className="underline">
            출처
          </a>
        </span>
      )}
    </div>
  );
}

/** 정보 전달 칸: 유형 아이콘(스피커 또는 렌즈) + 큰 글자 + 설명. */
function DeliveryView({ column, tone }: { column: TypeCompareColumn; tone: Tone }) {
  const { delivery } = column;
  return (
    <div className="flex flex-col gap-1 break-keep">
      <div className="flex items-start gap-2">
        <Icon name={column.product.category === "display" ? "lens" : "speaker"} className={tone.text} />
        <span className="text-[18px] font-extrabold text-ink">{delivery.main}</span>
      </div>
      {delivery.detail !== null && <span className="pl-8 text-[13px] text-muted">{delivery.detail}</span>}
    </div>
  );
}

/** 무게 칸: 표식 슬롯 · 큰 숫자 · 막대. 값이 없으면 「확인 중」. */
function WeightView({ column, tone, maxWeight }: { column: TypeCompareColumn; tone: Tone; maxWeight: number | null }) {
  return (
    <div className="flex flex-col gap-2">
      <BadgeSlot>{column.lightest && column.weight !== null && <span className={BADGE}>가장 가벼움</span>}</BadgeSlot>
      {column.weight === null ? (
        <div className="flex min-h-9 items-center">
          <span className="text-lg text-muted">확인 중</span>
        </div>
      ) : (
        <div className="flex min-h-9 items-baseline">
          <span className="text-[20px] font-black leading-tight text-ink md:text-[28px]">{column.weight}g</span>
        </div>
      )}
      <Bar ratio={ratioOf(column.weight, maxWeight)} bar={tone.bar} />
    </div>
  );
}

/** 항목 줄: 왼쪽 항목 머리(row) + 열마다 칸. */
function ItemRow({
  label,
  icon,
  columns,
  cell,
}: {
  label: string;
  icon: IconName;
  columns: TypeCompareColumn[];
  cell: (column: TypeCompareColumn) => ReactNode;
}) {
  return (
    <tr className="border-t border-line/60">
      <th scope="row" className="sticky left-0 z-10 w-[76px] bg-white px-2 py-5 text-left align-top md:w-[136px] md:px-5">
        <div className="flex flex-col items-start gap-2 md:flex-row md:items-center md:gap-3">
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-band text-ink md:h-9 md:w-9">
            <Icon name={icon} size={18} />
          </span>
          <span className="whitespace-nowrap text-xs font-extrabold text-ink md:text-[15px]">{label}</span>
        </div>
      </th>
      {columns.map((column, index) => (
        <td
          key={column.product.id}
          className={`${TONE[column.product.category].column} ${boundaryClass(columns, index)} px-5 py-5 align-top`}
        >
          {cell(column)}
        </td>
      ))}
    </tr>
  );
}

/** 종류별 대표 제품 비교. */
export function TypeCompare({ table, storeProductIds }: TypeCompareProps) {
  const { columns, groups, maxPrice, maxWeight } = table;
  const caption = `종류별 대표 제품 비교 — ${groups.map((group) => `${group.title} ${group.span}종`).join(", ")}`;

  const bands = groups.map((group, groupIndex) => {
    const tone = TONE[group.category];
    return (
      <th
        key={`${group.category}-${groupIndex}`}
        scope="colgroup"
        colSpan={group.span}
        className={`${tone.band} ${groupIndex > 0 ? "border-l-4 border-white" : ""} snap-start px-5 py-4 text-left align-top`}
      >
        <div className="flex items-start gap-3">
          <Icon name={group.category === "display" ? "lens" : "speaker"} size={28} className="mt-0.5" />
          <div className="flex flex-col gap-1">
            <span className="text-[22px] font-black leading-tight">{group.title}</span>
            <span className="hidden text-sm font-normal md:block">{group.lead}</span>
          </div>
        </div>
      </th>
    );
  });

  return (
    <>
    <p className="mb-3 text-[13px] text-muted md:hidden">← 옆으로 밀어 네 제품을 비교 →</p>
    <div className="overflow-hidden rounded-[28px] bg-surface shadow-[0_10px_40px_rgba(8,20,45,0.10)]">
      <div className="overflow-x-auto snap-x snap-mandatory scroll-pl-[76px] md:scroll-pl-[136px]">
        <table
          style={{ minWidth: `${76 + 168 * columns.length}px` }}
          className="w-full table-fixed border-separate border-spacing-0 text-[15px]"
        >
          <caption className="sr-only">{caption}</caption>
          <colgroup>
            <col className="w-[76px] md:w-[136px]" />
            {columns.map((column) => (
              <col key={column.product.id} className="w-[168px] md:w-auto" />
            ))}
          </colgroup>
          <thead>
            <tr>
              <td className="sticky left-0 z-10 w-[76px] bg-white md:w-[136px]" />
              {bands}
            </tr>
            <tr>
              <td className="sticky left-0 z-10 bg-white" />
              {columns.map((column, index) => {
                const tone = TONE[column.product.category];
                return (
                  <th
                    key={column.product.id}
                    scope="col"
                    className={`${tone.column} ${boundaryClass(columns, index)} snap-start px-5 pb-5 pt-4 text-left align-top`}
                  >
                    <div className="flex flex-col gap-3 max-md:[&_figcaption]:truncate max-md:[&_figcaption]:text-[10px]">
                      <ProductPhoto product={column.product} tone="soft" />
                      <span className={`w-fit whitespace-nowrap rounded-full border-2 bg-white px-2.5 py-0.5 text-xs font-bold text-ink ${tone.chip}`}>
                        {column.categoryLabel}
                      </span>
                      <span className="break-keep text-xs text-muted">{column.product.maker}</span>
                      <Link
                        href={`/products/${column.product.id}/`}
                        className="break-keep text-xl font-black text-ink underline-offset-4 hover:underline"
                      >
                        {column.product.name_ko}
                      </Link>
                    </div>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            <ItemRow
              label="가격"
              icon="tag"
              columns={columns}
              cell={(column) => <PriceView column={column} tone={TONE[column.product.category]} maxPrice={maxPrice} />}
            />
            <ItemRow
              label="정보 전달"
              icon="speech"
              columns={columns}
              cell={(column) => <DeliveryView column={column} tone={TONE[column.product.category]} />}
            />
            <ItemRow
              label="렌즈 화면"
              icon="lens"
              columns={columns}
              cell={(column) => <SpecView cell={column.display} solid={TONE[column.product.category].solid} />}
            />
            <ItemRow
              label="카메라"
              icon="camera"
              columns={columns}
              cell={(column) => <SpecView cell={column.camera} solid={TONE[column.product.category].solid} />}
            />
            <ItemRow
              label="AI 비서"
              icon="spark"
              columns={columns}
              cell={(column) => <SpecView cell={column.assistant} solid={TONE[column.product.category].solid} />}
            />
            <ItemRow
              label="무게"
              icon="scale"
              columns={columns}
              cell={(column) => <WeightView column={column} tone={TONE[column.product.category]} maxWeight={maxWeight} />}
            />
            <tr className="border-t border-line/60">
              <td className="sticky left-0 z-10 bg-white" />
              {columns.map((column, index) => (
                <td
                  key={column.product.id}
                  className={`${TONE[column.product.category].column} ${boundaryClass(columns, index)} px-5 py-5 align-top`}
                >
                  <div className="flex flex-col gap-2">
                    <Link
                      href={`/products/${column.product.id}/`}
                      className="rounded-full bg-ink px-4 py-2 text-center text-sm font-bold text-white"
                    >
                      자세히 보기
                    </Link>
                    {storeProductIds.includes(column.product.id) && (
                      <Link
                        href={`/stores/?product=${column.product.id}`}
                        className="rounded-full border border-ink/25 bg-white px-4 py-2 text-center text-sm font-bold text-ink"
                      >
                        매장 찾기
                      </Link>
                    )}
                  </div>
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    </>
  );
}
