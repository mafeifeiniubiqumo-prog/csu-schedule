// 课表/考试/成绩解析（纯 JS，浏览器与 Node 都能跑，不依赖 DOM）
// 规则与 internal/campus/parser.py 一致：中南强智 jsxsd 的真实结构

const DASH_RE = /-{5,}/;
const FONT_TMPL = (t) => new RegExp("<font[^>]*title\\s*=\\s*['\"]" + t + "['\"][^>]*>([\\s\\S]*?)</font>", "i");

export function clean(s) {
  return (s || "").replace(/<[^>]+>/g, " ").replace(/&nbsp;/g, " ")
    .replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">")
    .replace(/[ \t\u00a0]+/g, " ").replace(/\r/g, "").trim()
}

function strip(s) {
  return clean(s)
}

function font(block, title) {
  const m = block.match(FONT_TMPL(title))
  return m ? strip(m[1]) : ""
}

function secNorm(t) {
  const m = clean(t).match(/(\d{1,2})\s*[－—\-~]\s*(\d{1,2})/)
  return m ? String(m[1]).padStart(2, "0") + "-" + String(m[2]).padStart(2, "0") : ""
}

export function expandWeeks(spec, fallback = 20) {
  const s = (spec || "").trim()
  if (!s) return Array.from({ length: fallback }, (_, i) => i + 1)
  const odd = s.includes("单")
  const even = s.includes("双")
  let body = s.replace(/[（）()单双周\s]/g, "")
  let weeks = new Set()
  for (const part of body.split(/[,，、;；/]/)) {
    if (!part) continue
    const m = part.match(/^(\d+)\s*[-~]\s*(\d+)$/)
    if (m) {
      const a = +m[1], b = +m[2]
      if (a <= b) for (let i = a; i <= b; i++) weeks.add(i)
    } else if (/^\d+$/.test(part)) {
      weeks.add(+part)
    }
  }
  let arr = [...weeks]
  if (odd) arr = arr.filter((w) => w % 2 === 1)
  if (even) arr = arr.filter((w) => w % 2 === 0)
  return arr.sort((a, b) => a - b)
}

function parseBlock(block) {
  let b = (block || "").replace(/^\s*(?:<br\s*\/?>\s*)+/i, "").replace(/(?:\s*<br\s*\/?>)+\s*$/i, "")
  if (!b.trim()) return null
  let teacher = font(b, "老师")
  let weeks = font(b, "周次\\(节次\\)")
  let room = font(b, "教室")
  const head = b.split(/<br/i)[0]
  let name = strip(head)
  if (!weeks && !room) {
    const lines = b.split(/<br\s*\/?>/i).map(strip).filter((x) => x && !DASH_RE.test(x))
    if (!lines.length) return null
    name = name || lines[0]
    for (const line of lines.slice(1)) {
      if (line === name) continue
      if (!weeks && line.includes("周")) weeks = line
      else if (!room && /楼|室|座|场|馆|[A-Za-z]?\d{2,4}/.test(line)) room = line
      else if (!teacher && !line.includes("周")) teacher = line
    }
  }
  name = clean(name)
  if (!name || name === "&nbsp;") return null
  return { name, teacher, weeks, room }
}

