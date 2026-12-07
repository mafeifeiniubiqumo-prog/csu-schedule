# -*- coding: utf-8 -*-
"""校园会话层：统一身份认证（CAS）登录 + 教务接口调用

全程用真实浏览器内核，密码只在内存里过一遍，不落盘、不入库。
"""
from playwright.sync_api import sync_playwright

from internal import config as C


def launch(pw, headless=True):
    return pw.chromium.launch(
        headless=headless,
        args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
    )


def is_logged(page) -> bool:
    url = page.url.lower()
    return "authserver" not in url and "csujwc" in url


def first_selector(page, selectors):
    for sel in selectors:
        try:
            loc = page.locator(sel)
            if loc.count() and loc.first.is_visible():
                return sel
        except Exception:
            continue
    return None


def switch_pwd_tab(page):
    """CAS 默认显示扫码登录，必须先切到账号密码模式"""
    if page.locator("input[type='password']").count():
        return True
    for text in C.TAB_TEXTS:
        loc = page.get_by_text(text, exact=False)
        for i in range(min(loc.count(), 3)):
            try:
                loc.nth(i).click(timeout=2500)
                page.wait_for_timeout(900)
                if page.locator("input[type='password']").count():
                    return True
            except Exception:
                continue
    return False


def open_session(pw, state_file, headless=True, interactive=False,
                 username=None, password=None):
    """返回 (browser, context, page)；有登录态就复用"""
    from pathlib import Path

    state_file = Path(state_file)

    if state_file.exists():
        browser = launch(pw, headless)
        ctx = browser.new_context(storage_state=str(state_file),
                                  locale="zh-CN", user_agent=C.UA)
        page = ctx.new_page()
        try:
            page.goto(C.SSO, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(2500)
            if is_logged(page):
                return browser, ctx, page
        except Exception:
            pass
        browser.close()

    browser = launch(pw, headless)
    ctx = browser.new_context(locale="zh-CN", user_agent=C.UA,
                              viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.goto(C.SSO, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(5000)
    switch_pwd_tab(page)

    if interactive:
        print(">>> 请在弹出的浏览器里手动登录，进到教务首页后回来按回车")
        input()
        if not is_logged(page):
            raise RuntimeError(f"手动登录后仍停在认证页: {page.url}")
        ctx.storage_state(path=str(state_file))
        return browser, ctx, page

    if not username:
        username = input("学号: ").strip()
    if not password:
        password = input("密码: ").strip()

    user_sel = first_selector(page, C.USER_SELS)
    pwd_sel = first_selector(page, C.PWD_SELS)
    btn_sel = first_selector(page, C.BTN_SELS)
    if not (user_sel and pwd_sel and btn_sel):
        raise RuntimeError(
            f"选择器没命中 user={user_sel} pwd={pwd_sel} btn={btn_sel}，"
            "先跑 python cli.py probe 看真实 DOM")

    page.fill(user_sel, username)
    page.fill(pwd_sel, password)
    page.click(btn_sel, no_wait_after=True)

    for _ in range(60):
        page.wait_for_timeout(1000)
        if is_logged(page):
            break
        body = page.text_content("body") or ""
        hit = [w for w in C.ERR_WORDS if w in body]
        if hit:
            raise RuntimeError(f"登录被拒: {hit[:3]}")

    if not is_logged(page):
        raise RuntimeError(f"没登录成功，当前URL={page.url}")
    ctx.storage_state(path=str(state_file))
    return browser, ctx, page


def fetch_kb(ctx, xnm=None, xqm=None):
    """强智课表接口（HTML，信息最全）；不传学期则返回当前学期"""
    form = {"kzlx": "ck"}
    if xnm:
        form["xnm"] = str(xnm)
    if xqm:
        form["xqm"] = str(xqm)
    for path in C.KB_PATHS:
        try:
            resp = ctx.request.post(
                C.HOME + path, form=form,
                headers={"Referer": C.XSMAIN,
                         "X-Requested-With": "XMLHttpRequest"},
            )
            body = resp.text()
            if "kbcontent" in body or "kbtable" in body:
                return body, path
        except Exception:
            continue
    return "", ""


def fetch_kbxx(ctx):
    """getKbxx.do：类 JSON，作为补充源"""
    try:
        resp = ctx.request.get(C.HOME + C.KBXX_PATH)
        body = resp.text().strip()
        if body.startswith("["):
            return body
    except Exception:
        pass
    return ""


def fetch_level_exams(ctx):
    """等级考试成绩（四六级 / 计算机等级 / 普通话 …）"""
    for method in ("get", "post"):
        try:
            if method == "get":
                resp = ctx.request.get(C.HOME + C.LEVEL_PATH)
            else:
                resp = ctx.request.post(C.HOME + C.LEVEL_PATH, form={},
                                        headers={"Referer": C.HOME + C.LEVEL_PATH})
            body = resp.text()
            if body and "djkscj" in body.lower() or "考级课程" in body:
                return body
        except Exception:
            continue
    return ""


def fetch_grades(ctx, xnxq01id=""):
    """有效成绩查询：POST /jsxsd/kscj/cjcx_list，xnxq01id 为空表示全部学期"""
    try:
        resp = ctx.request.post(
            C.HOME + C.GRADE_LIST_PATH,
            form={"xnxq01id": xnxq01id, "sfxsdym": "on"},
            headers={"Referer": C.HOME + C.GRADE_QUERY_PATH,
                     "X-Requested-With": "XMLHttpRequest"},
        )
        body = resp.text()
        if body and "dataList" in body:
            return body
    except Exception:
        pass
    return ""


def fetch_exams(ctx, xnxqid, xqlb="3"):
    """考试安排：POST /jsxsd/xsks/xsksap_list

    xqlb: 1=期初 2=期中 3=期末；xnxqid 形如 2026-2027-1
    """
    label = C.EXAM_STAGE_LABELS.get(str(xqlb), "")
    form = {"xnxqid": xnxqid, "xqlb": str(xqlb), "xqlbmc": label}
    try:
        resp = ctx.request.post(
            C.HOME + C.EXAM_LIST_PATH, form=form,
            headers={"Referer": C.HOME + C.EXAM_QUERY_PATH,
                     "X-Requested-With": "XMLHttpRequest"},
        )
        body = resp.text()
        if body and ("dataList" in body or "课程名称" in body):
            return body
    except Exception:
        pass
    return ""
