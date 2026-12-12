// 뉴스 한 줄: 제목(원문 새 창) · AI 한 줄 요약(있을 때만) · 매체 · 날짜 · 제품 표식.
import { Badge } from "@/components/ui";
import { formatDate } from "@/lib/format";
import type { NewsItem } from "@/lib/types";

export function NewsRow({
  item,
  names,
  big = false,
}: {
  item: NewsItem;
  names: Readonly<Record<string, string>>;
  big?: boolean;
}) {
  return (
    <article className="flex min-w-0 flex-col gap-2 border-b border-line py-5 last:border-b-0">
      <a
        href={item.url}
        target="_blank"
        rel="noopener noreferrer"
        className={`${big ? "text-2xl" : "text-lg"} font-black leading-snug tracking-tight text-ink`}
      >
        {item.title}
      </a>
      {item.summary !== null && (
        <p className="flex flex-wrap items-center gap-2 text-[15px] leading-relaxed text-muted">
          <Badge tone="plain">AI 요약</Badge>
          <span>{item.summary}</span>
        </p>
      )}
      <p className="text-sm text-muted">
        {item.publisher} · {formatDate(item.published_at)}
      </p>
      {item.product_ids.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {item.product_ids.map((id) => (
            <Badge key={id} tone="plain">
              {names[id] ?? id}
            </Badge>
          ))}
        </div>
      )}
    </article>
  );
}
