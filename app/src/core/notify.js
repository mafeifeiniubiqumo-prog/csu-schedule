// 本地通知：把课表算成一串定时通知，交给 @capacitor/local-notifications
// 这个文件里的 buildSchedule 是纯函数，可以在 Node 里直接测
import * as P from "./parse.js";

const DAY_MS = 86400000;

/** 解析 'YYYYMMDD' 或 'YYYY-MM-DD' -> Date（本地时区） */
export function parseDay(text) {
  if (!text) return null;
  const t = String(text).replace(/-/g, "");
  if (t.length !== 8) return null;
  return new Date(+t.slice(0, 4), +t.slice(4, 6) - 1, +t.slice(6, 8));
}

/** 第 week 周 day(1..7) 的日期 */
export function dayOfWeekIn(firstMonday, week, day) {
  const base = parseDay(firstMonday);
  if (!base) return null;
  const d = new Date(base.getTime() + ((week - 1) * 7 + (day - 1)) * DAY_MS);
  d.setHours(0, 0, 0, 0);
  return d;
}

/** 把 '08:00' 应用到某天 */
export function atTime(date, hhmm) {
  if (!date || !hhmm) return null;
  const [h, m] = hhmm.split(":").map(Number);
  const d = new Date(date.getTime());
  d.setHours(h, m, 0, 0);
  return d;
}

/**
 * 生成未来 days 天内的通知计划
 * @param snapshot 本机快照（courses / clock / firstMonday）
 * @param opts { from, days, advance, onlyFuture }
 * @returns [{ id, title, body, at(ISO), when(Date), course }]
 */
export function buildSchedule(snapshot, opts = {}) {
  const from = opts.from ? new Date(opts.from) : new Date();
  const days = opts.days ?? 7;
  const advance = opts.advance ?? 15;
  const until = new Date(from.getTime() + days * DAY_MS);
  const firstMonday = snapshot?.firstMonday || snapshot?.semester?.first_monday;
  const clock = snapshot?.clock || {};
  const courses = snapshot?.courses || [];
  if (!firstMonday || !courses.length) return [];

  const out = []
  // 逐天扫：避免算周次时出错
  for (let offset = 0; offset < days; offset++) {
    const dayDate = new Date(from.getTime() + offset * DAY_MS);
    dayDate.setHours(0, 0, 0, 0);
    const monday = parseDay(firstMonday);
    if (!monday) break;
    const week = Math.floor((dayDate - monday) / (7 * DAY_MS)) + 1;
    if (week < 1) continue;
    const weekday = dayDate.getDay() === 0 ? 7 : dayDate.getDay();

    for (const c of courses) {
      if (Number(c.day) !== weekday) continue;
      if (!(c.weeks_list || []).includes(week)) continue;
      const span = clock[c.sec];
      if (!span) continue;
      const start = atTime(dayDate, span[0]);
      if (!start) continue;
      const when = new Date(start.getTime() - advance * 60000);
      if (when <= from || when > until) continue;
      out.push({
        id: out.length + 1,
        title: `${c.name}`,
        body: `${span[0]}-${span[1]} · ${c.room || '地点未填'}${c.teacher ? ' · ' + c.teacher : ''}`,
        at: when.toISOString(),
        when,
        week,
        course: c,
      });
    }
  }
  out.sort((a, b) => a.when - b.when)
  return out
}

/** 兼容 Capacitor LocalNotifications.schedule 的入参格式 */
export function toCapacitorNotifications(plan) {
  return plan.map((n, i) => ({
    id: 1000 + i,
    title: n.title,
    body: n.body,
    schedule: { at: n.when, allowWhileIdle: true },
    smallIcon: "ic_stat_icon",
    iconColor: "#0b6bcb",
    extra: { week: n.week, course: n.course?.name },
  }))
}

// ---------------------------------------------------------------- 真机调用
function plugin() {
  const cap = typeof window !== "undefined" ? window.Capacitor : null;
  const LN = cap?.Plugins?.LocalNotifications;
  if (!LN) throw new Error("需要 @capacitor/local-notifications（真机环境）");
  return LN;
}

export async function ensurePermission() {
  const LN = plugin();
  const status = await LN.checkPermissions();
  if (status.display === "granted") return true;
  const req = await LN.requestPermissions();
  return req.display === "granted";
}

/** 排未来 days 天的提醒；返回排了几条 */
export async function scheduleReminders(snapshot, opts = {}) {
  const LN = plugin();
  const ok = await ensurePermission();
  if (!ok) throw new Error("通知权限被拒绝，去系统设置里打开");
  // Capacitor 9 的 cancel({ notifications: [] }) 会报
  // "Must provide a notifications array as the notifications option."
  // 没有待发通知时用 cancelAll()，有则用带 id 的 cancel()。
  const pending = (await LN.getPending()).notifications || [];
  if (pending.length) {
    await LN.cancel({ notifications: pending.map((n) => ({ id: n.id })) });
  }
  const plan = buildSchedule(snapshot, opts);
  if (!plan.length) return 0;
  await LN.schedule({ notifications: toCapacitorNotifications(plan) });
  return plan.length;
}

export async function pendingCount() {
  try {
    const LN = plugin();
    const res = await LN.getPending();
    return (res.notifications || []).length;
  } catch {
    return 0;
  }
}

export async function cancelAll() {
  try {
    const LN = plugin();
    const res = await LN.getPending();
    const pending = res.notifications || [];
    if (pending.length) {
      await LN.cancel({ notifications: pending.map((n) => ({ id: n.id })) });
    } else {
      await LN.cancelAll();
    }
    return true;
  } catch {
    return false;
  }
}
