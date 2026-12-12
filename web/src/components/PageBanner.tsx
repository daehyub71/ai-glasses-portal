// 쪽 머리 사진 띠: 높이 400px, 위 · 아래 어두운 덧칠, 흰 글자. 사진은 AI 생성 — 표기 필수.
import Image from "next/image";
import type { ReactNode } from "react";

export interface PageBannerProps {
  /** 쪽 번호 (예: 「01」). */
  no: string;
  /** 쪽 이름 (작게). */
  label: string;
  /** 한 줄 소개 (작게). */
  lead: string;
  /** 큰 제목. */
  title: string;
  /** 제목 뒤에 붙는 강조 낱말 (사진 위 분홍). */
  accent?: string;
  /** 배경 사진 종류. */
  photo: "hero" | "store";
  /** 칩 줄 등 띠 아래 내용. */
  children?: ReactNode;
}

const PHOTO_SRC = { hero: "/img/hero-cool.jpg", store: "/img/store-cool.jpg" } as const;

export function PageBanner({ no, label, lead, title, accent, photo, children }: PageBannerProps) {
  return (
    <section className="relative flex h-[400px] flex-col justify-end overflow-hidden bg-ink text-white">
      <Image src={PHOTO_SRC[photo]} alt="" fill unoptimized priority sizes="100vw" className="object-cover" />
      <div
        aria-hidden="true"
        className="absolute inset-0"
        style={{
          background:
            "linear-gradient(180deg, rgba(8,20,45,0.60) 0%, rgba(8,20,45,0.25) 35%, rgba(8,20,45,0.85) 100%)",
        }}
      />
      <div className="relative flex flex-col gap-3 px-6 pb-10 sm:px-14">
        <p className="text-[15px] font-bold">
          <span className="text-photo-accent">{no}</span> — {label}
        </p>
        <p className="text-base">{lead}</p>
        <h1 className="text-5xl font-black leading-tight tracking-tight drop-shadow-[0_4px_24px_rgba(0,0,0,0.35)] sm:text-6xl">
          {title}
          {accent !== undefined && (
            <>
              {" "}
              <span className="text-photo-accent">{accent}</span>
            </>
          )}
        </h1>
        {children !== undefined && <div className="flex flex-wrap gap-2.5 pt-2">{children}</div>}
      </div>
      <span className="absolute bottom-3 right-6 text-xs opacity-70">AI 생성 사진</span>
    </section>
  );
}
