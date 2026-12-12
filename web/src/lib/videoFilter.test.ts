import { describe, expect, it } from "vitest";

import { filterVideos, formatDuration, isYoutubeId, productVideos, sortVideos, type VideoFilter } from "./videoFilter";
import type { Video } from "./types";

function video(partial: Partial<Video> & Pick<Video, "id">): Video {
  return {
    title: "영상",
    channel: "채널",
    channel_url: null,
    published_approx: "2026-12-01",
    seconds: 300,
    kind: "review",
    is_short: false,
    lang: "ko",
    product_ids: [],
    found_at: "2026-12-11",
    queries: [],
    ...partial,
  };
}

const ALL: VideoFilter = { productId: null, kind: null, hideShorts: false, query: "" };

describe("formatDuration", () => {
  it("1시간 미만은 m:ss 로 쓴다", () => {
    expect(formatDuration(754)).toBe("12:34");
    expect(formatDuration(65)).toBe("1:05");
  });

  it("1시간 이상은 h:mm:ss 로 쓴다", () => {
    expect(formatDuration(3725)).toBe("1:02:05");
  });

  it("값이 없으면 null 이다", () => {
    expect(formatDuration(null)).toBeNull();
  });
});

describe("sortVideos", () => {
  it("올린 때가 최신인 것이 앞에 오고, 날짜 없는 영상은 뒤로 간다", () => {
    const rows = sortVideos([
      video({ id: "old", published_approx: "2026-01-01" }),
      video({ id: "none", published_approx: null }),
      video({ id: "new", published_approx: "2026-12-01" }),
    ]);
    expect(rows.map((row) => row.id)).toEqual(["new", "old", "none"]);
  });
});

describe("filterVideos", () => {
  const rows = [
    video({ id: "rrrrrrrrrrr", kind: "review", product_ids: ["ray-ban-meta"], title: "레이밴 리뷰" }),
    video({ id: "sssssssssss", kind: "short", is_short: true, product_ids: ["ray-ban-meta"], title: "쇼츠" }),
    video({ id: "ccccccccccc", kind: "compare", product_ids: ["even-g2"], channel: "Gadget Lab" }),
  ];

  it("쇼츠 빼기를 켜면 쇼츠를 뺀다", () => {
    expect(filterVideos(rows, { ...ALL, hideShorts: true }).map((row) => row.id)).toEqual(["rrrrrrrrrrr", "ccccccccccc"]);
  });

  it("종류와 제품 조건은 함께 맞아야 한다", () => {
    expect(filterVideos(rows, { ...ALL, kind: "compare" }).map((row) => row.id)).toEqual(["ccccccccccc"]);
    expect(filterVideos(rows, { ...ALL, productId: "ray-ban-meta" }).map((row) => row.id)).toEqual(["rrrrrrrrrrr", "sssssssssss"]);
  });

  it("찾기 칸은 제목과 채널을 대소문자 구분 없이 본다", () => {
    expect(filterVideos(rows, { ...ALL, query: "gadget" }).map((row) => row.id)).toEqual(["ccccccccccc"]);
    expect(filterVideos(rows, { ...ALL, query: "레이밴" }).map((row) => row.id)).toEqual(["rrrrrrrrrrr"]);
  });
});

describe("isYoutubeId", () => {
  it("11자 영문 · 숫자 · _ - 만 통과한다", () => {
    expect(isYoutubeId("dQw4w9WgXcQ")).toBe(true);
    expect(isYoutubeId("abc")).toBe(false);
    expect(isYoutubeId("dQw4w9WgXc!")).toBe(false);
    expect(isYoutubeId("dQw4w9WgXcQQ")).toBe(false);
  });
});

describe("영상 목록에서 잘못된 id 빼기", () => {
  it("filterVideos 는 유튜브 id 가 아닌 영상을 뺀다", () => {
    const list = [video({ id: "bad" }), video({ id: "dQw4w9WgXcQ" })];
    expect(filterVideos(list, ALL).map((item) => item.id)).toEqual(["dQw4w9WgXcQ"]);
  });
});

describe("productVideos (제품 상세 리뷰 영상)", () => {
  it("쇼츠는 빼고 리뷰 > 비교 > 개봉기 > 그 밖 순, 같은 종류는 자료 순서", () => {
    const list = [
      video({ id: "aaaaaaaaaaa", kind: "other", product_ids: ["p"] }),
      video({ id: "bbbbbbbbbbb", kind: "unboxing", product_ids: ["p"] }),
      video({ id: "ccccccccccc", kind: "compare", product_ids: ["p"] }),
      video({ id: "ddddddddddd", kind: "review", product_ids: ["p"] }),
      video({ id: "eeeeeeeeeee", kind: "review", product_ids: ["p"] }),
      video({ id: "fffffffffff", kind: "review", is_short: true, product_ids: ["p"] }),
    ];
    expect(productVideos(list, "p").map((item) => item.id)).toEqual([
      "ddddddddddd",
      "eeeeeeeeeee",
      "ccccccccccc",
      "bbbbbbbbbbb",
      "aaaaaaaaaaa",
    ]);
  });

  it("6편까지만, 다른 제품 영상과 잘못된 id 는 뺀다", () => {
    const many = Array.from({ length: 8 }, (_, index) =>
      video({ id: `review${String(index).padStart(5, "0")}`.slice(0, 11), kind: "review", product_ids: ["p"] }),
    );
    const list = [...many, video({ id: "zzzzzzzzzzz", product_ids: ["other"] }), video({ id: "bad", product_ids: ["p"] })];
    expect(productVideos(list, "p")).toHaveLength(6);
    expect(productVideos(list, "p").some((item) => item.id === "bad")).toBe(false);
  });
});
