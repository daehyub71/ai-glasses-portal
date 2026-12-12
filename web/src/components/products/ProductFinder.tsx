"use client";

// 제품 목록 본문: 왼쪽 「조건으로 고르기」 + 오른쪽 카드 격자 + 아래 비교 띠.
import Link from "next/link";
import { useState, type ReactNode } from "react";

import { Card, Chip } from "@/components/ui";
import { FEATURE_LABEL, MAX_COMPARE, compareHref } from "@/lib/productView";
import {
  DEFAULT_FILTER,
  filterProducts,
  toggleFeature,
  toggleOne,
  type ProductFilter,
  type PriceBand,
  type SaleFilter,
  type YesNo,
} from "@/lib/productFilter";
import type { FeatureKey, FeatureKr, Product, ProductCategory } from "@/lib/types";

import { ProductCard } from "./ProductCard";
import { useCompareBasket } from "./useCompareBasket";

const SALE_OPTIONS: [SaleFilter, string][] = [
  ["kr", "국내 판매"],
  ["overseas", "해외 전용"],
  ["reference", "참고 · XR"],
];
const CATEGORY_OPTIONS: [ProductCategory, string][] = [
  ["voice_camera", "음성 · 카메라형"],
  ["display", "디스플레이형"],
];
const YES_NO_OPTIONS: [YesNo, string][] = [
  ["yes", "있음"],
  ["no", "없음"],
];
const PRICE_OPTIONS: [PriceBand, string][] = [
  ["under_500", "50만 원 이하"],
  ["500_800", "50만~80만 원"],
  ["over_800", "80만 원 이상"],
];
const FEATURE_KEYS = Object.keys(FEATURE_LABEL) as FeatureKey[];

export interface ProductFinderProps {
  products: Product[];
  features: FeatureKr[];
}

function Group({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div role="group" aria-label={label} className="flex flex-col gap-2.5">
      <span className="font-mono text-xs font-semibold text-muted">{label}</span>
      <div className="flex flex-wrap gap-2">{children}</div>
    </div>
  );
}

export function ProductFinder({ products, features }: ProductFinderProps) {
  const [filter, setFilter] = useState<ProductFilter>(DEFAULT_FILTER);
  const { basket, toggle } = useCompareBasket();

  const shown = filterProducts(products, features, filter);
  const krCount = products.filter((product) => product.status === "kr_released").length;
  const picked = basket.map((id) => products.find((product) => product.id === id)).filter((p): p is Product => p !== undefined);
  const full = picked.length >= MAX_COMPARE;

  const update = (patch: Partial<ProductFilter>) => setFilter((prev) => ({ ...prev, ...patch }));

  return (
    <div className="flex flex-col gap-8 px-6 py-10 pb-32 sm:px-14">
      <div className="flex flex-col gap-8 lg:flex-row lg:items-start">
        <Card className="lg:w-80 lg:shrink-0">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-black">조건으로 고르기</h2>
            <button
              type="button"
              onClick={() => setFilter(DEFAULT_FILTER)}
              className="text-sm font-bold text-accent underline"
            >
              조건 지우기
            </button>
          </div>
          <Group label="판매">
            {SALE_OPTIONS.map(([value, label]) => (
              <Chip key={value} active={filter.sale === value} onClick={() => update({ sale: value })}>
                {label}
              </Chip>
            ))}
          </Group>
          <Group label="유형">
            {CATEGORY_OPTIONS.map(([value, label]) => (
              <Chip
                key={value}
                active={filter.category === value}
                onClick={() => update({ category: toggleOne(filter.category, value) })}
              >
                {label}
              </Chip>
            ))}
          </Group>
          <Group label="카메라">
            {YES_NO_OPTIONS.map(([value, label]) => (
              <Chip key={value} active={filter.camera === value} onClick={() => update({ camera: toggleOne(filter.camera, value) })}>
                {label}
              </Chip>
            ))}
          </Group>
          <Group label="렌즈 화면">
            {YES_NO_OPTIONS.map(([value, label]) => (
              <Chip key={value} active={filter.lens === value} onClick={() => update({ lens: toggleOne(filter.lens, value) })}>
                {label}
              </Chip>
            ))}
          </Group>
          <Group label="국내 가격">
            {PRICE_OPTIONS.map(([value, label]) => (
              <Chip key={value} active={filter.priceBand === value} onClick={() => update({ priceBand: toggleOne(filter.priceBand, value) })}>
                {label}
              </Chip>
            ))}
          </Group>
          <Group label="무게 · 한국어">
            <Chip active={filter.lightWeight} onClick={() => update({ lightWeight: !filter.lightWeight })}>
              50g 이하
            </Chip>
            <Chip active={filter.koreanSupport} onClick={() => update({ koreanSupport: !filter.koreanSupport })}>
              한국어 지원
            </Chip>
          </Group>
          <Group label="도수 렌즈">
            <Chip active={filter.prescription} onClick={() => update({ prescription: !filter.prescription })}>
              가능
            </Chip>
            {filter.prescription && (
              <Chip
                active={filter.prescriptionUnknownOk}
                onClick={() => update({ prescriptionUnknownOk: !filter.prescriptionUnknownOk })}
              >
                확인 중 포함
              </Chip>
            )}
          </Group>
          <Group label="국내에서 되는 기능">
            {FEATURE_KEYS.map((key) => (
              <Chip
                key={key}
                active={filter.features.includes(key)}
                onClick={() => update({ features: toggleFeature(filter.features, key) })}
              >
                {FEATURE_LABEL[key]}
              </Chip>
            ))}
          </Group>
          <Link href="/recommend/" className="rounded-full bg-accent px-4 py-3 text-center font-bold text-white">
            질문으로 추천받기 →
          </Link>
        </Card>

        <div className="flex min-w-0 flex-1 flex-col gap-4">
          <p className="text-sm font-bold text-muted">
            국내 판매 {krCount}종 · 조건에 맞는 제품 {shown.length}종
          </p>
          {shown.length === 0 ? (
            <p className="text-muted">조건에 맞는 제품이 없습니다. 조건을 지워 보세요.</p>
          ) : (
            <div className="grid grid-cols-[repeat(auto-fill,minmax(230px,1fr))] gap-4">
              {shown.map((product) => (
                <ProductCard
                  key={product.id}
                  product={product}
                  checked={basket.includes(product.id)}
                  disabled={full}
                  onToggle={() => toggle(product.id)}
                />
              ))}
            </div>
          )}
          {full && <p className="text-sm text-muted">비교는 최대 {MAX_COMPARE}개까지 담을 수 있습니다.</p>}
        </div>
      </div>

      {picked.length > 0 && (
        <div className="fixed inset-x-0 bottom-0 z-50 flex flex-wrap items-center justify-between gap-3 bg-ink px-6 py-4 text-white sm:px-14">
          <span className="text-sm font-bold">
            비교에 담은 제품 {picked.length}개 — {picked.map((product) => product.name_ko).join(", ")}
          </span>
          <Link href={compareHref(basket)} className="rounded-full bg-sub px-4 py-2.5 font-bold text-ink">
            나란히 비교 →
          </Link>
        </div>
      )}
    </div>
  );
}
