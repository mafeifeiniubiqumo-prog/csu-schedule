// 纯本机数据门面：抓取、解析、存储、导出都在设备上完成
// 没有服务器模式，也不发 /api 请求
import { loadSnapshot, saveSnapshot, clearSnapshot, snapshotMeta } from "./core/localstore.js";
import { startInAppBrowserLogin, SSO_URL } from "./core/localapi.js";

/** 用户自己添加的日程（独立于教务快照，换机不迁移） */
function loadCustomEvents() {
  try {
    const list = JSON.parse(localStorage.getItem("zn_custom_events") || "[]");
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

/** 把本机快照 + 自定义日程推给 Android 桌面小组件（浏览器里静默跳过） */
export async function syncWidget() {
  const bridge = typeof window !== "undefined"
    ? window.Capacitor?.Plugins?.WidgetBridge : null;
  if (!bridge || typeof bridge.sync !== "function") return false;
  try {
    const base = loadSnapshot() || {};
    const custom = loadCustomEvents();
    const payload = custom.length ? { ...base, customEvents: custom } : base;
    await bridge.sync({ snapshot: JSON.stringify(payload) });
    return true;
  } catch {
    return false;
  }
}

function snap() {
  return loadSnapshot();
}

function weekView(courses, week) {
  return (courses || []).filter((c) => (c.weeks_list || []).includes(week));
}

function localSchedule(week) {
  const s = snap();
  if (!s) throw Object.assign(new Error("本机还没有数据，请先登录抓取"), { status: 404 });
  const courses = s.courses || [];
  const weeks = [...new Set(courses.flatMap((c) => c.weeks_list || []))].sort((a, b) => a - b);
  return {
    week,
    semester: s.semester?.current || "",
    first_monday: s.firstMonday || "",
    updated_at: s.savedAt,
    weeks,
    clock: s.clock || {},
    courses: weekView(courses, week),
    remarks: s.remarks || [],
  };
}

function need(message) {
  throw Object.assign(new Error(message), { status: 404 });
}

/** 真机环境自检：排查用 */
export function localEnv() {
  const cap = typeof window !== "undefined" ? window.Capacitor : null;
  const cordova = typeof window !== "undefined" ? window.cordova : null;
  return {
    native: !!(cap && (typeof cap.isNativePlatform === "function"
      ? cap.isNativePlatform()
      : cap.getPlatform && cap.getPlatform() !== "web")),
    capacitor: !!cap,
    platform: cap?.getPlatform ? cap.getPlatform() : "web",
    cordova: !!cordova,
    inAppBrowser: !!(cordova && cordova.InAppBrowser),
    userAgent: typeof navigator !== "undefined" ? navigator.userAgent : "",
  };
}

/** 本机登录：打开教务系统，登录后抓取并落盘 */
export function localLogin(handlers = {}) {
  return new Promise((resolve, reject) => {
    const env = localEnv();
    if (!env.cordova || !env.inAppBrowser) {
      reject(new Error(
        `当前环境打不开登录页（cordova=${env.cordova}, InAppBrowser=${env.inAppBrowser}）。` +
        "请确认装的是 APK 而不是浏览器打开。"));
      return;
    }
    const browser = startInAppBrowserLogin({
      onStatus: handlers.onStatus,
      onDone: (snapshot) => resolve(snapshot),
      onError: (e) => reject(e),
    });
    if (!browser) reject(new Error("InAppBrowser 启动失败"));
  });
}

const pad = (n) => String(n).padStart(2, "0");
function icsEscape(text) {
  return String(text || "")
    .replace(/\\/g, "\\\\")
    .replace(/;/g, "\\;")
    .replace(/,/g, "\\,")
    .replace(/\n/g, "\\n");
}

/** 从本机快照生成 ICS 文本（与服务端导出规则一致） */
export function buildIcs(snapshot = snap()) {
  if (!snapshot) need("本机还没有数据，请先登录抓取");
  const firstMonday = snapshot.firstMonday || snapshot.semester?.first_monday || "";
  const y = +firstMonday.slice(0, 4);
  const m = +firstMonday.slice(4, 6) - 1;
  const d = +firstMonday.slice(6, 8);
  const base = new Date(y, m, d);
  const clock = snapshot.clock || {};
  const courses = snapshot.courses || [];
  const stamp = new Date().toISOString().replace(/[-:]/g, "").split(".")[0] + "Z";
  const lines = [
    "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//csu-schedule//CN",
    "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:课表",
  ];
  let seq = 0;
  for (const c of courses) {
    const day = Number(c.day) || 0;
    const span = clock[c.sec];
    const weeks = c.weeks_list || [];
    if (day < 1 || day > 7 || !span || !weeks.length) continue;
    const [h1, m1] = span[0].split(":").map(Number);
    const [h2, m2] = span[1].split(":").map(Number);
    for (const week of weeks) {
      const date = new Date(base.getTime() + ((week - 1) * 7 + day - 1) * 86400000);
      seq += 1;
      const ymd = `${date.getFullYear()}${pad(date.getMonth() + 1)}${pad(date.getDate())}`;
      const hash = Math.abs(String(c.name + c.sec + week).split("").reduce(
        (a, ch) => (a * 31 + ch.charCodeAt(0)) % 100000000, 7));
      lines.push(
        "BEGIN:VEVENT",
        `UID:${seq}-${hash}@csu`,
        `DTSTAMP:${stamp}`,
        `DTSTART;TZID=Asia/Shanghai:${ymd}T${pad(h1)}${pad(m1)}00`,
        `DTEND;TZID=Asia/Shanghai:${ymd}T${pad(h2)}${pad(m2)}00`,
        `SUMMARY:${icsEscape(c.name)}`,
        `LOCATION:${icsEscape(c.room)}`,
        `DESCRIPTION:${icsEscape(c.teacher)} 第${week}周 ${icsEscape(c.sec)}节`,
        "END:VEVENT",
      );
    }
  }
  lines.push("END:VCALENDAR");
  return lines.join("\r\n");
}

export const data = {
  async me() {
    const s = snap();
    return { uid: "本机", campus_verified: !!s, count: (s?.courses || []).length };
  },

  async schedule(week) {
    return localSchedule(week);
  },

  async exams() {
    const s = snap();
    if (!s) need("本机还没有数据");
    return { count: (s.exams || []).length, exams: s.exams || [], updated_at: s.savedAt };
  },

  async grades() {
    const s = snap();
    if (!s) need("本机还没有数据");
    return {
      count: (s.grades || []).length,
      summary: s.gradeSummary || {},
      grades: s.grades || [],
      updated_at: s.savedAt,
    };
  },

  async levelExams() {
    const s = snap();
    if (!s) need("本机还没有数据");
    return { count: (s.levelExams || []).length, level_exams: s.levelExams || [] };
  },

  async clock() {
    const s = snap();
    return { blocks: s?.clock || {}, origin: "local" };
  },

  /** 刷新：重新登录抓取一次 */
  async refresh(handlers = {}) {
    const snapshot = await localLogin(handlers);
    return { ok: true, count: (snapshot.courses || []).length };
  },

  snapshotMeta,
  clearSnapshot,
  saveSnapshot,
  snapshot: () => loadSnapshot(),
  icsText: () => buildIcs(),
  syncWidget,

  /** 导出/导入 JSON（换机迁移用，不经过任何服务器） */
  exportJson() {
    return JSON.stringify(snap() || {}, null, 2);
  },
  importJson(text) {
    const parsed = JSON.parse(text);
    if (!parsed || !Array.isArray(parsed.courses)) throw new Error("不是有效的快照文件");
    return saveSnapshot(parsed);
  },

  ssoUrl: SSO_URL,
};
