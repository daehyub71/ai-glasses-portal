"use client";
// 관심도 추이 선 그래프(SVG). 척도 · 선 경로 · 요약은 lib/trend.ts 가 맡고, 여기는 그리기와 켜고 끄기만 한다.
import { useState } from "react";

import { Chip, SourceNote } from "@/components/ui";
import { formatDate } from "@/lib/format";
import { rescale, summary, toPath } from "@/lib/trend";
import type { Trends, TrendSeries } from "@/lib/types";

const TOPIC_ID = "_topic";
/** 계열 색. 색만으로 구분하지 않도록 범례 칩에 이름을 함께 쓴다. */
const PALETTE = ["#6a3df0", "#ff4fa3", "#0b1b33", "#12a37a", "#f59e0b", "#0ea5e9", "#84cc16", "#be123c", "#64748b"];
// 화면 글자 크기를 맞추려고 viewBox 를 960 폭으로 잡는다(글자 12 = 화면에서 약 12px).
const VIEW_W = 960;
const VIEW_H = 360;
const TICK_FONT = 12;
const LINE_WIDTH = 2;
// 오른쪽 여백은 맨 오른쪽 달 눈금(「12월」)이 잘리지 않을 만큼 둔다.
const PAD = { left: 48, right: 56, top: 20, bottom: 56 };
const PLOT_W = VIEW_W - PAD.left - PAD.right;
const PLOT_H = VIEW_H - PAD.top - PAD.bottom;

/** 비율 소수 값을 화면 글자로: 0.1 미만은 「0.1 미만」. */
function formatRatio(value: number): string {
  return value < 0.1 ? "0.1 미만" : value.toFixed(1);
}

/** 기간 안의 모든 주(오름차순, 중복 없음). */
function allPeriods(series: readonly TrendSeries[]): string[] {
  const set = new Set<string>();
  for (const item of series) for (const point of item.points) set.add(point.period);
  return [...set].sort();
}

