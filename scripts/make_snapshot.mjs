// 用真实抓下来的 HTML 生成一份「本机快照」，给本地模式做端到端验证
//   node scripts/make_snapshot.mjs                -> 写到 data/local_snapshot.json
//   node scripts/make_snapshot.mjs out.json       -> 写到指定文件
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { buildFromRaw } from "../app/src/core/localapi.js";
import { parseClock } from "../app/src/core/parse.js";

const root = join(dirname(fileURLToPath(import.meta.url)), "..")
const read = (f) => readFileSync(join(root, "data", f), "utf8")
const has = (f) => {
  try { return read(f) } catch { return "" }
}

const raw = {
  kb: read("kb_2026-2027-1.html"),
  kbxx: has("kbxx_raw.txt"),
  exams: {
    "3": has("exam_list_2026-2027-1_3.html"),
    "2": has("exam_list_2026-2027-1_2.html"),
  },
  grades: has("grade_本学期.html"),
  levels: has("level_probe.html"),
}

const clock = parseClock(read("clock_sample.html"))
const snapshot = buildFromRaw(raw, clock)
snapshot.clockSections = clock.sections

process.stdout.write(JSON.stringify(snapshot, null, 2))

const outArg = process.argv[2]
if (outArg) {
  writeFileSync(join(root, outArg), JSON.stringify(snapshot, null, 2), "utf8")
  console.error(`[snapshot] 已写入 ${outArg}`)
}
