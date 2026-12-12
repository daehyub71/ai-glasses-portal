import type { Metadata } from "next";
import { Noto_Sans_KR } from "next/font/google";
import type { ReactNode } from "react";

import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { SITE_NAME } from "@/lib/site";
import { getLastUpdated } from "@/lib/data";

import "./globals.css";

const notoSansKr = Noto_Sans_KR({
  weight: ["400", "500", "700", "900"],
  subsets: ["latin"],
  variable: "--font-noto-sans-kr",
  display: "swap",
});

export const metadata: Metadata = {
  title: SITE_NAME,
};

/** 루트 레이아웃: 한국어 문서 셸, 머리 메뉴 · 바닥글. 쪽 내용은 children 이 맡는다. */
export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ko" className={notoSansKr.variable}>
      <body className="font-sans">
        <SiteHeader />
        <main>{children}</main>
        <SiteFooter lastUpdated={getLastUpdated()} />
      </body>
    </html>
  );
}
