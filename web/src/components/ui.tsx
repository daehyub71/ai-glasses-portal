// 공용 작은 부품: 칩 · 카드 · 표식 · 출처 표기 · 제품 사진 자리 · 절 제목.
import Link from "next/link";
import type { ReactNode } from "react";

/** 알약 모양 선택 칩. href 가 있으면 링크, 없으면 버튼(onClick). */
export function Chip({
  active = false,
  onClick,
  href,
  children,
}: {
  active?: boolean;
  onClick?: () => void;
  href?: string;
  children: ReactNode;
}) {
  // 글자가 줄바꿈되거나 칩이 줄어들지 않게 한다(좁은 화면에서는 줄 전체를 가로로 넘긴다).
  const className = `inline-flex shrink-0 items-center whitespace-nowrap rounded-full px-4 py-2 text-[15px] font-bold shadow-[0_2px_10px_rgba(8,20,45,0.12)] ${
    active ? "bg-accent text-white" : "bg-surface text-ink"
  }`;
  if (href !== undefined) {
    return (
      <Link href={href} className={className}>
        {children}
      </Link>
    );
  }
  return (
    <button type="button" onClick={onClick} aria-pressed={active} className={className}>
      {children}
    </button>
  );
}

/** 둥근 흰 면. */
export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <div
      className={`flex min-w-0 flex-col gap-2.5 rounded-[22px] bg-surface p-[22px] shadow-[0_6px_24px_rgba(8,20,45,0.08)] ${className}`}
    >
      {children}
    </div>
  );
}

export type BadgeTone = "official" | "report" | "rumor" | "ok" | "no" | "unknown" | "plain";

const BADGE_STYLE: Record<BadgeTone, { className: string; label: string }> = {
  official: { className: "bg-photo-accent text-ink", label: "공식" },
  report: { className: "border border-ink text-ink", label: "제보 · 미확인" },
  rumor: { className: "border border-muted text-muted", label: "소문" },
  ok: { className: "bg-accent text-white", label: "됨" },
  no: { className: "bg-ink text-white", label: "안 됨" },
  unknown: { className: "border border-dashed border-muted text-muted", label: "확인 중" },
  plain: { className: "bg-band text-ink", label: "" },
};

/** 상태 표식. 글자를 주지 않으면 tone 의 기본 글자를 쓴다. */
export function Badge({ tone, children }: { tone: BadgeTone; children?: ReactNode }) {
  const style = BADGE_STYLE[tone];
  return (
    <span className={`inline-block whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-bold ${style.className}`}>
      {children ?? style.label}
    </span>
  );
}

/** 출처 링크(새 창) + 확인 날짜. 출처 없이 싣지 않는다. */
export function SourceNote({ url, checkedAt, label = "출처" }: { url: string; checkedAt: string; label?: string }) {
  return (
    <span className="text-sm text-muted">
      <a href={url} target="_blank" rel="noopener noreferrer" className="border-b border-ink text-ink">
        {label}
      </a>{" "}
      · 확인 {checkedAt}
    </span>
  );
}

/** 제품 사진 자리. 사진 주소 자료가 아직 없어 빈 자리와 공식 페이지 링크만 둔다. */
/** 절 제목: 작은 번호 · 이름 줄과 큰 제목. */
export function SectionTitle({ no, label, title }: { no: string; label: string; title: string }) {
  return (
    <div className="flex flex-col gap-3">
      <span className="text-xs font-semibold text-accent">
        {no} · {label}
      </span>
      <h2 className="text-[32px] font-black leading-[1.3] tracking-tight">{title}</h2>
    </div>
  );
}

// 사진 부품은 클라이언트 부품 파일로 옮겼다. 기존 import 경로를 깨지 않도록 다시 내보낸다.
export { ProductPhoto } from "./ProductPhoto";
