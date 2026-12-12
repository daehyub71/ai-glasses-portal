import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ReportForm } from "./ReportForm";

const query = vi.hoisted(() => ({ store: null as string | null }));

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(query.store === null ? "" : `store=${query.store}`),
}));

// 스크립트 속성(onError · onReady)을 잡아 두고, 시험이 직접 부른다.
const scriptProps = vi.hoisted(() => ({ current: null as null | { onError?: () => void; onReady?: () => void } }));

vi.mock("next/script", () => ({
  default: (props: { onError?: () => void; onReady?: () => void }) => {
    scriptProps.current = props;
    return null;
  },
}));

vi.mock("next/dynamic", () => ({
  default: () => () => null,
}));

const PRODUCTS = [
  { id: "ray-ban-meta", name_ko: "레이밴 메타" },
  { id: "rokid-glasses", name_ko: "로키드" },
];
const STORES = [{ id: "s1", name: "정적 매장", address_road: "서울시 어딘가" }];

/** 이름 · 주소만 빼고 나머지 필수 칸을 채운다. */
function fillRest(): void {
  fireEvent.click(screen.getByRole("button", { name: "레이밴 메타" }));
  fireEvent.click(screen.getByRole("button", { name: "써 볼 수 있었다" }));
  const yesterday = new Date(Date.now() - 86400000 * 2).toISOString().slice(0, 10);
  fireEvent.change(screen.getByLabelText("다녀온 날"), { target: { value: yesterday } });
}

/** 필수 칸을 채운다. 다녀온 날은 이틀 전(180일 안, 오늘 이전). */
function fillRequired(): void {
  fireEvent.change(screen.getByLabelText("매장 이름"), { target: { value: "테스트 안경원" } });
  fireEvent.change(screen.getByLabelText("주소 또는 가까운 역"), { target: { value: "서울특별시 중구 세종대로 1" } });
  fireEvent.click(screen.getByRole("button", { name: "레이밴 메타" }));
  fireEvent.click(screen.getByRole("button", { name: "써 볼 수 있었다" }));
  const yesterday = new Date(Date.now() - 86400000 * 2).toISOString().slice(0, 10);
  fireEvent.change(screen.getByLabelText("다녀온 날"), { target: { value: yesterday } });
}

