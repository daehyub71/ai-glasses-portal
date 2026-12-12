// 영상 카드: 미리보기(유튜브 서버에서 불러옴) · 길이 · 종류 · 제품 표식 · 제목 · 채널 · 올린 때. 누르면 유튜브 새 창.
import Image from "next/image";

import { Badge } from "@/components/ui";
import { formatDuration, VIDEO_KIND_LABEL } from "@/lib/videoFilter";
import type { Video } from "@/lib/types";

export function VideoCard({ video, names }: { video: Video; names: Readonly<Record<string, string>> }) {
  const duration = formatDuration(video.seconds);
  return (
    <a
      href={`https://www.youtube.com/watch?v=${video.id}`}
      target="_blank"
      rel="noopener noreferrer"
      className="flex min-w-0 flex-col overflow-hidden rounded-[22px] bg-surface shadow-[0_6px_24px_rgba(8,20,45,0.08)]"
    >
      <div className="relative aspect-video w-full bg-band">
        <Image
          src={`https://i.ytimg.com/vi/${video.id}/mqdefault.jpg`}
          alt={video.title}
          fill
          unoptimized
          sizes="(min-width: 640px) 33vw, 100vw"
          className="object-cover"
        />
        {duration !== null && (
          <span className="absolute bottom-2 right-2 rounded bg-ink/80 px-1.5 py-0.5 text-xs font-semibold text-white">
            {duration}
          </span>
        )}
      </div>
      <div className="flex flex-col gap-2 px-4 pb-4 pt-3">
        <div className="flex flex-wrap gap-1.5">
          <Badge tone="plain">{VIDEO_KIND_LABEL[video.kind]}</Badge>
          {video.product_ids.map((id) => (
            <Badge key={id} tone="plain">
              {names[id] ?? id}
            </Badge>
          ))}
        </div>
        <h3 className="text-[16px] font-bold leading-snug text-ink">{video.title}</h3>
        <p className="text-sm text-muted">
          {video.channel ?? "채널 미상"}
          {video.published_approx !== null && ` · ${video.published_approx}`}
        </p>
      </div>
    </a>
  );
}
