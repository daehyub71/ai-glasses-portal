"use client";

// 질문 넷 카드 → 답이 다 모이면 추천 결과 최대 3개. 규칙은 lib/recommend.ts 에 고정돼 있고 AI 는 고르지 않는다.
import Link from "next/link";
import { useState } from "react";

import { buildCompareHref } from "@/lib/compare";
import { displayPrice } from "@/lib/productView";
import {
  type BudgetAnswer,
  type RecommendAnswers,
  recommend,
  type UseAnswer,
} from "@/lib/recommend";
import type { FeatureKr, ImportCost, Product } from "@/lib/types";
import { Card, Chip } from "@/components/ui";

interface Option<T> {
  value: T;
  label: string;
}

interface QuestionCardProps<T> {
  no: string;
  title: string;
  options: Option<T>[];
  value: T | undefined;
  onChange: (value: T) => void;
}

/** 질문 카드 한 장: 칩 선택. */
function QuestionCard<T>({ no, title, options, value, onChange }: QuestionCardProps<T>) {
  return (
    <Card className="gap-4 p-6">
      <span className="text-xs font-semibold text-accent">{no}</span>
      <h3 className="text-xl font-black">{title}</h3>
      <div className="flex flex-wrap gap-2">
        {options.map((option) => (
          <Chip key={option.label} active={value === option.value} onClick={() => onChange(option.value)}>
            {option.label}
          </Chip>
        ))}
      </div>
    </Card>
  );
}

type PartialAnswers = Partial<RecommendAnswers>;

interface RecommendViewProps {
  products: Product[];
  features: FeatureKr[];
  /** 직구 예상 비용 (원화 가격이 없는 제품의 예산 비교에 쓴다). */
  importCosts?: ImportCost[];
}

/** 추천 화면: 질문 넷 + 결과 카드. */
export function RecommendView({ products, features, importCosts = [] }: RecommendViewProps) {
  const [answers, setAnswers] = useState<PartialAnswers>({});
  const complete = isComplete(answers);

  const results = complete ? recommend(answers, products, features, importCosts) : [];
  const set = <K extends keyof RecommendAnswers>(key: K) => (value: RecommendAnswers[K]) =>
    setAnswers((current) => ({ ...current, [key]: value }));

  return (
    <div className="flex flex-col gap-8">
      <div className="grid gap-4 md:grid-cols-2">
        <QuestionCard<UseAnswer>
          no="Q1"
          title="주로 무엇에 쓰려고 하나요?"
          value={answers.use}
          onChange={set("use")}
          options={[
            { value: "capture", label: "사진 · 영상 찍기" },
            { value: "translate", label: "번역 · 정보를 눈앞에서 보기" },
            { value: "audio", label: "음악 · 통화 · 음성 비서" },
            { value: "fitness", label: "운동" },
          ]}
        />
        <QuestionCard<BudgetAnswer>
          no="Q2"
          title="예산은 어느 정도인가요?"
          value={answers.budget}
          onChange={set("budget")}
          options={[
            { value: "under_600k", label: "60만 원 이하" },
            { value: "under_1m", label: "100만 원 이하" },
            { value: "any", label: "상관없음" },
          ]}
        />
        <QuestionCard<boolean>
          no="Q3"
          title="지금 안경을 쓰나요?"
          value={answers.wearsGlasses}
          onChange={set("wearsGlasses")}
          options={[
            { value: true, label: "쓴다 (도수 렌즈 가능 여부가 중요)" },
            { value: false, label: "안 쓴다" },
          ]}
        />
        <QuestionCard<boolean>
          no="Q4"
          title="국내 정식 판매 제품만 볼까요?"
          value={answers.krOnly}
          onChange={set("krOnly")}
          options={[
            { value: true, label: "예" },
            { value: false, label: "직구도 괜찮다" },
          ]}
        />
      </div>

      {!complete && <p className="text-muted">질문 넷에 모두 답하면 맞는 제품이 아래에 나옵니다.</p>}

      {complete && results.length === 0 && (
        <p className="text-lg font-bold">
          조건에 맞는 제품이 없습니다. 예산이나 「국내 정식 판매만」 조건을 풀어 보세요.
        </p>
      )}

      {complete && results.length > 0 && (
        <section className="flex flex-col gap-4" aria-label="추천 결과">
          {results.map((item, index) => (
            <Card key={item.product.id} className="gap-3">
              <span className="text-xs font-semibold text-accent">추천 {index + 1}위</span>
              <h3 className="text-2xl font-black">{item.product.name_ko}</h3>
              <span className="text-sm text-muted">
                {item.product.maker} · {displayPrice(item.product)?.text ?? "가격 확인 중"}
              </span>
              <div className="grid gap-4 md:grid-cols-2">
                <div>
                  <h4 className="font-bold">왜 추천했나</h4>
                  {item.reasons.length > 0 ? (
                    <ul className="list-disc pl-5">
                      {item.reasons.map((reason) => (
                        <li key={reason}>{reason}</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-muted">자료로 확인된 맞는 조건이 없습니다.</p>
                  )}
                </div>
                <div>
                  <h4 className="font-bold">확인이 필요한 점</h4>
                  {item.cautions.length > 0 ? (
                    <ul className="list-disc pl-5">
                      {item.cautions.map((caution) => (
                        <li key={caution}>{caution}</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-muted">없음</p>
                  )}
                </div>
              </div>
              <Link href={`/products/${item.product.id}/`} className="font-bold text-ink underline underline-offset-4">
                상세 보기
              </Link>
            </Card>
          ))}
          {results.length >= 2 && (
            <Link
              href={buildCompareHref(results.map((item) => item.product.id))}
              className="self-start rounded-full bg-accent px-5 py-3 font-bold text-white"
            >
              {results.length === 3 ? "이 셋 비교하기" : `이 ${results.length}개 비교하기`}
            </Link>
          )}
        </section>
      )}

      <p className="text-sm text-muted">추천 규칙은 코드로 고정돼 있고 AI가 고르지 않습니다. 광고 · 제휴 없음.</p>
    </div>
  );
}

/** 질문 넷에 모두 답했는지. */
function isComplete(answers: PartialAnswers): answers is RecommendAnswers {
  return (
    answers.use !== undefined &&
    answers.budget !== undefined &&
    answers.wearsGlasses !== undefined &&
    answers.krOnly !== undefined
  );
}
