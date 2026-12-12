import { describe, expect, it } from "vitest";

import { distanceKm } from "./geo";

describe("distanceKm", () => {
  it("같은 점은 0km 다", () => {
    expect(distanceKm({ lat: 37.5, lng: 127 }, { lat: 37.5, lng: 127 })).toBeCloseTo(0, 6);
  });

  it("서울시청 ↔ 수원시청은 직선 약 34km 안팎이다", () => {
    const d = distanceKm({ lat: 37.5665, lng: 126.978 }, { lat: 37.2636, lng: 127.0286 });
    expect(d).toBeGreaterThan(30);
    expect(d).toBeLessThan(38);
  });

  it("거리는 방향과 상관없이 같다", () => {
    const a = { lat: 37.55, lng: 126.9 };
    const b = { lat: 37.4, lng: 127.1 };
    expect(distanceKm(a, b)).toBeCloseTo(distanceKm(b, a), 9);
  });
});
