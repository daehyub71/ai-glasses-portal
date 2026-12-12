// @vitest-environment node
import { describe, expect, it } from "vitest";

import { hashIp, ipRateKey, kstDate, shiftDay } from "./rate";

describe("kstDate", () => {
  it("rate_kst_date_rolls_over_at_kst_midnight", () => {
    // 2026-12-10 14:59 UTC = 2026-12-10 23:59 KST
    expect(kstDate(new Date("2026-12-10T14:59:00Z"))).toBe("2026-12-10");
    // 2026-12-10 15:00 UTC = 2026-12-11 00:00 KST
    expect(kstDate(new Date("2026-12-10T15:00:00Z"))).toBe("2026-12-11");
  });
});

describe("shiftDay", () => {
  it("rate_shift_day_crosses_month_boundary", () => {
    expect(shiftDay("2026-12-11", -1)).toBe("2026-12-10");
    expect(shiftDay("2027-01-01", -1)).toBe("2026-12-31");
    expect(shiftDay("2026-12-11", -180)).toBe("2026-06-14");
  });
});

describe("hashIp", () => {
  it("rate_hash_is_32_hex_and_depends_on_day_and_salt", async () => {
    const a = await hashIp("1.2.3.4", "2026-12-11", "salt");
    expect(a).toMatch(/^[0-9a-f]{32}$/);
    expect(await hashIp("1.2.3.4", "2026-12-11", "salt")).toBe(a);
    expect(await hashIp("1.2.3.4", "2026-12-12", "salt")).not.toBe(a);
    expect(await hashIp("1.2.3.4", "2026-12-11", "other")).not.toBe(a);
    expect(await hashIp("5.6.7.8", "2026-12-11", "salt")).not.toBe(a);
  });

  it("rate_hash_does_not_contain_ip", async () => {
    const h = await hashIp("203.0.113.9", "2026-12-11", "salt");
    expect(h.includes("203.0.113.9")).toBe(false);
  });
});

describe("ipRateKey", () => {
  it("rate_ipv6_축약형과_펼친형이_같은_64_키가_된다", () => {
    expect(ipRateKey("2001:db8::1")).toBe(ipRateKey("2001:db8:0:0:ffff::2"));
  });

  it("rate_ipv6_다른_64_대역은_다른_키가_된다", () => {
    expect(ipRateKey("2001:db8:0:1::1")).not.toBe(ipRateKey("2001:db8::1"));
  });

  it("rate_ipv6_대문자도_같은_키", () => {
    expect(ipRateKey("2001:DB8::1")).toBe(ipRateKey("2001:db8::9"));
  });

  it("rate_ipv4_는_그대로_둔다", () => {
    expect(ipRateKey("203.0.113.7")).toBe("203.0.113.7");
    expect(ipRateKey("203.0.113.8")).not.toBe(ipRateKey("203.0.113.7"));
  });

  it("rate_ipv6_잘못된_형식은_원문을_키로_쓴다", () => {
    expect(ipRateKey("2001:::::1")).toBe("2001:::::1");
  });
});
