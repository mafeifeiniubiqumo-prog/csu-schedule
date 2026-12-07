# -*- coding: utf-8 -*-
"""真机同源抓取验证：把 app/src/core/campus.js 原样注入已登录页面，
证明手机端（WebView 内）自己就能抓 + 解析，不需要服务器。

    python scripts/verify_inapp_fetch.py [学号]
"""
import json
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from internal import config as C          # noqa: E402
from internal.campus import session       # noqa: E402

CAMPUS_SRC = (ROOT / "app" / "src" / "core" / "campus.js").read_text(encoding="utf-8")
PARSE_SRC = (ROOT / "app" / "src" / "core" / "parse.js").read_text(encoding="utf-8")


def as_iife(src):
    """把 ESM 版 parse.js 变成可直接 eval 的 IIFE"""
    stripped = "\n".join(
        line.replace("export function ", "function ")
            .replace("export const ", "const ")
            .replace("export ", "")
        for line in src.splitlines())
    return ("(function(){\n" + stripped + "\nreturn {parseKb, parseExams, parseGrades,"
            "parseLevelExams, parseSemester, parseClock, gradeSummary, expandWeeks};\n})()")


def main():
    uid = sys.argv[1] if len(sys.argv) > 1 else os.getenv("CSU_UID", "")
    if not uid:
        raise SystemExit("用法: python scripts/verify_inapp_fetch.py 学号"
                         "（或设置 CSU_UID 环境变量）")
    state = C.state_path(uid)
    if not state.exists():
        raise SystemExit(f"缺登录态 {state}，先跑 python cli.py login --uid {uid}")

    with sync_playwright() as pw:
        b = session.launch(pw, headless=True)
        ctx = b.new_context(storage_state=str(state), locale="zh-CN", user_agent=C.UA)
        page = ctx.new_page()

        page.goto(C.XSMAIN, wait_until="networkidle", timeout=60000)
        print("[*] 注入页面:", page.url)
        assert "csujwc" in page.url, "登录态失效，先重新 login"

        page.add_script_tag(content=CAMPUS_SRC)
        print("[*] campus.js 已注入，origin =", page.evaluate("location.origin"))

        raw = page.evaluate("async () => await CSULocal.fetchAll()")
        sizes = {
            "kb": len(raw["kb"]), "kbxx": len(raw["kbxx"]),
            "exams": len(raw["exams"]), "grades": len(raw["grades"]),
            "levels": len(raw["levels"]), "term": raw.get("semesterHint"),
            "clockBlocks": page.evaluate("() => Object.keys(CSULocal.DEFAULT_CLOCK.blocks).length"),
        }
        print("\n[同源抓取结果]")
        for k, v in sizes.items():
            print(f"   {k}: {v}")

        assert sizes["kb"] > 30000, f"课表太短: {sizes['kb']}"
        assert sizes["exams"] >= 1, "没抓到考试接口"
        assert sizes["grades"] > 5000, "没抓到成绩页"
        assert sizes["levels"] > 5000, "没抓到等级考试页"
        assert (sizes["term"] or "").count("-") == 2, f"学期识别失败: {sizes['term']}"

        # 再注入解析器，跑完整链路（抓 → 解析）
        flat = page.evaluate(
            """([raw, src]) => {
                const P = eval(src)
                const kb = P.parseKb(raw.kb)
                const exams = []
                for (const h of Object.values(raw.exams)) exams.push(...P.parseExams(h))
                const grades = P.parseGrades(raw.grades)
                const levels = P.parseLevelExams(raw.levels)
                const sem = P.parseSemester(raw.kb)
                const sum = P.gradeSummary(grades)
                return {
                  courses: kb.courses.length, remarks: kb.remarks.length,
                  exams: exams.length, grades: grades.length, levels: levels.length,
                  semester: sem.current, monday: sem.first_monday,
                  firstCourse: kb.courses[0] ? kb.courses[0].name : '',
                  gpa: sum.gpa,
                }
            }""",
            [raw, as_iife(PARSE_SRC)])

        print("\n[手机端解析结果]")
        for k, v in flat.items():
            print(f"   {k}: {v}")
        assert flat["courses"] == 22, f"课程数 {flat['courses']} != 22"
        assert flat["remarks"] == 3, f"备注数 {flat['remarks']} != 3"
        assert flat["exams"] >= 1
        assert flat["semester"] == "2026-2027-1", flat["semester"]
        assert flat["monday"] == "20260907", flat["monday"]
        assert set(flat["gpa"]) == {"standard4", "pku4", "pku_formula",
                                    "wes4", "uoft4", "linear5"}

        b.close()

    print("\n✓ 全部通过：WebView 内同源抓取 + 解析可用，全程不需要服务器")


if __name__ == "__main__":
    main()
