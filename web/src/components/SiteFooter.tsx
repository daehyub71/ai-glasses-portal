// 바닥글: 출처 원칙 · 광고 없음 · 마지막 갱신 날짜. 날짜는 호출하는 쪽이 넘긴다.
import { formatDate } from "@/lib/format";

export function SiteFooter({ lastUpdated }: { lastUpdated: string }) {
  return (
    <footer className="mx-auto mt-12 flex max-w-[1440px] flex-wrap justify-between gap-2 border-t border-line px-6 py-4 text-xs leading-relaxed text-muted sm:px-14">
      <p>출처 · 확인 날짜 없이 싣지 않습니다</p>
      <p>광고 · 제휴 없음</p>
      <p>마지막 갱신 {formatDate(lastUpdated)}</p>
    </footer>
  );
}
