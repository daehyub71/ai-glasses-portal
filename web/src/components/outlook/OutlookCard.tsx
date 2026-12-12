// 출시 예정 한 건. 표식(공식 발표 · 보도 · 루머), 국내 여부, 출처 링크 전부를 싣는다.
import { Badge, type BadgeTone, SourceNote } from "@/components/ui";
import { formatDate } from "@/lib/format";
import type { KrLaunch, Outlook, OutlookLabel, SourceKind } from "@/lib/types";

const LABEL: Record<OutlookLabel, { tone: BadgeTone; text: string }> = {
  official: { tone: "official", text: "공식 발표" },
  press: { tone: "report", text: "보도" },
  rumor: { tone: "rumor", text: "루머" },
};

const KR: Record<KrLaunch, string> = {
  yes: "국내 해당",
  unknown: "국내 출시 미정",
  no: "국내 출시 안 함",
};

const SOURCE_KIND: Record<SourceKind, string> = {
  official: "공식",
  press: "언론",
  blog: "블로그 · 단서",
};

export function OutlookCard({ item, compact = false }: { item: Outlook; compact?: boolean }) {
  const label = LABEL[item.label];
  return (
    <article className="flex min-w-0 flex-col gap-3 rounded-[22px] bg-surface p-5 shadow-[0_6px_24px_rgba(8,20,45,0.08)]">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={label.tone}>{label.text}</Badge>
        <Badge tone="plain">{KR[item.kr_launch]}</Badge>
      </div>
      <div className="flex flex-col gap-1">
        <h3 className="text-lg font-black leading-snug">{item.title}</h3>
        <span className="text-sm text-muted">{item.maker}</span>
      </div>
      <p className="text-[15px] font-bold">예상 시기 · {item.expected}</p>
      {!compact && <p className="text-[15px] leading-relaxed text-muted">{item.summary}</p>}
      {compact && item.sources.length > 0 && (
        <SourceNote url={item.sources[0]?.url ?? ""} checkedAt={formatDate(item.checked_at)} />
      )}
      {!compact && item.sources.length > 0 && (
        <ul className="flex flex-col gap-1.5 border-t border-line pt-3 text-sm">
          {item.sources.map((source) => (
            <li key={source.url} className="flex min-w-0 flex-wrap gap-x-2">
              <span className="font-bold text-muted">{SOURCE_KIND[source.kind]}</span>
              <a
                href={source.url}
                target="_blank"
                rel="noopener noreferrer"
                className="min-w-0 break-all border-b border-ink text-ink"
              >
                {source.note !== "" ? source.note : source.url}
              </a>
            </li>
          ))}
        </ul>
      )}
      {!compact && <span className="text-xs text-muted">확인 {formatDate(item.checked_at)}</span>}
    </article>
  );
}
