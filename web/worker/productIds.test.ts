// @vitest-environment node
import { describe, expect, it } from "vitest";

import { extractProductIds } from "../src/lib/prepare";

describe("extractProductIds", () => {
  it("prepare_product_ids_collects_ids_in_order", () => {
    expect(extractProductIds([{ id: "a" }, { id: "b" }])).toEqual(["a", "b"]);
  });

  it("prepare_product_ids_rejects_duplicates_and_blank", () => {
    expect(() => extractProductIds([{ id: "a" }, { id: "a" }])).toThrow("중복");
    expect(() => extractProductIds([{ id: " " }])).toThrow("비어");
    expect(() => extractProductIds({})).toThrow("배열");
  });
});
