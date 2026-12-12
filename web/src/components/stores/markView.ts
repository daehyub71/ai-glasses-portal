// 표식 글자 · 색 조각. 목록 카드 · 지도 · 범례가 함께 쓴다.
import type { BadgeTone } from "@/components/ui";
import type { StoreMark } from "@/lib/storeFilter";

/** 표식 글자. */
export const MARK_LABEL: Record<StoreMark, string> = {
  trial_confirmed: "체험 확인됨",
  purchase_confirmed: "구매 확인됨",
  checking: "취급 확인 중",
};

/** 표식 배지 색 (ui.tsx Badge 톤). */
export const MARK_TONE: Record<StoreMark, BadgeTone> = {
  trial_confirmed: "ok",
  purchase_confirmed: "official",
  checking: "unknown",
};

/** 지도 점 색 (globals.css 의 accent · sub 과 같은 값). */
export const MARK_COLOR = {
  trial_confirmed: "#6a3df0",
  purchase_confirmed: "#ff4fa3",
  checking: "#ffffff",
} as const;
