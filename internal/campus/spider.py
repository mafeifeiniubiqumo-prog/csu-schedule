# -*- coding: utf-8 -*-
"""抓取编排：一次调用 = 一次真实登录 + 真实抓取（不读任何既定数据）

同步实现放在 ``collect_sync``，异步包装给 FastAPI 用（跑在线程池里）。
"""
import asyncio

from playwright.sync_api import sync_playwright

from internal import config as C
from internal.campus import clock, parser as P, session
from internal.campus.session import launch, open_session  # noqa: F401


def collect_sync(uid, username=None, password=None, xnm=None, xqm=None,
                 refresh_clock=False):
    """返回 {ok, courses, remarks, semester, first_monday, clock, raw_html, sources}"""
    state_file = C.state_path(uid)
    with sync_playwright() as pw:
        browser, ctx, page = open_session(
            pw, state_file, headless=True,
            username=username, password=password)
        try:
            html, path = session.fetch_kb(ctx, xnm, xqm)
            if not html:
                return {"ok": False, "error": "课表接口没返回 kbcontent"}
            kbxx = session.fetch_kbxx(ctx)
            ctx.storage_state(path=str(state_file))

            sem = P.parse_semester_info(html)
            parsed = P.parse_all(html)
            courses = parsed["courses"]
            sources = {"kb_html": path}
            if kbxx:
                extra = P.parse_kbxx(kbxx)
                courses, added = P.merge_courses(courses, extra)
                sources["kbxx"] = C.KBXX_PATH
                sources["kbxx_added"] = added
            if not courses:
                return {"ok": False, "error": "课表解析为空"}

            clock_info = clock.get_clock(force=refresh_clock)

            # 考试安排：默认抓期末+期中
            exams = []
            exam_found = {}
            xnxqid = sem.get("current") or ""
            if xnxqid:
                for stage in C.EXAM_STAGES:
                    exam_html = session.fetch_exams(ctx, xnxqid, stage)
                    if not exam_html:
                        continue
                    got = P.parse_exams(exam_html)
                    if got:
                        exam_found[stage] = len(got)
                        exams.extend(got)
            exams = P.dedupe(exams, keys=("name", "date", "start", "stage", "room"))
            exams.sort(key=lambda e: (e.get("date") or "9999-12-31",
                                      e.get("start") or "99:99"))
            if exam_found:
                sources["exam"] = exam_found

            # 有效成绩（全部学期）
            grades = []
            grade_html = session.fetch_grades(ctx, "")
            if grade_html:
                grades = P.parse_grades(grade_html)
                sources["grades"] = len(grades)

            # 等级考试成绩
            level_exams = []
            level_html = session.fetch_level_exams(ctx)
            if level_html:
                level_exams = P.parse_level_exams(level_html)
                sources["level_exams"] = len(level_exams)

            return {
                "ok": True,
                "courses": courses,
                "remarks": parsed["remarks"],
                "semester": sem,
                "first_monday": sem.get("first_monday", ""),
                "clock": clock_info,
                "exams": exams,
                "grades": grades,
                "grade_summary": P.grade_summary(grades),
                "level_exams": level_exams,
                "raw_html": html,
                "sources": sources,
            }
        finally:
            browser.close()


async def collect(uid, username=None, password=None, xnm=None, xqm=None,
                  refresh_clock=False):
    return await asyncio.to_thread(collect_sync, uid, username, password,
                                   xnm, xqm, refresh_clock)


async def refresh_clock():
    return await asyncio.to_thread(clock.get_clock, True)