function secFromWeeks(weeks) {
  const m = (weeks || "").match(/[（(]\s*(\d{1,2})\s*[－—\-~]\s*(\d{1,2})\s*节/)
  return m ? String(m[1]).padStart(2, "0") + "-" + String(m[2]).padStart(2, "0") : ""
}

export function dedupe(items, keys) {
  const seen = new Set()
  const out = []
  for (const it of items) {
    const k = keys.map((key) => it[key]).join("|")
    if (seen.has(k)) continue
    seen.add(k)
    out.push(it)
  }
  return out
}

/** 课表：返回 courses + remarks */
export function parseKb(html) {
  const courses = []
  const remarks = []
  if (!html) return { courses, remarks }

  // 只处理第一个课表 table（后面还有一个“日历每周区间”的同 id 表）
  const tableStart = html.search(/<table[^>]*id=["']kbtable["']/i)
  if (tableStart < 0) return { courses, remarks }
  const rest = html.slice(tableStart)
  const tableEnd = rest.search(/<\/table>/i)
  const table = tableEnd > 0 ? rest.slice(0, tableEnd) : rest

  const rows = table.split(/<tr[\s>]/i).slice(1)
  for (const raw of rows) {
    const row = raw
    // 节次来自本行 th
    const th = row.match(/<th[^>]*>([\s\S]*?)<\/th>/i)
    const sec = th ? secNorm(th[1]) : ""

    // 备注行：th 含“备注”，td colspan>1
    if (th && /备注/.test(strip(th[1]))) {
      const td = row.match(/<td[^>]*colspan\s*=\s*["']?([2-9]\d*)["']?[^>]*>([\s\S]*?)<\/td>/i)
      if (td) {
        const text = td[2].replace(/<br\s*\/?>/gi, "\n")
        for (const line of strip(text).split(/\n|(?<=；)/)) {
          const s = line.trim().replace(/[;；]$/, "")
          if (!s || s.includes("点击查看") || s.includes("备注")) continue
          const m = s.match(/^(\S+?)\s+(\S+?)\s+(\d.*周.*)$/)
          remarks.push(m
            ? { name: m[1], teacher: m[2], weeks: m[3], room: "" }
            : { name: s, teacher: "", weeks: "", room: "" })
        }
      }
      continue
    }

    // 普通单元格：找隐藏的 kbcontent（含教师），没有则用 kbcontent1
    let lastSec = sec
    const cells = [...row.matchAll(/<td[^>]*>([\s\S]*?)<\/td>/gi)]
    cells.forEach((cell, col) => {
      const body = cell[1]
      let divs = [...body.matchAll(/<div[^>]*id=["']([^"']+)["'][^>]*class=["']kbcontent["'][^>]*>([\s\S]*?)<\/div>/gi)]
      if (!divs.length) {
        divs = [...body.matchAll(/<div[^>]*id=["']([^"']+)["'][^>]*class=["']kbcontent1["'][^>]*>([\s\S]*?)<\/div>/gi)]
      }
      if (!divs.length) return
      const [full, id, inner] = divs[0]
      if (!inner || /^\s*&nbsp;\s*$/.test(inner)) return
      const dm = id.match(/-(\d+)-(\d+)\s*$/)
      const day = dm ? +dm[1] : col          // 表头从星期日开始，列号兜底
      for (const block of inner.split(DASH_RE)) {
        const c = parseBlock(block)
        if (!c) continue
        courses.push({
          ...c,
          day,
          sec: secFromWeeks(c.weeks) || lastSec || "01-02",
          weeks_list: expandWeeks(c.weeks),
        })
      }
    })
  }
  return {
    courses: dedupe(courses, ["name", "day", "sec", "weeks", "room"]),
    remarks: dedupe(remarks, ["name", "teacher", "weeks"]),
  }
}

/** 考试安排 */
export function parseExams(html) {
  if (!html) return []
  const out = []
  for (const tr of html.split(/<tr[\s>]/i).slice(1)) {
    const cells = [...tr.matchAll(/<t[dh][^>]*>([\s\S]*?)<\/t[dh]>/gi)].map((m) => strip(m[1]))
    if (cells.length < 11 || !cells.some((x) => x)) continue
    if (cells[0] === "序号") continue
    const [no, stage, session, code, name, timeText, room, seat, , note] = cells
    if (!name) continue
    const tm = (timeText || "").match(/(\d{4})-(\d{2})-(\d{2})\s+(\d{1,2}):(\d{2})\s*[~～\-—]\s*(\d{1,2}):(\d{2})/)
    out.push({
      no, stage, session, code, name,
      time_text: timeText,
      date: tm ? `${tm[1]}-${tm[2]}-${tm[3]}` : "",
      start: tm ? `${tm[4].padStart(2, "0")}:${tm[5]}` : "",
      end: tm ? `${tm[6].padStart(2, "0")}:${tm[7]}` : "",
      room, seat, note: note || "",
    })
  }
  return dedupe(out, ["name", "date", "start", "stage", "room"])
}

/** 有效成绩 */
export function parseGrades(html) {
  if (!html) return []
  const out = []
  for (const tr of html.split(/<tr[\s>]/i).slice(1)) {
    const cells = [...tr.matchAll(/<t[dh][^>]*>([\s\S]*?)<\/t[dh]>/gi)].map((m) => strip(m[1]))
    if (cells.length < 10 || !cells.some((x) => x)) continue
    const [, seq, firstTerm, term, name, score, credit, attr, nature, way] = cells
    if (!name || name === "课程") continue
    out.push({
      seq, first_term: firstTerm, term, name, score,
      score_num: scoreOf(score),
      credit, credit_num: Number(credit) || 0,
      attr, nature, way,
    })
  }
  return dedupe(out, ["name", "term", "score"])
}

/** 等级考试成绩 */
export function parseLevelExams(html) {
  if (!html) return []
  const out = []
  const rows = html.split(/<tr[\s>]/i).slice(1)
  if (!rows.length || !/考级课程/.test(rows[0])) return []
  for (const tr of rows.slice(2)) {
    const cells = [...tr.matchAll(/<t[dh][^>]*>([\s\S]*?)<\/t[dh]>/gi)].map((m) => strip(m[1]))
    if (cells.length < 9) continue
    out.push({
      no: cells[0], name: cells[1],
      score_written: cells[2], score_machine: cells[3], score_total: cells[4],
      level_written: cells[5], level_machine: cells[6], level_total: cells[7],
      date: cells[8],
    })
  }
  return dedupe(out, ["name", "date", "score_total", "level_total"])
}

/** 学期 + 第一周周一 */
export function parseSemester(html) {
  const info = { current: "", options: [], first_monday: "", first_week_start: "" }
  if (!html) return info
  const sel = html.match(/<select[^>]*id=["']xnxq01id["'][^>]*>([\s\S]*?)<\/select>/i)
  if (sel) {
    for (const m of sel[1].matchAll(/<option([^>]*)>([\s\S]*?)<\/option>/gi)) {
      const value = (m[1].match(/value=["']([^"']*)["']/i) || [])[1] || ""
      if (!value) continue
      info.options.push(value)
      if (/selected/i.test(m[1])) info.current = value
    }
    if (!info.current && info.options.length) info.current = info.options[0]
  }
  const w = html.match(/第1周&nbsp;(\d{4})-(\d{2})-(\d{2})日至(\d{4})-(\d{2})-(\d{2})日/)
  if (w) {
    info.first_week_start = `${w[1]}-${w[2]}-${w[3]}`
    const d = new Date(+w[1], +w[2] - 1, +w[3])
    const monday = d.getDay() === 0 ? new Date(d.getTime() + 86400000) : d
    info.first_monday =
      `${monday.getFullYear()}${String(monday.getMonth() + 1).padStart(2, "0")}${String(monday.getDate()).padStart(2, "0")}`
  }
  return info
}

/** 作息时间（学校官网页面 -> 大节表） */
const LABELS = { 一: 1, 二: 2, 三: 3, 四: 4, 五: 5, 六: 6, 七: 7, 八: 8, 九: 9, 十: 10 }

function cn2int(t) {
  if (t === "十") return 10
  if (t.startsWith("十")) return 10 + (LABELS[t[1]] || 0)
  if (t.endsWith("十")) return (LABELS[t[0]] || 0) * 10
  if (t.includes("十")) {
    const [a, b] = t.split("十")
    return (LABELS[a] || 0) * 10 + (LABELS[b] || 0)
  }
  return LABELS[t] || 0
}

export function parseClock(html) {
  const sections = {}
  const text = clean((html || "").replace(/<[^>]+>/g, " "))
  const re = /(\d{1,2})\s*[:：]\s*(\d{2})\s*[－—\-~至]\s*(\d{1,2})\s*[:：]\s*(\d{2})\s*第([一二三四五六七八九十]+)节课/g
  let m
  while ((m = re.exec(text))) {
    const idx = cn2int(m[5])
    if (idx >= 1 && idx <= 12) {
      sections[idx] = [
        `${m[1].padStart(2, "0")}:${m[2]}`,
        `${m[3].padStart(2, "0")}:${m[4]}`,
      ]
    }
  }
  const blocks = {}
  for (let i = 1; i <= 12; i += 2) {
    const a = sections[i], b = sections[i + 1]
    if (!a) continue
    blocks[`${String(i).padStart(2, "0")}-${String(i + 1).padStart(2, "0")}`] = [a[0], b ? b[1] : a[1]]
  }
  return { sections, blocks }
}

// ------------------------------------------------------------------ GPA
export const LABEL_SCORES = {
  优: 95, 优秀: 95, 良: 85, 良好: 85, 中: 75, 中等: 75, 差: 65,
  及格: 60, 合格: 60, 不及格: 0, 不合格: 0, 旷考: 0, 作弊: 0, 缺考: 0,
}

export function scoreOf(text) {
  if (text === null || text === undefined) return null
  const s = String(text).trim()
  if (!s) return null
  if (/^\d+(\.\d+)?$/.test(s)) return parseFloat(s)
  for (const key of Object.keys(LABEL_SCORES).sort((a, b) => b.length - a.length)) {
    if (s.includes(key)) return LABEL_SCORES[key]
  }
  return null
}

export const GPA_MODELS = [
  { key: "standard4", name: "标准 4.0（中南）", scale: 4.0,
    fn: (s) => (s >= 90 ? 4 : s >= 80 ? 3 : s >= 70 ? 2 : s >= 60 ? 1 : 0) },
  { key: "pku4", name: "北大算法", scale: 4.0,
    fn: (s) => (s >= 90 ? 4 : s >= 85 ? 3.7 : s >= 82 ? 3.3 : s >= 78 ? 3 : s >= 75 ? 2.7
      : s >= 72 ? 2.3 : s >= 68 ? 2 : s >= 64 ? 1.5 : s >= 60 ? 1 : 0) },
  { key: "pku_formula", name: "北大公式", scale: 4.0,
    fn: (s) => (s < 60 ? 0 : Math.round((4 - (3 * (100 - s) ** 2) / 1600) * 100) / 100) },
  { key: "wes4", name: "WES 近似", scale: 4.0,
    fn: (s) => (s >= 85 ? 4 : s >= 75 ? 3 : s >= 60 ? 2 : 0) },
  { key: "uoft4", name: "UofT 4.0", scale: 4.0,
    fn: (s) => {
      const t = [[85, 4], [80, 3.7], [77, 3.3], [73, 3], [70, 2.7], [67, 2.3],
        [63, 2], [60, 1.7], [57, 1.3], [53, 1], [50, 0.7]]
      for (const [low, gp] of t) if (s >= low) return gp
      return 0
    } },
  { key: "linear5", name: "5.0 线性", scale: 5.0,
    fn: (s) => Math.round(Math.max(0, (s - 50) / 10) * 100) / 100 },
]

export function gradeSummary(grades) {
  let credits = 0, weighted = 0, weightSum = 0, failed = 0
  for (const g of grades) {
    const credit = Number(g.credit_num) || 0
    credits += credit
    const score = g.score_num !== null && g.score_num !== undefined ? g.score_num : scoreOf(g.score)
    g.score_num = score
    if (score === null || score === undefined) continue
    const w = credit > 0 ? credit : 1
    weighted += score * w
    weightSum += w
    if (score < 60) failed += 1
  }
  const gpa = {}
  for (const m of GPA_MODELS) {
    let tw = 0, tv = 0
    for (const g of grades) {
      const s = g.score_num
      if (s === null || s === undefined) continue
      let c = Number(g.credit_num) || 0
      if (c <= 0) c = 1
      tv += m.fn(s) * c
      tw += c
    }
    gpa[m.key] = tw > 0 ? Math.round((tv / tw) * 100) / 100 : null
  }
  for (const g of grades) {
    g.gp = {}
    for (const m of GPA_MODELS) {
      g.gp[m.key] = g.score_num === null || g.score_num === undefined ? null : m.fn(g.score_num)
    }
  }
  return {
    count: grades.length,
    credits: Math.round(credits * 10) / 10,
    average: weightSum ? Math.round((weighted / weightSum) * 100) / 100 : null,
    failed,
    default_model: "standard4",
    gpa,
    models: GPA_MODELS.map((m) => ({ key: m.key, name: m.name, scale: m.scale })),
  }
}
