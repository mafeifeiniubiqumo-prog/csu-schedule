// 纯 Node 验证：用真实抓下来的 HTML 跑 JS 解析器，结果必须和 Python 版一致
//   node scripts/verify_core_js.mjs
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import * as P from "../app/src/core/parse.js";

const root = join(dirname(fileURLToPath(import.meta.url)), "..")
const read = (f) => readFileSync(join(root, "data", f), "utf8")
const ok = (msg) => console.log("  ✓ " + msg)

let failed = 0
const check = (cond, msg) => {
  if (cond) return ok(msg)
  failed += 1
  console.log("  ✗ " + msg)
}

// ---------- 课表
const kb = P.parseKb(read("kb_2026-2027-1.html"))
console.log(`\n课表：${kb.courses.length} 门课，${kb.remarks.length} 条备注`)
for (const c of kb.courses.slice(0, 3)) {
  console.log(`  周${c.day} ${c.sec} ${c.name} ${c.weeks} ${c.room}`)
}
check(kb.courses.length === 22, `课程数 = ${kb.courses.length}（应为 22）`)
check(kb.remarks.length === 3, `备注数 = ${kb.remarks.length}（应为 3）`)

const math = kb.courses.find((c) => c.name === "高等数学D")
check(!!math, "找到「高等数学D」")
check(math && math.day === 3 && math.sec === "01-02", `高数 星期/节次 = ${math?.day}/${math?.sec}`)
check(math && math.weeks_list.join(",") === "9,10,11,12,13,14,15,16", `高数周次 = ${math?.weeks_list}`)
check(math && math.teacher.includes("运东方"), `高数教师 = ${math?.teacher}`)

const pe = kb.courses.find((c) => c.name === "体育（一）")
check(pe && pe.day === 2 && pe.sec === "05-06", `体育 = 周${pe?.day} ${pe?.sec}`)

const xmt = kb.courses.filter((c) => c.name === "新媒体与社会")
check(xmt.length === 8, `新媒体与社会 8 个安排（实际 ${xmt.length}）`)

// ---------- 学期
const sem = P.parseSemester(read("kb_2026-2027-1.html"))
console.log(`\n学期：${sem.current} 第一周 ${sem.first_week_start} 周一 ${sem.first_monday}`)
check(sem.current === "2026-2027-1", `当前学期 = ${sem.current}`)
check(sem.first_monday === "20260907", `第一周周一 = ${sem.first_monday}`)
check(sem.options.length >= 4, `可选学期 ${sem.options.length} 个`)

// ---------- 考试
const exams = P.parseExams(read("exam_list_2026-2027-1_3.html"))
console.log(`\n考试：${exams.length} 场`)
for (const e of exams) console.log(`  ${e.date} ${e.start}-${e.end} ${e.name} @ ${e.room} 座${e.seat}`)
check(exams.length === 1, `考试数 = ${exams.length}（应为 1）`)
const exam = exams[0]
check(!!exam && exam.name === "大学计算机基础", "考试课程名")
check(!!exam && exam.date === "2027-01-17" && exam.start === "10:00" && exam.end === "11:30",
  `考试时间 = ${exam?.date} ${exam?.start}-${exam?.end}`)
check(!!exam && exam.seat === "46", `座位号 = ${exam?.seat}`)

// ---------- 成绩（真实：还没出）
const gradesReal = P.parseGrades(read("grade_本学期.html"))
console.log(`\n成绩（真实）：${gradesReal.length} 门`)
check(gradesReal.length === 0, `真实成绩为空（实际 ${gradesReal.length}）`)

// ---------- 等级考试（真实：还没考）
const levelReal = P.parseLevelExams(read("level_probe.html"))
console.log(`等级考试（真实）：${levelReal.length} 条`)
check(levelReal.length === 0, `真实等级考试为空（实际 ${levelReal.length}）`)

// ---------- 成绩解析：样例（与 Python 测试同一份数据）
const gradeSample = `<table id="dataList">
<tr><td></td><td>序号</td><td>初修学期</td><td>获得学期</td><td>课程</td><td>成绩</td><td>学分</td><td>课程属性</td><td>课程性质</td><td>获得方式</td></tr>
<tr><td></td><td>1</td><td>2026-2027-1</td><td>2026-2027-1</td><td>军事理论</td><td>92</td><td>2.0</td><td>必修</td><td>理论课</td><td>正常</td></tr>
<tr><td></td><td>2</td><td>2026-2027-1</td><td>2026-2027-1</td><td>体育（一）</td><td>优秀</td><td>1.0</td><td>必修</td><td>实践课</td><td>正常</td></tr>
<tr><td></td><td>3</td><td>2026-2027-1</td><td>2026-2027-1</td><td>大学计算机基础</td><td>58</td><td>3.0</td><td>必修</td><td>理论课</td><td>正常</td></tr>
</table>`
const grades = P.parseGrades(gradeSample)
console.log(`\n成绩（样例）：${grades.length} 门`)
check(grades.length === 3, `样例成绩数 = ${grades.length}`)
check(grades[1].score_num === 95, `优秀 → ${grades[1].score_num}（应 95）`)

const sum = P.gradeSummary(grades)
console.log(`  汇总：${JSON.stringify({ count: sum.count, credits: sum.credits, average: sum.average, failed: sum.failed })}`)
console.log(`  GPA：${JSON.stringify(sum.gpa)}`)
check(sum.credits === 6 && sum.failed === 1 && sum.average === 75.5, "汇总与 Python 版一致")
// (92*2 + 95*1 + 58*3)/6 = 75.5；标准4 = (4*2+4*1+0)/6 = 2.0
check(sum.gpa.standard4 === 2, `标准4 GPA = ${sum.gpa.standard4}（应 2）`)
check(sum.gpa.pku4 === 2, `北大 GPA = ${sum.gpa.pku4}（应 2）`)

// ---------- 等级考试样例
const levelSample = `<table id="dataList">
<tr><td>序号</td><td>考级课程(等级)</td><td colspan="3">分数类成绩</td><td colspan="3">等级类成绩</td><td>考级时间</td></tr>
<tr><td></td><td></td><td>笔试</td><td>机试</td><td>总成绩</td><td>笔试</td><td>机试</td><td>总成绩</td><td></td></tr>
<tr><td>1</td><td>英语四级</td><td>480</td><td></td><td>480</td><td>B</td><td></td><td>B</td><td>2026-12-12</td></tr>
</table>`
const levels = P.parseLevelExams(levelSample)
console.log(`等级考试（样例）：${levels.length} 条`)
check(levels.length === 1 && levels[0].name === "英语四级" && levels[0].score_total === "480",
  "等级考试解析")

// ---------- 作息时间（学校官网作息页的结构）
const clock = P.parseClock(read("clock_sample.html"))
const blockKeys = Object.keys(clock.blocks)
console.log(`\n作息：${blockKeys.length} 个大节 ${JSON.stringify(clock.blocks["01-02"])}`)
check(blockKeys.length >= 5, `大节数 = ${blockKeys.length}`)
check(clock.blocks["01-02"]?.[0] === "08:00" && clock.blocks["01-02"]?.[1] === "09:40",
  "01-02 = 08:00-09:40")

console.log(failed ? `\n✗ ${failed} 项不通过` : "\n✓ 全部通过（JS 解析器与 Python 版结果一致）")
process.exit(failed ? 1 : 0)
