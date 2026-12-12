// 관심도 추이 순수 함수: 척도 맞추기 · 선 경로 · 요약. 화면 부품은 이 함수만 부른다.
import type { TrendPoint, TrendSeries } from "./types";

/** 소수 둘째 자리 반올림. */
function round2(value: number): number {
  return Math.round(value * 100) / 100;
}

/**
 * 고른 계열(ids)만 남기고, 그 가운데 최고점을 100으로 다시 맞춘다.
 * 최고점이 0 이면 값을 그대로 둔다. 원본 계열은 바꾸지 않는다.
 */
export function rescale(series: readonly TrendSeries[], ids: readonly string[]): TrendSeries[] {
  const chosen = series.filter((item) => ids.includes(item.id));
  const peak = Math.max(0, ...chosen.flatMap((item) => item.points.map((point) => point.ratio)));
  return chosen.map((item) => ({
    ...item,
    points: item.points.map((point) => ({
      period: point.period,
      ratio: peak === 0 ? point.ratio : round2((point.ratio / peak) * 100),
    })),
  }));
}

/**
 * 점 목록을 SVG path 문자열로 바꾼다. x 는 주(period) 순서 번호를 폭에 나눈 값, y 는 0~100 을 높이에 맞춘다.
 * 자료에 없는 주는 0 으로 채우지 않고 선을 끊는다(구간마다 M 으로 다시 시작).
 */
export function toPath(points: readonly TrendPoint[], periods: readonly string[], width: number, height: number): string {
  const step = periods.length > 1 ? width / (periods.length - 1) : 0;
  const parts: string[] = [];
  let previousIndex = -2;
  for (const point of points) {
    const index = periods.indexOf(point.period);
    if (index < 0) continue;
    const x = round2(index * step);
    const y = round2(height * (1 - point.ratio / 100));
    const command = index === previousIndex + 1 ? "L" : "M";
    parts.push(`${command} ${x} ${y}`);
    previousIndex = index;
  }
  return parts.join(" ");
}

/**
 * 계열 요약: 최고점 주 · 최고 값 · 마지막 네 점의 평균(점이 적으면 있는 점만).
 * lastPartial 이면 덜 찬 마지막 주를 평균에서 뺀다.
 */
export function summary(
  series: TrendSeries,
  options: { lastPartial?: boolean } = {},
): {
  peakPeriod: string | null;
  peakRatio: number | null;
  recentAverage: number | null;
} {
  if (series.points.length === 0) return { peakPeriod: null, peakRatio: null, recentAverage: null };
  let peak = series.points[0];
  for (const point of series.points) {
    if (point.ratio > peak.ratio) peak = point;
  }
  const usable = options.lastPartial === true ? series.points.slice(0, -1) : series.points;
  if (usable.length === 0) return { peakPeriod: peak.period, peakRatio: peak.ratio, recentAverage: null };
  const recent = usable.slice(-4);
  const average = recent.reduce((sum, point) => sum + point.ratio, 0) / recent.length;
  return { peakPeriod: peak.period, peakRatio: peak.ratio, recentAverage: round2(average) };
}
