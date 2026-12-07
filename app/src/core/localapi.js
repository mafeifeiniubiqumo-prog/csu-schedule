// 手机本地模式：没有服务器，所有抓取/解析/存储都在设备上完成
//
// 流程
//   1. 用 Cordova InAppBrowser 打开统一身份认证（账号密码只进学校服务器）
//   2. 登录成功落到 csujwc 首页后，InAppBrowser 的 loadstop 事件触发
//   3. executeScript 注入 campus.js 源码 + 调用 CSULocal.fetchAll()
//   4. 结果通过 executeScript 回调传回主 WebView
//   5. buildFromRaw() 解析成结构化数据并写进本机 localStorage
//
// 这个文件里 buildFromRaw 是纯函数，可以直接在 Node 里测
import * as P from "./parse.js";
import { saveSnapshot, loadSnapshot, clearSnapshot, snapshotMeta } from "./localstore.js";

export const SSO_URL = "http://csujwc.its.csu.edu.cn/sso.jsp";

/** 把抓回来的原始 HTML 解析成完整快照（纯函数，无副作用） */
export function buildFromRaw(raw, clock) {
  const kb = P.parseKb(raw.kb || "");
  if (!kb.courses.length) throw new Error("课表解析为空，可能登录态失效");

  const sem = P.parseSemester(raw.kb || "");
  const exams = [];
  for (const html of Object.values(raw.exams || {})) {
    exams.push(...P.parseExams(html));
  }
  exams.sort((a, b) =>
    (a.date + (a.start || "")).localeCompare(b.date + (b.start || "")));

  const grades = P.parseGrades(raw.grades || "");
  const levelExams = P.parseLevelExams(raw.levels || "");
  const clockInfo = clock || raw.clock || null;

  return {
    courses: kb.courses,
    remarks: kb.remarks,
    semester: sem,
    firstMonday: sem.first_monday,
    clock: clockInfo ? clockInfo.blocks : {},
    clockSections: clockInfo ? clockInfo.sections : {},
    exams,
    grades,
    gradeSummary: P.gradeSummary(grades),
    levelExams,
    sources: {
      kb: (raw.kb || "").length,
      kbxx: (raw.kbxx || "").length,
      exams: Object.keys(raw.exams || {}).length,
      grades: (raw.grades || "").length,
      levels: (raw.levels || "").length,
    },
  };
}

/** 抓取并落盘（供 App 调用；raw 由 InAppBrowser 注入脚本拿回） */
export function syncFromRaw(raw) {
  const clock = (typeof window !== "undefined" && window.CSULocal && window.CSULocal.DEFAULT_CLOCK)
    || DEFAULT_CLOCK_FALLBACK;
  const data = buildFromRaw(raw, clock);
  return saveSnapshot(data);
}

const DEFAULT_CLOCK_FALLBACK = {
  sections: { 1: ["08:00", "08:45"], 2: ["08:55", "09:40"], 3: ["10:00", "10:45"],
    4: ["10:55", "11:40"], 5: ["14:00", "14:45"], 6: ["14:55", "15:40"],
    7: ["16:00", "16:45"], 8: ["16:55", "17:40"], 9: ["19:00", "19:45"],
    10: ["19:55", "20:40"] },
  blocks: { "01-02": ["08:00", "09:40"], "03-04": ["10:00", "11:40"],
    "05-06": ["14:00", "15:40"], "07-08": ["16:00", "17:40"],
    "09-10": ["19:00", "20:40"] },
  origin: "builtin",
};

/** 必须是教务首页，不能用正则匹配整条 URL：
 * CAS 登录页的 service 参数里就带着 csujwc.its.csu.edu.cn，会误命中。 */
function isCampusHome(rawUrl) {
  try {
    const u = new URL(rawUrl, SSO_URL);
    return u.hostname.toLowerCase() === "csujwc.its.csu.edu.cn" &&
      /^\/jsxsd\//.test(u.pathname) &&
      !/sso\.jsp$/i.test(u.pathname);
  } catch {
    return false;
  }
}

