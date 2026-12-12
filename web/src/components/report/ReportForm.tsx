"use client";
// 매장 제보 폼. 값은 어디에도 저장하지 않는다(localStorage 금지). 보내기 전에 validateDraft 로 칸마다 안내하고,
// 서버 응답의 오류 code 도 칸 또는 화면 한 줄로 보여 준다. Turnstile 은 사이트 키가 있을 때만 그린다.
import dynamic from "next/dynamic";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import Script from "next/script";
import { useCallback, useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";

import { Chip } from "@/components/ui";
import { cleanText } from "@/lib/reportRules";
import {
  ACTIONS,
  ACTION_LABEL,
  charLength,
  errorMessage,
  isInCapitalArea,
  kstToday,
  roundPin,
  validateDraft,
  type ReportAction,
  type ReportDraft,
  type ReportErrors,
  type ReportField,
  type ReportInput,
  type ReportPin,
} from "@/lib/reports";

const ReportPinMap = dynamic(() => import("./ReportPinMap"), {
  ssr: false,
  loading: () => <div className="h-[280px] w-full rounded-[22px] bg-band md:h-[320px]" />,
});

const TURNSTILE_SRC = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
/** 위젯이 이 시간 안에 뜨지 않으면 불러오기 실패로 본다. */
const TURNSTILE_WAIT_MS = 10_000;
const TURNSTILE_FAILED_TEXT = "자동 입력 방지 확인을 불러오지 못했습니다. 광고 차단을 끄거나 잠시 뒤 다시 시도해 주세요.";
const PRODUCT_MAX = 3;
const MEMO_MAX = 1000;
const FIELD_NAMES: readonly string[] = [
  "store_name",
  "address",
  "product_ids",
  "action",
  "visited_on",
  "memo",
  "pin",
  "store_id",
];

/** 칸 아래 오류 한 줄. */
function FieldError({ message }: { message?: string }) {
  if (!message) return null;
  return (
    <span role="alert" className="text-sm font-bold text-accent">
      {message}
    </span>
  );
}

/** 입력 칸 한 개 묶음: 이름 · 입력 · 오류. */
function Field({ label, children, error, hint }: { label: string; children: ReactNode; error?: string; hint?: string }) {
  return (
    <div className="flex flex-col gap-2">
      <span className="text-[15px] font-semibold">{label}</span>
      {children}
      {hint !== undefined && <span className="text-sm text-muted">{hint}</span>}
      <FieldError message={error} />
    </div>
  );
}

const INPUT_CLASS = "rounded-xl bg-surface px-3 py-2.5 text-[15px] shadow-[0_2px_10px_rgba(8,20,45,0.08)]";

export interface ReportProductOption {
  id: string;
  name_ko: string;
}

export interface ReportStoreOption {
  id: string;
  name: string;
  address_road: string;
}

export interface ReportFormProps {
  products: readonly ReportProductOption[];
  /** 「정보가 달라요」 링크(?store=id)로 들어올 때 이름 · 주소를 채울 매장 목록. */
  stores: readonly ReportStoreOption[];
}

interface TurnstileApi {
  render: (
    el: HTMLElement,
    opts: {
      sitekey: string;
      callback: (token: string) => void;
      "expired-callback": () => void;
      "error-callback": () => void;
    },
  ) => string;
  reset: (widgetId?: string) => void;
}

declare global {
  interface Window {
    turnstile?: TurnstileApi;
  }
}

/** 매장 제보 폼 본체. `useSearchParams` 를 쓰므로 쪽에서 Suspense 로 감싼다. */
export function ReportForm({ products, stores }: ReportFormProps) {
  // 사이트 키는 빌드 때 들어간다. 없으면 폼 대신 준비 중 문구.
  const siteKey = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY ?? "";
  const storeParam = useSearchParams().get("store");
  const linked = storeParam === null ? undefined : stores.find((s) => s.id === storeParam);

  const [storeName, setStoreName] = useState(linked?.name ?? "");
  const [address, setAddress] = useState(linked?.address_road ?? "");
  // 매장 id 는 채운 이름 · 주소 그대로일 때만 보낸다(고치면 새 제보로 본다).
  const storeId =
    linked !== undefined && cleanText(storeName) === linked.name && cleanText(address) === linked.address_road
      ? linked.id
      : undefined;
  const [productIds, setProductIds] = useState<string[]>([]);
  const [action, setAction] = useState<ReportAction | null>(null);
  const [visitedOn, setVisitedOn] = useState("");
  const [memo, setMemo] = useState("");
  const [pin, setPin] = useState<ReportPin | null>(null);
  const [pinNote, setPinNote] = useState<string | null>(null);
  // 다녀온 날 최대값(오늘, KST). 검사는 보낼 때 다시 잰다.
  const [maxDate] = useState(() => kstToday());
  const [token, setToken] = useState<string | null>(null);
  const [errors, setErrors] = useState<ReportErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [done, setDone] = useState<"pending" | "unverified" | null>(null);
  // 자동 입력 방지 위젯 불러오기 실패 여부 · 다시 불러오기 횟수(스크립트를 새로 붙이는 키).
  const [loadFailed, setLoadFailed] = useState(false);
  const [retryKey, setRetryKey] = useState(0);
  const sendingRef = useRef(false);
  const turnstileRef = useRef<HTMLDivElement>(null);
  const widgetRef = useRef<string | null>(null);

  // 위젯을 한 번만 그린다. 스크립트가 늦게 와도(onReady) 이미 와 있어도 그린다.
  const renderWidget = useCallback(() => {
    const api = typeof window !== "undefined" ? window.turnstile : undefined;
    if (siteKey === "" || api === undefined || turnstileRef.current === null || widgetRef.current !== null) return;
    widgetRef.current = api.render(turnstileRef.current, {
      sitekey: siteKey,
      callback: (value) => setToken(value),
      "expired-callback": () => setToken(null),
      "error-callback": () => setToken(null),
    });
    setLoadFailed(false);
  }, [siteKey]);

  useEffect(() => {
    renderWidget();
  }, [renderWidget]);

  // 일정 시간 안에 위젯이 안 뜨면 불러오기 실패로 보여 준다.
  useEffect(() => {
    if (siteKey === "") return;
    const timer = window.setTimeout(() => {
      if (widgetRef.current === null) setLoadFailed(true);
    }, TURNSTILE_WAIT_MS);
    return () => window.clearTimeout(timer);
  }, [siteKey, retryKey]);

  /** 다시 불러오기: 스크립트를 새 키로 다시 붙이고, 이미 와 있으면 바로 그린다. */
  function retryTurnstile() {
    setLoadFailed(false);
    setRetryKey((k) => k + 1);
    renderWidget();
  }

  /** 토큰은 한 번만 쓴다. 보낸 뒤에는 위젯을 다시 확인하게 한다. */
  function resetWidget() {
    const api = typeof window !== "undefined" ? window.turnstile : undefined;
    if (api !== undefined && widgetRef.current !== null) api.reset(widgetRef.current);
  }

  function toggleProduct(id: string) {
    setErrors((prev) => ({ ...prev, product_ids: undefined }));
    if (productIds.includes(id)) {
      setProductIds(productIds.filter((x) => x !== id));
      return;
    }
    if (productIds.length >= PRODUCT_MAX) {
      setErrors((prev) => ({ ...prev, product_ids: `제품은 최대 ${PRODUCT_MAX}개까지 고를 수 있습니다.` }));
      return;
    }
    setProductIds([...productIds, id]);
  }

  /** 지도에서 누른 자리. 수도권 밖이면 받지 않는다. */
  function handlePick(lat: number, lng: number) {
    const candidate = { lat: roundPin(lat), lng: roundPin(lng) };
    if (!isInCapitalArea(candidate)) {
      setPinNote("수도권 범위 밖이라 받지 않습니다. 수도권 안을 눌러 주세요.");
      return;
    }
    setPinNote(null);
    setErrors((prev) => ({ ...prev, pin: undefined }));
    setPin(candidate);
  }

  function buildDraft(): ReportDraft {
    const draft: ReportDraft = {
      store_name: cleanText(storeName),
      address: cleanText(address),
      product_ids: productIds,
      // 고르지 않은 행동(null)은 validateDraft 가 「골라 주세요」로 거른다.
      action: action as ReportAction,
      visited_on: visitedOn,
      // 보내는 글은 cleanText 결과(줄바꿈 · 탭은 공백, 연속 공백은 하나) — 검사와 저장이 같은 값.
      memo: cleanText(memo),
    };
    if (pin !== null) draft.pin = pin;
    if (storeId !== undefined) draft.store_id = storeId;
    return draft;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (sendingRef.current || done !== null) return;

    const draft = buildDraft();
    const found = validateDraft(draft, { today: kstToday(), productIds: products.map((p) => p.id) });
    setErrors(found);
    setFormError(null);
    if (Object.keys(found).length > 0) return;
    if (token === null) {
      setFormError("자동 입력 방지 확인을 마쳐 주세요.");
      return;
    }

    sendingRef.current = true;
    setSending(true);
    const body: ReportInput = { ...draft, turnstile_token: token };
    try {
      const res = await fetch("/api/reports", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const json = (await res.json().catch(() => null)) as {
        status?: string;
        error?: string;
        field?: string;
        message?: string;
      } | null;
      if (res.ok && json?.status) {
        setDone(json.status === "pending" ? "pending" : "unverified");
      } else {
        const code = json?.error ?? "";
        if (json?.field !== undefined && FIELD_NAMES.includes(json.field)) {
          setErrors({ [json.field as ReportField]: json.message ?? errorMessage(code) });
        } else {
          setFormError(errorMessage(code));
        }
      }
    } catch {
      setFormError(errorMessage(""));
    } finally {
      sendingRef.current = false;
      setSending(false);
      setToken(null);
      resetWidget();
    }
  }

  if (done !== null) {
    return (
      <div className="flex flex-col gap-4 rounded-[22px] bg-surface p-7 shadow-[0_6px_24px_rgba(8,20,45,0.08)]">
        <p role="status" className="text-xl font-black">
          {done === "pending"
            ? "접수됐습니다. 확인 뒤 지도에 보입니다."
            : "올라갔습니다. 지도에 『제보 · 미확인』으로 보입니다."}
        </p>
        <Link
          href="/stores/"
          className="w-fit rounded-full bg-accent px-5 py-3 font-bold text-white shadow-[0_2px_10px_rgba(8,20,45,0.12)]"
        >
          지도에서 보기
        </Link>
      </div>
    );
  }

  if (siteKey === "") {
    return <p className="rounded-[22px] bg-surface p-7 text-muted shadow-[0_6px_24px_rgba(8,20,45,0.08)]">매장 제보는 준비 중입니다.</p>;
  }

  return (
    <form
      onSubmit={handleSubmit}
      noValidate
      className="flex flex-col gap-6 rounded-[22px] bg-surface p-7 shadow-[0_6px_24px_rgba(8,20,45,0.08)]"
    >
      <Script
        key={retryKey}
        src={TURNSTILE_SRC}
        strategy="afterInteractive"
        onReady={renderWidget}
        onError={() => setLoadFailed(true)}
      />

      <Field label="매장 이름" error={errors.store_name}>
        <input
          type="text"
          value={storeName}
          onChange={(e) => setStoreName(e.target.value)}
          placeholder="예: ○○안경원 ○○점"
          aria-label="매장 이름"
          className={INPUT_CLASS}
        />
      </Field>

      <Field label="주소 또는 가까운 역" error={errors.address}>
        <input
          type="text"
          value={address}
          onChange={(e) => setAddress(e.target.value)}
          placeholder="도로명 주소 · 역 이름"
          aria-label="주소 또는 가까운 역"
          className={INPUT_CLASS}
        />
      </Field>

      <Field
        label="어떤 제품이었나요"
        error={errors.product_ids}
        hint={`1~${PRODUCT_MAX}개 고를 수 있습니다. 지금 ${productIds.length}개.`}
      >
        <div className="flex flex-wrap gap-2" role="group" aria-label="제품 고르기">
          {products.map((p) => (
            <Chip key={p.id} active={productIds.includes(p.id)} onClick={() => toggleProduct(p.id)}>
              {p.name_ko}
            </Chip>
          ))}
        </div>
      </Field>

      <Field label="무엇을 할 수 있었나요" error={errors.action}>
        <div className="flex flex-wrap gap-2" role="group" aria-label="무엇을 할 수 있었나 고르기">
          {ACTIONS.map((a) => (
            <Chip key={a} active={action === a} onClick={() => setAction(a)}>
              {ACTION_LABEL[a]}
            </Chip>
          ))}
        </div>
      </Field>

      <Field label="다녀온 날" error={errors.visited_on}>
        <input
          type="date"
          value={visitedOn}
          max={maxDate}
          onChange={(e) => setVisitedOn(e.target.value)}
          aria-label="다녀온 날"
          className={`${INPUT_CLASS} w-fit`}
        />
      </Field>

      <Field label="한마디 (선택)" error={errors.memo} hint={`${charLength(memo)} / ${MEMO_MAX}`}>
        <textarea
          rows={6}
          value={memo}
          onChange={(e) => setMemo(e.target.value)}
          placeholder="1,000자 이내. 링크 · 전화번호 · 이메일은 넣을 수 없습니다."
          aria-label="한마디 (선택)"
          className={INPUT_CLASS}
        />
      </Field>

      <div className="flex flex-col gap-2">
        <span className="text-[15px] font-semibold">위치 찍기 (선택)</span>
        <span className="text-sm text-muted">지도에서 매장 자리를 눌러 주세요. 찍지 않으면 목록에만 보입니다.</span>
        <ReportPinMap pin={pin} onPick={handlePick} />
        <div className="flex flex-wrap items-center gap-3 text-sm">
          {pin !== null && (
            <button
              type="button"
              onClick={() => setPin(null)}
              className="rounded-full bg-band px-4 py-2 font-bold text-ink"
            >
              지우기
            </button>
          )}
          {pin !== null && <span className="text-muted">찍은 자리 · {pin.lat}, {pin.lng}</span>}
        </div>
        <FieldError message={pinNote ?? errors.pin} />
      </div>

      <div
        ref={turnstileRef}
        className={siteKey === "" ? "hidden" : "min-h-[65px]"}
        aria-label="자동 입력 방지 확인"
      />

      {loadFailed && (
        <div role="alert" className="flex flex-wrap items-center gap-3 text-sm font-bold text-accent">
          <span>{TURNSTILE_FAILED_TEXT}</span>
          <button type="button" onClick={retryTurnstile} className="rounded-full bg-band px-4 py-2 text-ink">
            다시 불러오기
          </button>
        </div>
      )}

      {formError !== null && (
        <p role="alert" className="font-bold text-accent">
          {formError}
        </p>
      )}

      <button
        type="submit"
        disabled={sending}
        className="w-fit rounded-full bg-accent px-6 py-3 font-bold text-white shadow-[0_2px_10px_rgba(8,20,45,0.12)] disabled:opacity-60"
      >
        {sending ? "올리는 중…" : "제보 올리기"}
      </button>
    </form>
  );
}
