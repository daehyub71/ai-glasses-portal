// 출시 예정 (F3): 칩 필터 + 카드, 아래 표식 설명 카드 셋.
import { OutlookBrowser } from "@/components/outlook/OutlookBrowser";
import { PageBanner } from "@/components/PageBanner";
import { getOutlook } from "@/lib/data";
import { sortOutlook } from "@/lib/outlookView";

export default function Page() {
  const items = sortOutlook(getOutlook());
  return (
    <>
      <PageBanner
        no="06"
        label="출시 예정"
        lead="확인된 동향과 보도를 나눠 싣는다"
        title="앞으로 나올"
        accent="제품"
        photo="hero"
      />
      <div className="flex flex-col gap-10 px-6 py-12 sm:px-14">
        <OutlookBrowser items={items} />
        <div className="grid grid-cols-[repeat(auto-fit,minmax(260px,1fr))] gap-4">
          <div className="flex flex-col gap-2 rounded-[22px] bg-surface p-5 shadow-[0_6px_24px_rgba(8,20,45,0.08)]">
            <span className="w-fit rounded-full bg-photo-accent px-2.5 py-1 text-xs font-bold text-ink">공식 발표</span>
            <p className="text-sm text-muted">회사가 직접 밝힌 것. 보도자료 · 공식 페이지가 출처다.</p>
          </div>
          <div className="flex flex-col gap-2 rounded-[22px] bg-surface p-5 shadow-[0_6px_24px_rgba(8,20,45,0.08)]">
            <span className="w-fit rounded-full border border-ink px-2.5 py-1 text-xs font-bold text-ink">보도</span>
            <p className="text-sm text-muted">언론이 취재원을 밝히고 쓴 것. 회사 확인은 없다.</p>
          </div>
          <div className="flex flex-col gap-2 rounded-[22px] bg-surface p-5 shadow-[0_6px_24px_rgba(8,20,45,0.08)]">
            <span className="w-fit rounded-full border border-muted px-2.5 py-1 text-xs font-bold text-muted">루머</span>
            <p className="text-sm text-muted">전망 · 정리 글 · 「아마」 수준. 틀릴 수 있다.</p>
          </div>
        </div>
      </div>
    </>
  );
}