/** InAppBrowser 登录 + 抓取（只在真机里跑，Node 里不会执行） */
export function startInAppBrowserLogin({ onStatus, onDone, onError } = {}) {
  const status = (t) => { try { onStatus && onStatus(t) } catch {} };
  const fail = (e) => { try { onError && onError(e instanceof Error ? e : new Error(String(e))) } catch {} };

  const cordova = typeof window !== "undefined" ? window.cordova : null;
  if (!cordova || !cordova.InAppBrowser) {
    fail("没有 InAppBrowser 插件（需要在 APK 里运行）");
    return null;
  }

  status("正在打开教务系统登录页…");
  const browser = cordova.InAppBrowser.open(
    SSO_URL, "_blank", "location=no,clearcache=no,clearsessioncache=no");

  let finished = false;
  let fetching = false;
  let fetchTimer = null;

  const finish = (fn, arg) => {
    if (finished) return;
    finished = true;
    clearTimeout(timer);
    if (fetchTimer) clearInterval(fetchTimer);
    try { browser.close(); } catch {}
    fn(arg);
  };

  const handleResult = (payload) => {
    if (finished || !payload || payload.tag !== "csu-fetch") return;
    if (!payload.ok) {
      const msg = payload.error || "抓取失败";
      finish(fail, msg.includes("登录") ? msg
        : msg + "（可能登录态没生效，回 App 再点一次）");
      return;
    }
    status("正在解析…");
    try {
      const snapshot = syncFromRaw(payload.raw);
      finish(() => onDone && onDone(snapshot), snapshot);
    } catch (e) {
      finish(fail, "解析失败：" + (e.message || e));
    }
  };

  // 3 分钟没登录成功就放人
  const timer = setTimeout(() => {
    finish(fail, "登录超时：3 分钟内没检测到进入教务首页，重试一次试试");
  }, 180000);

  // InAppBrowser 的 executeScript 会把 Promise 序列化成 {}，
  // 所以异步抓取结果必须走 message 通道回传，不能放在 executeScript 回调里。
  browser.addEventListener("message", (event) => {
    let data = event && event.data;
    if (typeof data === "string") {
      try { data = JSON.parse(data); } catch { return; }
    }
    handleResult(data);
  });

  browser.addEventListener("loadstart", (e) => {
    const url = e.url || "";
    if (/authserver/i.test(url)) status("请在页面里输入学号密码…");
  });

  browser.addEventListener("loadstop", (event) => {
    if (fetching || finished) return;
    if (!isCampusHome(event.url || "")) return;

    fetching = true;
    status("已登录，正在抓取课表…");
    const src = window.__CSU_LOCAL_SOURCE__ || "";
    if (!src) {
      finish(fail, "抓取脚本没打进包里（构建时漏了 campus.js）");
      return;
    }

    // 注入脚本：抓取完成后同时写 window 变量（轮询兜底）并发 message（主通道）
    const runner = `(function(){
  function send(p) {
    p.tag = 'csu-fetch';
    var text = JSON.stringify(p);
    try { window.__CSU_FETCH_RESULT__ = text; } catch (e) {}
    try {
      if (window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.cordova_iab) {
        window.webkit.messageHandlers.cordova_iab.postMessage(text);
      } else if (window.cordova_iab && window.cordova_iab.postMessage) {
        window.cordova_iab.postMessage(text);
      }
    } catch (e) {}
  }
  if (!window.CSULocal) {
    send({ ok: false, error: '注入失败：CSULocal 未定义' });
    return;
  }
  window.CSULocal.fetchAll().then(function (r) {
    send({ ok: true, raw: r });
  }).catch(function (e) {
    send({ ok: false, error: String(e && e.message || e) });
  });
})();`;
    browser.executeScript({ code: src + "\n" + runner });

    // postMessage 通道不可用时，轮询页面里的结果变量兜底
    let tries = 0;
    fetchTimer = setInterval(() => {
      if (finished) { clearInterval(fetchTimer); return; }
      browser.executeScript({ code: "window.__CSU_FETCH_RESULT__ || ''" }, (results) => {
        if (finished) return;
        const raw = Array.isArray(results) ? results[0] : results;
        if (!raw || typeof raw !== "string") return;
        let payload = null;
        try { payload = JSON.parse(raw); } catch { return; }
        handleResult(payload);
      });
      if (++tries > 240) {
        clearInterval(fetchTimer);
        finish(fail, "抓取超时：教务接口迟迟没返回，请重试");
      }
    }, 500);
  });

  browser.addEventListener("exit", () => {
    if (!finished) {
      finished = true;
      clearTimeout(timer);
      if (fetchTimer) clearInterval(fetchTimer);
      fail("已取消登录");
    }
  });

  browser.addEventListener("loaderror", (e) => {
    // 资源级错误（图片/统计脚本等）也会触发，不能因此关掉登录页
    if (!finished && !fetching) {
      status("页面加载出错：" + (e.message || "网络不通") + "，请检查网络后重试");
    }
  });

  return browser;
}

export { loadSnapshot, clearSnapshot, snapshotMeta };