export function TrendChart({ trends }: { trends: Trends }) {
  const [compare, setCompare] = useState(false);
  const [hidden, setHidden] = useState<string[]>([]);

  const candidates = compare ? trends.series : trends.series.filter((item) => item.id !== TOPIC_ID);
  const visibleIds = candidates.filter((item) => !hidden.includes(item.id)).map((item) => item.id);
  const shown = compare ? trends.series.filter((item) => visibleIds.includes(item.id)) : rescale(trends.series, visibleIds);
  const periods = allPeriods(trends.series);
  const colorOf = (id: string) => PALETTE[trends.series.findIndex((item) => item.id === id) % PALETTE.length];
  const xOf = (index: number) => PAD.left + (periods.length > 1 ? (index * PLOT_W) / (periods.length - 1) : 0);
  const yOf = (ratio: number) => PAD.top + PLOT_H * (1 - ratio / 100);
  const lastIndex = periods.length - 1;

  const toggle = (id: string) =>
    setHidden((current) => (current.includes(id) ? current.filter((item) => item !== id) : [...current, id]));

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap gap-2.5">
        <Chip active={!compare} onClick={() => setCompare(false)}>
          제품끼리 보기
        </Chip>
        <Chip active={compare} onClick={() => setCompare(true)}>
          전체 검색량과 함께
        </Chip>
      </div>

      <div className="rounded-[22px] bg-surface p-4 shadow-[0_6px_24px_rgba(8,20,45,0.08)]">
        {shown.length === 0 ? (
          <p className="py-10 text-center text-muted">보이는 계열이 없습니다.</p>
        ) : (
          <svg
            viewBox={`0 0 ${VIEW_W} ${VIEW_H}`}
            role="img"
            aria-label="관심도 추이 선 그래프"
            className="h-auto w-full"
          >
            {[0, 50, 100].map((tick) => (
              <g key={tick}>
                <line x1={PAD.left} x2={VIEW_W - PAD.right} y1={yOf(tick)} y2={yOf(tick)} stroke="#b4cbe4" strokeWidth={1} />
                <text x={PAD.left - 8} y={yOf(tick) + 4} textAnchor="end" fontSize={TICK_FONT} fill="#4a5a73">
                  {tick}
                </text>
              </g>
            ))}
            {periods.map((period, index) => {
              const monthStart = index === 0 || period.slice(5, 7) !== periods[index - 1].slice(5, 7);
              if (!monthStart) return null;
              const month = Number(period.slice(5, 7));
              // 연도는 1월 눈금 아래에만 작게 쓴다.
              return (
                <text key={period} x={xOf(index)} y={VIEW_H - 30} fontSize={TICK_FONT} fill="#4a5a73" textAnchor="start">
                  {month}월
                  {month === 1 ? (
                    <tspan x={xOf(index)} dy={16} fontSize={11}>
                      {period.slice(0, 4)}
                    </tspan>
                  ) : null}
                </text>
              );
            })}
            <g transform={`translate(${PAD.left},${PAD.top})`}>
              {shown
                .filter((item) => item.sparse !== true)
                .map((item) => {
                  const color = colorOf(item.id);
                  const partial = trends.last_period_partial === true;
                  const endsNow = item.points.some((point) => periods[lastIndex] === point.period);
                  const solid = partial && endsNow ? item.points.slice(0, -1) : item.points;
                  const dashed = partial && endsNow ? item.points.slice(-2) : [];
                  return (
                    <g key={item.id}>
                      <path
                        d={toPath(solid, periods, PLOT_W, PLOT_H)}
                        fill="none"
                        stroke={color}
                        strokeWidth={LINE_WIDTH}
                        strokeLinejoin="round"
                      />
                      {dashed.length > 0 && (
                        <path
                          d={toPath(dashed, periods, PLOT_W, PLOT_H)}
                          fill="none"
                          stroke={color}
                          strokeWidth={LINE_WIDTH}
                          strokeDasharray="6 6"
                        />
                      )}
                    </g>
                  );
                })}
            </g>
          </svg>
        )}
        {trends.last_period_partial === true && (
          <p className="mt-2 text-sm text-muted">점선 구간: 마지막 주는 덜 찬 주라 값이 낮게 나올 수 있습니다.</p>
        )}
      </div>

      <div className="flex flex-wrap gap-2.5">
        {candidates.map((item) => {
          const dot = (
            <span
              aria-hidden="true"
              className="mr-2 inline-block h-3 w-3 shrink-0 rounded-full"
              style={{ backgroundColor: colorOf(item.id) }}
            />
          );
          // 자료 부족 계열은 그리지 않으므로 누를 수 없는 점선 칩으로 둔다.
          if (item.sparse === true) {
            return (
              <button
                key={item.id}
                type="button"
                disabled
                aria-pressed={false}
                className="inline-flex shrink-0 items-center whitespace-nowrap rounded-full border border-dashed border-muted bg-white px-4 py-2 text-[15px] font-bold text-ink"
              >
                {dot}
                {item.name}
                <span className="ml-2 text-sm font-normal text-muted">자료 부족</span>
              </button>
            );
          }
          const active = visibleIds.includes(item.id);
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => toggle(item.id)}
              aria-pressed={active}
              className={`inline-flex shrink-0 items-center whitespace-nowrap rounded-full bg-white px-4 py-2 text-[15px] font-bold text-ink ${
                active ? "border-2 border-ink" : "border border-line opacity-50"
              }`}
            >
              {dot}
              {item.name}
            </button>
          );
        })}
      </div>

      <p className="text-sm font-bold">
        {compare
          ? "전체 검색량의 최고점을 100으로 둔 상대 지수입니다. 실제 검색 횟수가 아닙니다."
          : "보이는 제품 가운데 최고점을 100으로 맞춘 상대 지수입니다. 실제 검색 횟수가 아닙니다."}
      </p>
      <SourceNote url={trends.source_url} checkedAt={trends.checked} label={trends.source} />

      <details className="rounded-2xl bg-surface p-4">
        <summary className="cursor-pointer font-bold">표로 보기</summary>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[420px] text-left text-sm">
            <thead>
              <tr className="border-b border-line">
                <th className="py-2 pr-3">계열</th>
                <th className="py-2 pr-3">최고점 주</th>
                <th className="py-2 pr-3">최고 값</th>
                <th className="py-2">최근 4주 평균</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((item) => {
                const stat = summary(item, { lastPartial: trends.last_period_partial === true });
                return (
                  <tr key={item.id} className="border-b border-line">
                    <td className="py-2 pr-3">{item.name}</td>
                    <td className="py-2 pr-3">{stat.peakPeriod === null ? "—" : formatDate(stat.peakPeriod)}</td>
                    <td className="py-2 pr-3">{stat.peakRatio === null ? "—" : formatRatio(stat.peakRatio)}</td>
                    <td className="py-2">{stat.recentAverage === null ? "—" : formatRatio(stat.recentAverage)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}
