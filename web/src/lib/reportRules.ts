// 제보 글 규칙 한 벌 — 폼(validateDraft)과 Worker(validateReport)가 함께 쓴다.
// 순수 함수만 둔다(DOM · Node API 금지): Worker 번들에서도 돌아야 한다.

/** 글 칸 이름. 금지 내용 검사는 이 세 칸에만 건다. */
export type ReportTextField = "store_name" | "address" | "memo";

/** 금지 내용 종류. null 이면 통과. */
export type ForbiddenKind = "control" | "invisible" | "link" | "phone" | "email" | "contact" | "html";

/**
 * 저장 · 전송 전 글을 정리한다: NFKC → 줄바꿈 · 탭 · U+2028/2029 를 공백으로 →
 * 연속 공백 하나로 → 앞뒤 공백 제거. 검사와 저장은 이 결과로 한다.
 */
export function cleanText(raw: string): string {
  return raw
    .normalize("NFKC")
    .replace(/[\n\r\t\u2028\u2029]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

// 한글 숫자 글자 → 숫자. 「공일공」「일이삼사」처럼 세 글자 이상 이어진 곳만 바꾼다.
const KOREAN_DIGIT: Readonly<Record<string, string>> = {
  공: "0", 영: "0", 일: "1", 이: "2", 삼: "3", 사: "4", 오: "5",
  육: "6", 칠: "7", 팔: "8", 구: "9",
};
const KOREAN_DIGIT_RUN_RE = /[공영일이삼사오육칠팔구]{3,}/g;
const UNICODE_DIGIT_RE = /\p{Nd}/gu;
const DIGIT_CHAR_RE = /^\p{Nd}$/u;

/** 유니코드 숫자 한 글자의 값(0~9). 같은 숫자 묶음의 시작점에서 센다(아랍 · 전각 등). */
function unicodeDigitValue(ch: string): number {
  const cp = ch.codePointAt(0) ?? 0;
  let start = cp;
  while (start > 0 && DIGIT_CHAR_RE.test(String.fromCodePoint(start - 1))) start--;
  return (cp - start) % 10;
}

/** 검사용 사본: 한글 숫자 묶음과 모든 유니코드 숫자를 ASCII 숫자로 바꾼다. */
function asciiDigitsForPhone(text: string): string {
  const koreanDone = text.replace(KOREAN_DIGIT_RUN_RE, (run) =>
    Array.from(run, (ch) => KOREAN_DIGIT[ch] ?? ch).join(""),
  );
  return koreanDone.replace(UNICODE_DIGIT_RE, (ch) => String(unicodeDigitValue(ch)));
}

// 보이지 않는 글자: 서식 문자(Cf) · 빈 한글 채움 · 점자 빈칸 · 소프트 하이픈.
const INVISIBLE_EXTRA_RE = /[ㅤᅟᅠﾠ⠀­]/u;
const FORMAT_CHAR_RE = /\p{Cf}/u;
// NFKC 는 결합 문자를 앞 글자에 붙이므로 결합 연속은 분해형(NFD)에서 센다.
const COMBINING_RUN_RE = /[\p{Mn}\p{Me}]{3,}/u;
const VISIBLE_RE = /[\p{L}\p{N}]/u;
const CONTROL_RE = /\p{Cc}/u;
const HTML_RE = /[<>]/;
const EMAIL_RE = /@|\(at\)|\[at\]|골뱅이/i;
const LINK_RE = /http|hxxp|www\.|:\/\/|\[\.\]|\(\.\)/i;
const LINK_WORD_RE = /(?:점|dot)\s*(?:com|net|kr|co)(?!\p{L})/iu;
const LINK_DOMAIN_RE =
  /[\p{L}\p{N}-]{2,}\s*[.。．]\s*(?:com|net|org|kr|co|io|me|shop|store|site|top|cc|tv|vip|link|online|click|jp|cn|ru|xyz|ai|ly|gl|la|do|biz|info|app|dev|page|한국)(?!\p{L})/iu;
// 전화번호 ①: 0 으로 시작 · 구분자 섞인 지역 · 국번 · 번호.
const PHONE_LOCAL_RE = /(?<!\d)0\d{1,2}[\s\-.)(~/_,*]*\d{3,4}[\s\-.)(~/_,*]*\d{4}(?!\d)/;
// 전화번호 ②: 1588 · 1544 같은 대표번호 꼴.
const PHONE_REPRESENTATIVE_RE = /(?<!\d)1[5-8]\d{2}[\s\-.]*\d{4}(?!\d)/;
// 전화번호 ③: 구분자(공백 · 하이픈 · 점)만 낀 숫자가 합쳐 아홉 자리 이상.
const DIGIT_RUN_RE = /\d+(?:[\s\-.]+\d+)*/g;
const CONTACT_RE =
  /카톡|카카오톡|오픈\s*채팅|오픈톡|텔레그램|telegram|kakao|인스타|instagram|라인\s*아이디|위챗|wechat|디엠|\bDM\b|아이디\s*[:：]?\s*[a-z0-9_.]{3,}/i;

/**
 * 글 하나의 금지 내용 종류를 돌려준다. 없으면 null. 빈 글은 통과(선택 칸).
 * 검사 전에 NFKC 를 한 번 더 건다(이미 cleanText 를 거친 값이면 바뀌지 않는다).
 *
 * @param text cleanText 를 거친 글.
 * @param field 칸 이름. 주소 칸은 구분자만 낀 숫자열(③)을 보지 않는다(번지 · 우편번호 허용).
 */
export function findForbidden(text: string, field: ReportTextField): ForbiddenKind | null {
  const value = text.normalize("NFKC");
  if (value === "") return null;
  if (CONTROL_RE.test(value)) return "control";
  if (
    FORMAT_CHAR_RE.test(value) ||
    INVISIBLE_EXTRA_RE.test(value) ||
    COMBINING_RUN_RE.test(value.normalize("NFD")) ||
    !VISIBLE_RE.test(value)
  ) {
    return "invisible";
  }
  if (HTML_RE.test(value)) return "html";
  if (EMAIL_RE.test(value)) return "email";
  const spaceless = value.replace(/\s+/g, "");
  if (
    LINK_RE.test(value) ||
    LINK_WORD_RE.test(value) ||
    LINK_DOMAIN_RE.test(value) ||
    LINK_RE.test(spaceless)
  ) {
    return "link";
  }
  const digits = asciiDigitsForPhone(value);
  if (PHONE_LOCAL_RE.test(digits) || PHONE_REPRESENTATIVE_RE.test(digits)) return "phone";
  if (field !== "address") {
    for (const run of digits.match(DIGIT_RUN_RE) ?? []) {
      if (run.replace(/\D/g, "").length >= 9) return "phone";
    }
  }
  if (CONTACT_RE.test(value)) return "contact";
  return null;
}

const FORBIDDEN_MESSAGE: Readonly<Record<ForbiddenKind, string>> = {
  control: "보이지 않는 조절 문자는 넣을 수 없습니다",
  invisible: "보이지 않는 글자가 들어 있습니다",
  link: "링크는 넣을 수 없습니다 — 점(.)이 든 주소 꼴을 빼 주세요",
  phone: "전화번호는 넣을 수 없습니다",
  email: "메일 주소는 넣을 수 없습니다",
  contact: "연락처 · 메신저 아이디는 넣을 수 없습니다",
  html: "< 나 > 는 쓸 수 없습니다",
};

/**
 * 금지 종류를 한국어 한 줄로. 칸마다 문구를 바꾸지 않는다(같은 규칙 → 같은 말).
 * `field` 는 호출 자리를 맞추려고 받는다.
 */
export function forbiddenMessage(kind: ForbiddenKind, field: ReportTextField): string {
  void field;
  return FORBIDDEN_MESSAGE[kind];
}
