// 本地通知排期自测：纯函数，不需要真机
//   node scripts/verify_notify.mjs
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { buildSchedule, toCapacitorNotifications, dayOfWeekIn } from "../app/src/core/notify.js";

const root = join(dirname(fileURLToPath(import.meta.url)), "..")
const snap = JSON.parse(readFileSync(join(root, "data", "local_snapshot.json"), "utf8"))

let failed = 0
const check = (cond, msg) => {
  if (cond) console.log("  ✓ " + msg)
  else { failed++; console.log("  ✗ " + msg) }
}

console.log(`快照：${snap.courses.length} 门课，第一周周一 ${snap.firstMonday}`)

// 从第 3 周周一 00:00 开始算 7 天
const from = dayOfWeekIn(snap.firstMonday, 3, 1)
console.log(`起点：${from.toDateString()}（第 3 周周一）`)

const plan = buildSchedule(snap, { from, days: 7, advance: 15 })
console.log(`\n排期 ${plan.length} 条：`)
for (const n of plan.slice(0, 6)) {
  console.log(`  ${n.when.toLocaleString("zh-CN", { hour12: false })}  ${n.title}  ${n.body}`)
}

check(plan.length > 0, "排到提醒")
check(plan.every((n) => n.when > from), "全部在未来")
check(plan.every((n, i) => i === 0 || plan[i - 1].when <= n.when), "按时间升序")

// 每条都应该是某节课开始前 15 分钟
for (const n of plan) {
  const start = new Date(n.when.getTime() + 15 * 60000)
  const span = snap.clock[n.course.sec]
  const hhmm = `${String(start.getHours()).padStart(2, "0")}:${String(start.getMinutes()).padStart(2, "0")}`
  if (hhmm !== span[0]) {
    check(false, `提前量不对: ${n.title} 算成 ${hhmm} 应为 ${span[0]}`)
  }
}
check(true, "每条都在上课前 15 分钟")

// 第 3 周（2026-09-21 起）应该只有 weeks_list 含 3 的课
const week3 = plan.filter((n) => n.week === 3)
check(week3.length > 0, `第 3 周有 ${week3.length} 条`)
check(week3.every((n) => n.course.weeks_list.includes(3)), "第 3 周课程周次正确")

// 高数 9-16 周，第 3 周不该出现
check(!plan.some((n) => n.title === "高等数学D"), "高数（9-16 周）第 3 周不排")

// 换成第 10 周，应出现高数
const from10 = dayOfWeekIn(snap.firstMonday, 10, 1)
const plan10 = buildSchedule(snap, { from: from10, days: 7, advance: 30 })
check(plan10.some((n) => n.title === "高等数学D"), "第 10 周排到了高数")
const math = plan10.find((n) => n.title === "高等数学D")
check(math && math.when.getMinutes() === 30, `提前 30 分钟 -> ${math?.when.toTimeString().slice(0, 5)}`)

// 转成 Capacitor 入参
const payload = toCapacitorNotifications(plan)
check(payload.length === plan.length, "转 Capacitor 格式条数一致")
check(payload.every((n, i) => n.id === 1000 + i && n.schedule.at instanceof Date),
  "每条都有 id 与 Date 时间")
check(payload.every((n) => n.schedule.allowWhileIdle === true), "允许休眠唤醒投递")

// 空数据不炸
check(buildSchedule({}, {}) .length === 0, "空快照返回空")
check(buildSchedule(snap, { from, days: 0 }).length === 0, "0 天返回空")

console.log(failed ? `\n✗ ${failed} 项不通过` : "\n✓ 全部通过：本地通知排期正确")
process.exit(failed ? 1 : 0)
