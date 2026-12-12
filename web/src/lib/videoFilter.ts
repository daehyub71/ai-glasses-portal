// 영상 칩 · 찾기 · 길이 표기 · 정렬 (순수 함수).
import type { Video, VideoKind } from "./types";

/** 종류 칩에 쓰는 글자. 자료의 kind 값과 1:1 이다. */
export const VIDEO_KIND_LABEL: Record<VideoKind, string> = {
  review: "리뷰",
  compare: "비교",
  unboxing: "개봉기",
  news: "뉴스 · 해설",
  short: "쇼츠",
  other: "기타",
};

/** 유튜브 영상 id 모양(11자, 영문 · 숫자 · _ · -). 모양이 다르면 링크와 미리보기가 깨지므로 싣지 않는다. */
export function isYoutubeId(id: string): boolean {
  return /^[A-Za-z0-9_-]{11}$/.test(id);
}

/** 제품 상세 리뷰 영상의 종류 순서: 리뷰 > 비교 > 개봉기 > 그 밖. */
const DETAIL_KIND_RANK: Record<VideoKind, number> = {
  review: 0,
  compare: 1,
  unboxing: 2,
  news: 3,
  other: 3,
  short: 4,
};

/** 영상 필터 상태. null 이면 그 조건은 전체. */
export interface VideoFilter {
  productId: string | null;
  kind: VideoKind | null;
  hideShorts: boolean;
  query: string;
}

/**
 * 올린 때(published_approx) 최신순. 날짜가 없는 영상은 뒤로, 같으면 자료 순서를 지킨다.
 */
export function sortVideos(videos: readonly Video[]): Video[] {
  return [...videos].sort((a, b) => {
    if (a.published_approx === b.published_approx) return 0;
    if (a.published_approx === null) return 1;
    if (b.published_approx === null) return -1;
    return a.published_approx < b.published_approx ? 1 : -1;
  });
}

/** 칩 · 쇼츠 빼기 · 찾기(제목 · 채널) 조건으로 거른다. 결과는 최신순. */
export function filterVideos(videos: readonly Video[], filter: VideoFilter): Video[] {
  const query = filter.query.trim().toLowerCase();
  return sortVideos(videos).filter((video) => {
    if (!isYoutubeId(video.id)) return false;
    if (filter.hideShorts && video.is_short) return false;
    if (filter.kind !== null && video.kind !== filter.kind) return false;
    if (filter.productId !== null && !video.product_ids.includes(filter.productId)) return false;
    if (query === "") return true;
    return video.title.toLowerCase().includes(query) || (video.channel ?? "").toLowerCase().includes(query);
  });
}

/**
 * 제품 상세 리뷰 영상: 쇼츠 · 잘못된 id 는 빼고, 종류 순서(리뷰 > 비교 > 개봉기 > 그 밖)로, 같은 종류는 자료 순서대로 count 편.
 */
export function productVideos(videos: readonly Video[], productId: string, count = 6): Video[] {
  return videos
    .filter((video) => video.product_ids.includes(productId) && !video.is_short && isYoutubeId(video.id))
    .map((video, index) => ({ video, index }))
    .sort((a, b) => DETAIL_KIND_RANK[a.video.kind] - DETAIL_KIND_RANK[b.video.kind] || a.index - b.index)
    .slice(0, count)
    .map((item) => item.video);
}

/** 길이 글자: 1시간 미만은 「m:ss」, 이상은 「h:mm:ss」. 값이 없으면 null (칸을 숨긴다). */
export function formatDuration(seconds: number | null): string | null {
  if (seconds === null) return null;
  const total = Math.floor(seconds);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = String(total % 60).padStart(2, "0");
  if (hours > 0) return `${hours}:${String(minutes).padStart(2, "0")}:${secs}`;
  return `${minutes}:${secs}`;
}
