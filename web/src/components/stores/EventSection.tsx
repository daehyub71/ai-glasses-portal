"use client";
// 체험 행사 · 팝업 일정. 끝난 행사는 뺀다. 오늘 날짜는 브라우저에서 잰다.
import { useSyncExternalStore } from "react";

import { Card, SourceNote } from "@/components/ui";
import { productName } from "@/lib/format";
import { activeEvents } from "@/lib/storeFilter";
import type { EventItem, Product } from "@/lib/types";

/** 오늘을 YYYY-MM-DD (브라우저 지역 날짜). */
function todayIso(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

export interface EventSectionProps {
  events: EventItem[];
  products: Product[];
}

/** 진행 중 · 예정 행사 목록. 0건이면 빈 상태 문구. */
export function EventSection({ events, products }: EventSectionProps) {
  // 서버 · 첫 그림은 null(행사 없음 문구), 브라우저에서 오늘 날짜를 읽는다.
  const today = useSyncExternalStore(
    () => () => undefined,
    () => todayIso(),
    () => null,
  );

  const visible = today === null ? [] : activeEvents(events, today);

  if (visible.length === 0) {
    return <p className="rounded-[22px] bg-surface p-6 text-muted">지금 등록된 행사가 없습니다. 확인된 행사만 출처와 함께 싣습니다.</p>;
  }

  return (
    <div className="grid grid-cols-[repeat(auto-fit,minmax(min(280px,100%),1fr))] gap-4">
      {visible.map((event) => (
        <Card key={event.id}>
          <span className="font-mono text-xs text-muted">
            {event.starts.slice(0, 10)}
            {event.ends !== null ? ` ~ ${event.ends.slice(0, 10)}` : ""}
          </span>
          <h3 className="text-lg font-black">{event.title}</h3>
          <span className="text-sm text-muted">
            {event.place}
            {event.products.length > 0 &&
              ` · 써 볼 수 있는 제품: ${event.products.map((id) => productName(products, id)).join(", ")}`}
          </span>
          <SourceNote url={event.source_url} checkedAt={event.checked_at} label="출처" />
        </Card>
      ))}
    </div>
  );
}
