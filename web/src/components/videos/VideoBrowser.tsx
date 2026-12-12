"use client";

// 영상 찾기 · 제품 · 종류 · 쇼츠 빼기 칩 · 24편씩 더 보기. 주소의 ?q= 를 시작 검색어로 쓴다(Suspense 안에서 렌더링).
import { useSearchParams } from "next/navigation";
import { useMemo, useState } from "react";

import { Chip } from "@/components/ui";
import { countProductIds } from "@/lib/newsFilter";
import { filterVideos, VIDEO_KIND_LABEL } from "@/lib/videoFilter";
import type { Video, VideoKind } from "@/lib/types";

import { VideoCard } from "./VideoCard";

const PAGE_SIZE = 24;
const KINDS = Object.keys(VIDEO_KIND_LABEL) as VideoKind[];

export function VideoBrowser({ videos, names }: { videos: Video[]; names: Record<string, string> }) {
  const params = useSearchParams();
  const [query, setQuery] = useState(() => params.get("q") ?? "");
  const [productId, setProductId] = useState<string | null>(null);
  const [kind, setKind] = useState<VideoKind | null>(null);
  const [hideShorts, setHideShorts] = useState(true);
  const [limit, setLimit] = useState(PAGE_SIZE);

  const productCounts = useMemo(() => countProductIds(videos), [videos]);
  const filtered = useMemo(
    () => filterVideos(videos, { productId, kind, hideShorts, query }),
    [videos, productId, kind, hideShorts, query],
  );
  const shown = filtered.slice(0, limit);
  const searchWord = query.trim() === "" ? "AI 안경" : query.trim();

  const resetPaging = () => setLimit(PAGE_SIZE);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex min-w-[240px] flex-1 flex-col gap-1.5 text-sm font-bold">
          영상 찾기 (제목 · 채널)
          <input
            type="search"
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              resetPaging();
            }}
            placeholder="예: 레이밴 메타 번역"
            className="rounded-full bg-surface px-5 py-3 text-base font-normal text-ink shadow-[0_2px_10px_rgba(8,20,45,0.12)]"
          />
        </label>
        <a
          href={`https://www.youtube.com/results?search_query=${encodeURIComponent(searchWord)}`}
          target="_blank"
          rel="noopener noreferrer"
          className="rounded-full border border-ink px-5 py-3 text-sm font-bold text-ink"
        >
          유튜브에서 직접 검색 ↗
        </a>
      </div>

      <div className="flex flex-wrap gap-2.5">
        <Chip active={productId === null} onClick={() => { setProductId(null); resetPaging(); }}>
          전체 제품
        </Chip>
        {productCounts.map(({ id, count }) => (
          <Chip key={id} active={productId === id} onClick={() => { setProductId(id); resetPaging(); }}>
            {names[id] ?? id} {count}
          </Chip>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-2.5">
        <Chip active={kind === null} onClick={() => { setKind(null); resetPaging(); }}>
          전체
        </Chip>
        {KINDS.map((row) => (
          <Chip key={row} active={kind === row} onClick={() => { setKind(row); resetPaging(); }}>
            {VIDEO_KIND_LABEL[row]}
          </Chip>
        ))}
        <Chip active={hideShorts} onClick={() => { setHideShorts((value) => !value); resetPaging(); }}>
          쇼츠 빼기 {hideShorts ? "켬" : "끔"}
        </Chip>
      </div>

      <p className="text-sm text-muted">
        모은 영상 {videos.length}편 · 조건에 맞는 {filtered.length}편
      </p>

      {shown.length === 0 ? (
        <p className="text-muted">조건에 맞는 영상이 없습니다.</p>
      ) : (
        <div className="grid grid-cols-[repeat(auto-fill,minmax(250px,1fr))] gap-4">
          {shown.map((video) => (
            <VideoCard key={video.id} video={video} names={names} />
          ))}
        </div>
      )}

      {shown.length < filtered.length && (
        <button
          type="button"
          onClick={() => setLimit((value) => value + PAGE_SIZE)}
          className="self-center rounded-full border border-ink px-6 py-3 font-bold text-ink"
        >
          더 보기
        </button>
      )}

      <p className="text-sm text-muted">영상은 유튜브에서 재생됩니다. 미리보기 그림은 유튜브 서버에서 불러옵니다.</p>
    </div>
  );
}
