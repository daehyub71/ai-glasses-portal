// @vitest-environment node
// 정적 자산 보안 헤더 시험(T8-10). `public/_headers` 를 읽어 빌드 산출물에 실릴 내용을 검사한다.
import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";

const HEADERS_PATH = path.resolve(__dirname, "../../public/_headers");

/** 줄 단위로 「경로 블록」을 나눈다. 주석과 빈 줄은 뺀다. */
function parseBlocks(text: string): Map<string, Map<string, string>> {
  const blocks = new Map<string, Map<string, string>>();
  let current: Map<string, string> | null = null;
  for (const raw of text.split("\n")) {
    if (raw.trim() === "" || raw.trimStart().startsWith("#")) continue;
    if (!raw.startsWith(" ") && !raw.startsWith("\t")) {
      current = new Map<string, string>();
      blocks.set(raw.trim(), current);
      continue;
    }
    if (current === null) continue;
    const idx = raw.indexOf(":");
    if (idx > 0) current.set(raw.slice(0, idx).trim(), raw.slice(idx + 1).trim());
  }
  return blocks;
}

const text = readFileSync(HEADERS_PATH, "utf-8");
const blocks = parseBlocks(text);
const global = blocks.get("/*");
const csp = global?.get("Content-Security-Policy") ?? "";
/** CSP 지시문을 이름 → 값 목록으로 바꾼다. */
function directive(name: string): string[] {
  const found = csp.split(";").map((d) => d.trim()).find((d) => d.split(/\s+/)[0] === name);
  return found ? found.split(/\s+/).slice(1) : [];
}

describe("public/_headers 보안 헤더", () => {
  it("headers_file_has_global_block", () => {
    expect(global).toBeDefined();
  });

  it("headers_csp_blocks_framing_and_objects", () => {
    expect(csp).toContain("frame-ancestors 'none'");
    expect(csp).toContain("object-src 'none'");
  });

  it("headers_csp_allows_turnstile_only_for_script_connect_frame", () => {
    expect(directive("script-src")).toContain("https://challenges.cloudflare.com");
    expect(directive("connect-src")).toContain("https://challenges.cloudflare.com");
    expect(directive("frame-src")).toContain("https://challenges.cloudflare.com");
  });

  it("headers_img_src_allows_map_tiles_and_youtube_thumbnails", () => {
    const img = directive("img-src");
    // https: 전체가 있으면 타일 · 썸네일 주소가 모두 통과한다.
    const wide = img.includes("https:");
    for (const host of ["basemaps.cartocdn.com", "tile.openstreetmap.org", "i.ytimg.com"]) {
      expect(wide || img.some((s) => s.includes(host))).toBe(true);
    }
  });

  it("headers_nosniff_and_referrer_policy_present", () => {
    expect(global?.get("X-Content-Type-Options")).toBe("nosniff");
    expect(global?.get("Referrer-Policy")).toBe("strict-origin-when-cross-origin");
    expect(global?.get("X-Frame-Options")).toBe("DENY");
  });

  it("headers_permissions_policy_keeps_geolocation_for_self", () => {
    expect(global?.get("Permissions-Policy")).toContain("geolocation=(self)");
  });

  it("headers_next_static_is_immutable_cached", () => {
    expect(blocks.get("/_next/static/*")?.get("Cache-Control")).toBe(
      "public, max-age=31536000, immutable",
    );
  });
});