describe("ReportForm", () => {
  beforeEach(() => {
    vi.unstubAllEnvs();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
    delete (window as { turnstile?: unknown }).turnstile;
  });

  it("사이트 키가 없으면 폼 대신 준비 중 문구만", () => {
    vi.stubEnv("NEXT_PUBLIC_TURNSTILE_SITE_KEY", "");
    render(<ReportForm products={PRODUCTS} stores={STORES} />);
    expect(screen.getByText("매장 제보는 준비 중입니다.")).toBeInTheDocument();
    expect(screen.queryByLabelText("매장 이름")).toBeNull();
  });

  it("필수 칸이 비면 칸마다 오류를 보이고 보내지 않는다", () => {
    vi.stubEnv("NEXT_PUBLIC_TURNSTILE_SITE_KEY", "test-key");
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(<ReportForm products={PRODUCTS} stores={STORES} />);
    fireEvent.click(screen.getByRole("button", { name: "제보 올리기" }));
    expect(screen.getByText("매장 이름은 2~40자로 써 주세요.")).toBeInTheDocument();
    expect(screen.getByText("제품은 1~3개 골라 주세요.")).toBeInTheDocument();
    expect(screen.getByText("무엇을 할 수 있었는지 하나 골라 주세요.")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("?store 로 들어오면 매장 이름 · 주소를 채운다", () => {
    vi.stubEnv("NEXT_PUBLIC_TURNSTILE_SITE_KEY", "test-key");
    query.store = "s1";
    render(<ReportForm products={PRODUCTS} stores={STORES} />);
    expect(screen.getByLabelText("매장 이름")).toHaveValue("정적 매장");
    expect(screen.getByLabelText("주소 또는 가까운 역")).toHaveValue("서울시 어딘가");
    query.store = null;
  });

  it("보내기 성공 뒤 올라갔다는 문구를 보인다(fetch · turnstile 은 가짜)", async () => {
    vi.stubEnv("NEXT_PUBLIC_TURNSTILE_SITE_KEY", "test-key");
    window.turnstile = {
      render: (_el, opts) => {
        opts.callback("fake-token");
        return "widget-1";
      },
      reset: () => {},
    };
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ id: 1, status: "unverified" }), {
        status: 201,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);
    render(<ReportForm products={PRODUCTS} stores={STORES} />);
    fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "제보 올리기" }));
    expect(await screen.findByText("올라갔습니다. 지도에 『제보 · 미확인』으로 보입니다.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/reports");
    const body = JSON.parse(String(init.body)) as Record<string, unknown>;
    expect(body.turnstile_token).toBe("fake-token");
    expect(body.product_ids).toEqual(["ray-ban-meta"]);
    await waitFor(() => expect(screen.queryByRole("button", { name: "제보 올리기" })).toBeNull());
  });

  it("?store 로 채운 이름을 그대로 두면 store_id 를 보내고, 고치면 보내지 않는다", async () => {
    vi.stubEnv("NEXT_PUBLIC_TURNSTILE_SITE_KEY", "test-key");
    window.turnstile = { render: (_el, opts) => (opts.callback("tok"), "w"), reset: () => {} };
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ id: 1, status: "unverified" }), { status: 201, headers: { "Content-Type": "application/json" } }),
    );
    vi.stubGlobal("fetch", fetchMock);
    query.store = "s1";
    const first = render(<ReportForm products={PRODUCTS} stores={STORES} />);
    fillRest();
    fireEvent.click(screen.getByRole("button", { name: "제보 올리기" }));
    await screen.findByText("올라갔습니다. 지도에 『제보 · 미확인』으로 보입니다.");
    expect((JSON.parse(String((fetchMock.mock.calls[0] as [string, RequestInit])[1].body)) as Record<string, unknown>).store_id).toBe("s1");
    first.unmount();

    render(<ReportForm products={PRODUCTS} stores={STORES} />);
    fireEvent.change(screen.getByLabelText("매장 이름"), { target: { value: "다른 이름" } });
    fillRest();
    fireEvent.click(screen.getByRole("button", { name: "제보 올리기" }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    const body = JSON.parse(String((fetchMock.mock.calls[1] as [string, RequestInit])[1].body)) as Record<string, unknown>;
    expect(body).not.toHaveProperty("store_id");
    query.store = null;
  });

  it("응답이 pending 이면 확인 뒤 보인다는 문구를 보인다", async () => {
    vi.stubEnv("NEXT_PUBLIC_TURNSTILE_SITE_KEY", "test-key");
    window.turnstile = { render: (_el, opts) => (opts.callback("tok"), "w"), reset: () => {} };
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ id: 2, status: "pending" }), { status: 201, headers: { "Content-Type": "application/json" } }),
      ),
    );
    render(<ReportForm products={PRODUCTS} stores={STORES} />);
    fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "제보 올리기" }));
    expect(await screen.findByText("접수됐습니다. 확인 뒤 지도에 보입니다.")).toBeInTheDocument();
  });

  it("보내기 전 글 칸은 정리한 글(연속 공백 · 줄바꿈은 공백)로 보낸다", async () => {
    vi.stubEnv("NEXT_PUBLIC_TURNSTILE_SITE_KEY", "test-key");
    window.turnstile = { render: (_el, opts) => (opts.callback("tok"), "w"), reset: () => {} };
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ id: 3, status: "unverified" }), { status: 201, headers: { "Content-Type": "application/json" } }),
    );
    vi.stubGlobal("fetch", fetchMock);
    render(<ReportForm products={PRODUCTS} stores={STORES} />);
    fireEvent.change(screen.getByLabelText("매장 이름"), { target: { value: "  테스트    안경원 " } });
    fireEvent.change(screen.getByLabelText("주소 또는 가까운 역"), { target: { value: "서울특별시\t중구 세종대로 1" } });
    fillRest();
    fireEvent.change(screen.getByLabelText("한마디 (선택)"), { target: { value: "좋아요\n\n다시 감" } });
    fireEvent.click(screen.getByRole("button", { name: "제보 올리기" }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const body = JSON.parse(String((fetchMock.mock.calls[0] as [string, RequestInit])[1].body)) as Record<string, unknown>;
    expect(body.store_name).toBe("테스트 안경원");
    expect(body.address).toBe("서울특별시 중구 세종대로 1");
    expect(body.memo).toBe("좋아요 다시 감");
  });

  it("자동 입력 방지 스크립트를 못 불러오면 안내와 다시 불러오기 버튼을 보인다", () => {
    vi.stubEnv("NEXT_PUBLIC_TURNSTILE_SITE_KEY", "test-key");
    render(<ReportForm products={PRODUCTS} stores={STORES} />);
    act(() => scriptProps.current?.onError?.());
    expect(
      screen.getByText("자동 입력 방지 확인을 불러오지 못했습니다. 광고 차단을 끄거나 잠시 뒤 다시 시도해 주세요."),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "다시 불러오기" })).toBeInTheDocument();
  });

  it("10초 안에 위젯이 뜨지 않으면 같은 안내를 보인다", () => {
    vi.useFakeTimers();
    try {
      vi.stubEnv("NEXT_PUBLIC_TURNSTILE_SITE_KEY", "test-key");
      render(<ReportForm products={PRODUCTS} stores={STORES} />);
      expect(screen.queryByRole("button", { name: "다시 불러오기" })).toBeNull();
      act(() => {
        vi.advanceTimersByTime(10_000);
      });
      expect(screen.getByRole("button", { name: "다시 불러오기" })).toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });
});
