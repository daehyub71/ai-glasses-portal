"use client";

// 출시 예정 칩 필터. 넘어온 순서(시간순)를 지킨다.
import { useMemo, useState } from "react";

import { Chip } from "@/components/ui";
import { filterOutlook, type OutlookChip } from "@/lib/outlookView";
import type { Outlook } from "@/lib/types";

import { OutlookCard } from "./OutlookCard";

const CHIPS: { id: OutlookChip; text: string }[] = [
  { id: "all", text: "전체" },
  { id: "official", text: "공식 발표" },
  { id: "press", text: "보도" },
  { id: "rumor", text: "루머" },
  { id: "kr", text: "국내 출시 가능성" },
];

export function OutlookBrowser({ items }: { items: Outlook[] }) {
  const [chip, setChip] = useState<OutlookChip>("all");
  const shown = useMemo(() => filterOutlook(items, chip), [items, chip]);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap gap-2.5">
        {CHIPS.map((row) => (
          <Chip key={row.id} active={chip === row.id} onClick={() => setChip(row.id)}>
            {row.text}
          </Chip>
        ))}
      </div>
      {shown.length === 0 ? (
        <p className="text-muted">이 조건에 맞는 동향이 없습니다.</p>
      ) : (
        <div className="grid grid-cols-[repeat(auto-fill,minmax(280px,1fr))] gap-4">
          {shown.map((item) => (
            <OutlookCard key={item.id} item={item} />
          ))}
        </div>
      )}
    </div>
  );
}
