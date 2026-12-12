import { describe, expect, it } from "vitest";

import { DATA_FILE_KINDS, DATA_FILE_NAMES, buildChainNames, extractStoreIds, parseDataFile } from "./prepare";

describe("DATA_FILE_NAMES", () => {
  it("화면이 쓰는 열세 개 자료 파일을 모두 담는다", () => {
    expect(DATA_FILE_NAMES).toHaveLength(13);
    expect(DATA_FILE_NAMES).toContain("products.json");
    expect(DATA_FILE_NAMES).toContain("trends.json");
    expect(DATA_FILE_NAMES).not.toContain("price_queries.json");
  });

  it("import_rules 와 trends 만 객체이고 나머지는 배열이다", () => {
    const objects = DATA_FILE_NAMES.filter((name) => DATA_FILE_KINDS[name] === "object");
    expect(objects.sort()).toEqual(["import_rules.json", "trends.json"]);
  });
});

describe("parseDataFile", () => {
  it("배열 자료는 파싱해서 돌려준다", () => {
    expect(parseDataFile("events.json", "[]")).toEqual([]);
  });

  it("객체 자료는 파싱해서 돌려준다", () => {
    expect(parseDataFile("trends.json", '{"series": []}')).toEqual({ series: [] });
  });

  it("JSON 이 깨졌으면 파일 이름을 밝히며 실패한다", () => {
    expect(() => parseDataFile("products.json", "[{")).toThrow("JSON 오류: products.json");
  });

  it("배열이어야 할 자료가 객체면 실패한다", () => {
    expect(() => parseDataFile("news.json", "{}")).toThrow("배열이어야 한다: news.json");
  });

  it("객체여야 할 자료가 배열이면 실패한다", () => {
    expect(() => parseDataFile("import_rules.json", "[]")).toThrow("객체이어야 한다: import_rules.json");
  });
});

describe("buildChainNames", () => {
  it("체인 출처 목록을 id → 이름 사전으로 바꾼다", () => {
    expect(
      buildChainNames([
        { id: "blink", name: "블링크 안경" },
        { id: "emart", name: "이마트" },
      ]),
    ).toEqual({ blink: "블링크 안경", emart: "이마트" });
  });

  it("같은 id 가 두 번 나오면 실패한다", () => {
    expect(() =>
      buildChainNames([
        { id: "blink", name: "블링크 안경" },
        { id: "blink", name: "다른 이름" },
      ]),
    ).toThrow("체인 id 가 중복된다: blink");
  });

  it("이름이 비어 있으면 id 를 밝히며 실패한다", () => {
    expect(() => buildChainNames([{ id: "emart", name: " " }])).toThrow("체인 이름이 비어 있다: emart");
  });
});

describe("extractStoreIds", () => {
  it("store_ids_from_array_in_order", () => {
    expect(extractStoreIds([{ id: "a-1" }, { id: "b-2" }])).toEqual(["a-1", "b-2"]);
  });

  it("store_ids_rejects_duplicate_and_empty", () => {
    expect(() => extractStoreIds([{ id: "a" }, { id: "a" }])).toThrow(/중복/);
    expect(() => extractStoreIds([{ id: " " }])).toThrow(/비어/);
    expect(() => extractStoreIds({})).toThrow(/배열/);
  });
});
