"use client";
// 제보 목록을 브라우저에서 한 번 받는다. 실패 · 4초 시간 초과 · 404 면 조용히 빈 목록(N6) — 정적 매장 화면은 그대로 뜬다.
import { useEffect, useState } from "react";

import { parseReports, type Report } from "@/lib/reports";

/** 제보 목록을 기다리는 최대 시간(밀리초). */
export const REPORT_TIMEOUT_MS = 4000;

export function useReports(): Report[] {
  const [reports, setReports] = useState<Report[]>([]);

  useEffect(() => {
    if (typeof fetch !== "function") return;
    let cancelled = false;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), REPORT_TIMEOUT_MS);

    fetch("/api/reports", { signal: controller.signal })
      .then((res) => (res.ok ? res.json() : null))
      .then((json: unknown) => {
        if (!cancelled && json !== null) setReports(parseReports(json));
      })
      .catch(() => {
        // 실패는 조용히 넘어간다.
      })
      .finally(() => clearTimeout(timer));

    return () => {
      cancelled = true;
      clearTimeout(timer);
      controller.abort();
    };
  }, []);

  return reports;
}
