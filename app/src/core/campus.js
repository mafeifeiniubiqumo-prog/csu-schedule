// 在教务系统页面里（WebView 内，同源）抓数据 —— 不需要任何服务器
// 注入方式：WebView 加载到 xsMain.jsp 后，执行本文件源码，再调 CSULocal.fetchAll()
// 注意：作息页在 www.csu.edu.cn，跨源，所以这里用内置值兜底（见 DEFAULT_CLOCK）
(function (global) {
  const XHR = { "X-Requested-With": "XMLHttpRequest" };
  const FORM = { "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8" };
  const EXTRA = {};

  // 中南大学作息（2013 起执行，官网 常用信息→作息时间表）
  const DEFAULT_CLOCK = {
    sections: {
      1: ["08:00", "08:45"], 2: ["08:55", "09:40"],
      3: ["10:00", "10:45"], 4: ["10:55", "11:40"],
      5: ["14:00", "14:45"], 6: ["14:55", "15:40"],
      7: ["16:00", "16:45"], 8: ["16:55", "17:40"],
      9: ["19:00", "19:45"], 10: ["19:55", "20:40"],
    },
    blocks: {
      "01-02": ["08:00", "09:40"], "03-04": ["10:00", "11:40"],
      "05-06": ["14:00", "15:40"], "07-08": ["16:00", "17:40"],
      "09-10": ["19:00", "20:40"],
    },
    origin: "builtin",
  };

  async function post(path, body) {
    const res = await fetch(path, {
      method: "POST",
      credentials: "include",
      headers: { ...FORM, ...XHR, ...EXTRA },
      body: new URLSearchParams(body || {}).toString(),
    });
    if (!res.ok) throw new Error(`POST ${path} -> ${res.status}`);
    return await res.text();
  }

  async function get(path) {
    const res = await fetch(path, {
      method: "GET",
      credentials: "include",
      headers: { ...XHR, ...EXTRA },
    });
    if (!res.ok) throw new Error(`GET ${path} -> ${res.status}`);
    return await res.text()
  }

  async function fetchKb(xnm, xqm) {
    const body = { kzlx: "ck" };
    if (xnm) body.xnm = String(xnm);
    if (xqm) body.xqm = String(xqm);
    const html = await post("/jsxsd/xskb/xskb_list.do", body);
    return /kbcontent|kbtable/i.test(html) ? html : "";
  }

  const fetchKbxx = async () => {
    try {
      const t = (await get("/jsxsd/kbxx/getKbxx.do")).trim();
      return t.startsWith("[") ? t : "";
    } catch { return "" }
  }

  const fetchExams = async (xnxqid, xqlb) => {
    const labels = { "1": "期初", "2": "期中", "3": "期末" };
    try {
      const html = await post("/jsxsd/xsks/xsksap_list", {
        xnxqid: xnxqid, xqlb: String(xqlb), xqlbmc: labels[String(xqlb)] || "",
      });
      return /dataList|课程名称/.test(html) ? html : "";
    } catch { return "" }
  }

  const fetchGrades = async (xnxq01id = "") => {
    try {
      const html = await post("/jsxsd/kscj/cjcx_list", {
        xnxq01id: xnxq01id, sfxsdym: "on",
      });
      return /dataList/.test(html) ? html : "";
    } catch { return "" }
  }

  const fetchLevels = async () => {
    try {
      const html = await get("/jsxsd/kscj/djkscj_list");
      return /考级课程|dataList/.test(html) ? html : "";
    } catch { return "" }
  }

  /** 一次抓齐（全部在 WebView 内同源完成，数据不出手机） */
  async function fetchAll(opts) {
    const o = opts || {};
    const kb = await fetchKb(o.xnm, o.xqm);
    if (!kb) throw new Error("课表接口没返回内容，可能登录态已过期");
    const result = { kb, kbxx: await fetchKbxx(), exams: {}, grades: "", levels: "" };

    const m = kb.match(/<select[^>]*id=["']xnxq01id["'][^>]*>([\s\S]*?)<\/select>/i);
    let term = o.xnxqid || "";
    if (!term && m) {
      const sel = m[1].match(/<option[^>]*value=["']([^"']+)["'][^>]*selected/i);
      term = sel ? sel[1] : "";
    }
    for (const stage of ["3", "2"]) {
      const html = await fetchExams(term, stage);
      if (html) result.exams[stage] = html;
    }
    result.grades = await fetchGrades(o.xnxq01id || "");
    result.levels = await fetchLevels();
    result.semesterHint = term;
    return result;
  }

  global.CSULocal = {
    DEFAULT_CLOCK,
    fetchAll,
    fetchKb,
    fetchKbxx,
    fetchExams,
    fetchGrades,
    fetchLevels,
    setHeader(k, v) { EXTRA[k] = v },
  };
})(typeof window !== "undefined" ? window : globalThis);
