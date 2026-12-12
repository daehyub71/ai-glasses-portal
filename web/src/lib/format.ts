// 화면 표시용 형식 함수. 숫자 · 날짜 · 이름만 다룬다.
import type { Currency, Product } from "./types";

const SYMBOLS: Partial<Record<Currency, string>> = {
  USD: "$",
  EUR: "€",
  JPY: "¥",
  CNY: "¥",
};

/** 세 자리마다 쉼표를 넣는다. */
function groupThousands(digits: string): string {
  return digits.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

/**
 * 가격을 화면 글자로 바꾼다. KRW 는 「1,234,000원」, 그 밖은 통화 기호 + 값(「$399」).
 * 기호가 없는 통화는 코드를 앞에 붙인다(「CHF 120」).
 */
export function formatPrice(amount: number, currency: Currency | string): string {
  const sign = amount < 0 ? "-" : "";
  const [whole, fraction] = String(Math.abs(amount)).split(".");
  const body = fraction === undefined ? groupThousands(whole) : `${groupThousands(whole)}.${fraction}`;
  if (currency === "KRW") return `${sign}${body}원`;
  const symbol = SYMBOLS[currency as Currency];
  return symbol !== undefined ? `${sign}${symbol}${body}` : `${sign}${currency} ${body}`;
}

/** 날짜 글자는 「2026-12-11」 형식 그대로 앞 10자만 쓴다. */
export function formatDate(iso: string): string {
  return iso.slice(0, 10);
}

/** 제품 id 를 한글 이름으로 바꾼다. 목록에 없으면 id 를 그대로 돌려준다. */
export function productName(products: readonly Product[], id: string): string {
  const found = products.find((product) => product.id === id);
  return found ? found.name_ko : id;
}
