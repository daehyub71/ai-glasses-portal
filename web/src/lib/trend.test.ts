import { describe, expect, it } from "vitest";

import { rescale, summary, toPath } from "./trend";
import type { TrendSeries } from "./types";

const series: TrendSeries[] = [
  {
    id: "_topic",
    name: "AI 안경(전체)",
    keywords: ["AI 안경"],
    points: [
      { period: "2026-11-30", ratio: 10 },
      { period: "2026-12-07", ratio: 20 },
    ],
  },
  {
    id: "a",
    name: "A",
    keywords: ["a"],
    points: [
      { period: "2026-11-30", ratio: 4 },
      { period: "2026-12-07", ratio: 8 },
    ],
  },
  {
    id: "b",
    name: "B",
    keywords: ["b"],
    points: [
      { period: "2026-11-30", ratio: 1 },
      { period: "2026-12-07", ratio: 2 },
    ],
  },
];

describe("rescale", () => {
  it("보이는 계열의 최고점을 100으로 다시 맞춘다", () => {
    const out = rescale(series, ["a", "b"]);
    expect(out.map((s) => s.id)).toEqual(["a", "b"]);
    expect(out[0].points).toEqual([
      { period: "2026-11-30", ratio: 50 },
      { period: "2026-12-07", ratio: 100 },
    ]);
    expect(out[1].points[0].ratio).toBe(12.5);
    expect(out[1].points[1].ratio).toBe(25);
  });

  it("소수 둘째 자리까지 반올림한다", () => {
    const one = [{ id: "x", name: "x", keywords: [], points: [{ period: "p1", ratio: 1 }, { period: "p2", ratio: 3 }] }];
    expect(rescale(one, ["x"])[0].points[0].ratio).toBe(33.33);
  });

  it("모든 값이 0 이면 0 을 그대로 둔다", () => {
    const zero = [{ id: "z", name: "z", keywords: [], points: [{ period: "p1", ratio: 0 }] }];
    expect(rescale(zero, ["z"])[0].points[0].ratio).toBe(0);
  });

  it("원본 계열을 바꾸지 않는다", () => {
    rescale(series, ["a"]);
    expect(series[1].points[1].ratio).toBe(8);
  });
});

describe("toPath", () => {
  const periods = ["p0", "p1", "p2", "p3"];

  it("점을 M · L 로 잇고 y 는 0~100 을 높이에 맞춘다", () => {
    const path = toPath(
      [
        { period: "p0", ratio: 100 },
        { period: "p1", ratio: 0 },
      ],
      periods,
      300,
      100,
    );
    expect(path).toBe("M 0 0 L 100 100");
  });

  it("빠진 주가 있으면 선을 끊어 구간별로 그린다", () => {
    const path = toPath(
      [
        { period: "p0", ratio: 50 },
        { period: "p1", ratio: 50 },
        { period: "p3", ratio: 50 },
      ],
      periods,
      300,
      100,
    );
    expect(path).toBe("M 0 50 L 100 50 M 300 50");
  });

  it("점이 없으면 빈 문자열", () => {
    expect(toPath([], periods, 300, 100)).toBe("");
  });
});

describe("summary", () => {
  const points = [1, 2, 3, 4, 5, 6].map((value, i) => ({ period: `2026-01-0${i + 1}`, ratio: value }));

  it("최고점 주와 최근 4점의 평균을 낸다", () => {
    const out = summary({ id: "s", name: "s", keywords: [], points });
    expect(out.peakPeriod).toBe("2026-01-06");
    expect(out.peakRatio).toBe(6);
    expect(out.recentAverage).toBe(4.5);
  });

  it("점이 네 개보다 적으면 있는 점만 평균한다", () => {
    const out = summary({ id: "s", name: "s", keywords: [], points: points.slice(0, 2) });
    expect(out.recentAverage).toBe(1.5);
  });

  it("점이 없으면 모두 null", () => {
    const out = summary({ id: "s", name: "s", keywords: [], points: [] });
    expect(out).toEqual({ peakPeriod: null, peakRatio: null, recentAverage: null });
  });
});

describe("summary 마지막 주가 덜 찼을 때", () => {
  it("lastPartial 이면 평균에서 마지막 점을 뺀다", () => {
    const series = {
      id: "s",
      name: "s",
      keywords: [],
      points: [10, 20, 30, 40, 50].map((ratio, index) => ({ period: `2026-12-0${index + 1}`, ratio })),
    };
    expect(summary(series, { lastPartial: true }).recentAverage).toBe(25);
    expect(summary(series).recentAverage).toBe(35);
  });
});
