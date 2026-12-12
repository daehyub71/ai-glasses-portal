"use client";

// 머리 메뉴: 로고 글자 + 일곱 메뉴. 현재 경로 메뉴는 아래 선으로 강조한다.
// 좁은 화면에서는 메뉴 줄을 가로로 넘겨 본다(줄바꿈하지 않는다).
import Link from "next/link";
import { usePathname } from "next/navigation";

import { NAV, SITE_NAME, isActivePath } from "@/lib/site";

export function SiteHeader() {
  const pathname = usePathname();
  return (
    <header className="bg-ink text-white">
      <div className="mx-auto flex max-w-[1440px] items-center gap-6 px-6 py-4 sm:px-14">
        <Link href="/" className="shrink-0 text-xl font-black">
          {SITE_NAME}
        </Link>
        <nav aria-label="주 메뉴" className="flex flex-1 items-center gap-5 overflow-x-auto whitespace-nowrap text-[15px] font-semibold">
          {NAV.map((item) => {
            const active = isActivePath(pathname, item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={`border-b-[3px] pb-0.5 ${active ? "border-photo-accent font-extrabold" : "border-transparent"}`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>
      </div>
    </header>
  );
}
