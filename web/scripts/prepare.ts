// 빌드 전 자료 준비: 저장소 루트 data/ 의 자료 열세 개를 web/src/data/ 로 복사하고,
// 저장소 루트 sources/*/source.json 에서 체인 이름 사전(chains.json)을 만든다.
// 파일이 없거나 JSON 이 깨졌으면 실패한다. 복사본은 git 에 올리지 않는다(.gitignore).
import { mkdir, readFile, readdir, writeFile } from "node:fs/promises";
import path from "node:path";

import {
  DATA_FILE_NAMES,
  buildChainNames,
  extractProductIds,
  extractStoreIds,
  parseDataFile,
  type ChainSource,
} from "../src/lib/prepare";

const SOURCE_DIR = path.resolve(__dirname, "..", "..", "data");
const CHAIN_SOURCE_DIR = path.resolve(__dirname, "..", "..", "sources");
const OUT_DIR = path.resolve(__dirname, "..", "src", "data");
// 제보 Worker 가 아는 제품 id 목록 — git 에 올리지 않는다(.gitignore).
const WORKER_GEN_DIR = path.resolve(__dirname, "..", "worker", "generated");

/** sources/<id>/source.json 을 모두 읽어 체인 이름 사전을 쓴다. */
async function writeChainNames(): Promise<number> {
  const dirs = (await readdir(CHAIN_SOURCE_DIR, { withFileTypes: true })).filter((d) => d.isDirectory());
  const sources: ChainSource[] = [];
  for (const dir of dirs.sort((a, b) => a.name.localeCompare(b.name))) {
    const from = path.join(CHAIN_SOURCE_DIR, dir.name, "source.json");
    let text: string;
    try {
      text = await readFile(from, "utf8");
    } catch {
      continue; // source.json 이 없는 폴더는 체인이 아니다.
    }
    const parsed = JSON.parse(text) as ChainSource;
    sources.push({ id: parsed.id, name: parsed.name });
  }
  const names = buildChainNames(sources);
  await writeFile(path.join(OUT_DIR, "chains.json"), `${JSON.stringify(names, null, 2)}\n`, "utf8");
  return Object.keys(names).length;
}

async function main(): Promise<void> {
  await mkdir(OUT_DIR, { recursive: true });
  for (const name of DATA_FILE_NAMES) {
    const from = path.join(SOURCE_DIR, name);
    let text: string;
    try {
      text = await readFile(from, "utf8");
    } catch {
      throw new Error(`자료 없음: ${from}`);
    }
    parseDataFile(name, text);
    await writeFile(path.join(OUT_DIR, name), text, "utf8");
  }
  const productIds = extractProductIds(JSON.parse(await readFile(path.join(SOURCE_DIR, "products.json"), "utf8")));
  await mkdir(WORKER_GEN_DIR, { recursive: true });
  await writeFile(path.join(WORKER_GEN_DIR, "product_ids.json"), `${JSON.stringify(productIds, null, 2)}\n`, "utf8");
  const storeIds = extractStoreIds(JSON.parse(await readFile(path.join(SOURCE_DIR, "stores.json"), "utf8")));
  await writeFile(path.join(WORKER_GEN_DIR, "store_ids.json"), `${JSON.stringify(storeIds, null, 2)}\n`, "utf8");
  const chains = await writeChainNames();
  console.log(`자료 준비: ${DATA_FILE_NAMES.length}개 파일 · 체인 ${chains}곳 → src/data/`);
}

main().catch((err: unknown) => {
  const msg = err instanceof Error ? err.message : String(err);
  console.error(`prepare-data 실패: ${msg}`);
  process.exit(1);
});
