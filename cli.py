# -*- coding: utf-8 -*-
"""命令行工具（服务器和本地都能用）

用法:
  python cli.py probe                                     # 探测登录页 DOM
  python cli.py login  --uid 8208xxxx                     # 手动登录一次存登录态
  python cli.py login  --uid 8208xxxx --user .. --password ..
  python cli.py fetch  --uid 8208xxxx                     # 当前学期，自动学期/开学日期/作息
  python cli.py fetch  --uid 8208xxxx --xnm 2026 --xqm 3
  python cli.py export --uid 8208xxxx
  python cli.py clock  --force                            # 只抓作息时间
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from playwright.sync_api import sync_playwright   # noqa: E402

from internal import config as C                  # noqa: E402
from internal.calendar import exporter as E       # noqa: E402
from internal.campus import clock, parser as P, session, spider  # noqa: E402


# ---------------------------------------------------------------- probe
def do_probe(pw, args):
    browser = session.launch(pw, headless=False)
    ctx = browser.new_context(locale="zh-CN", user_agent=C.UA,
                              viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.goto(C.SSO, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(6000)
    print("[URL]", page.url)
    print("[TITLE]", page.title())

    tabs = page.evaluate("""() => [...document.querySelectorAll('a,div,span,li,button')]
        .filter(e => /登录|登陆|密码|扫码|账号/.test((e.innerText||'').trim()))
        .slice(0,40)
        .map(e => ({tag:e.tagName, cls:(e.className||'').toString().slice(0,60),
                    id:e.id, txt:(e.innerText||'').trim().slice(0,16)}))""")
    print("[TABS]\n" + json.dumps(tabs, ensure_ascii=False, indent=1))

    session.switch_pwd_tab(page)
    form = page.evaluate("""() => {
      const f = document.querySelector('form');
      return {
        action: f ? f.action : null,
        inputs: [...document.querySelectorAll('input')].map(e => ({
          id:e.id, name:e.name, type:e.type, ph:e.placeholder,
          cls:(e.className||'').toString().slice(0,50)}))
      };
    }""")
    print("[FORM]\n" + json.dumps(form, ensure_ascii=False, indent=1))
    try:
        page.screenshot(path=str(C.DATA / "cas_login.png"), full_page=True)
        print(f"[*] 截图 -> {C.DATA / 'cas_login.png'}")
    except Exception:
        pass

    print("\n>>> 手动登录一次，进到教务首页后回这里按回车")
    input()
    if session.is_logged(page):
        uid = input("给这个登录态起个标识(学号): ").strip()
        if uid:
            ctx.storage_state(path=str(C.state_path(uid)))
            print(f"[*] 已保存 -> {C.state_path(uid)}")
    else:
        print(f"[!] 还在认证页: {page.url}")
    browser.close()


# ---------------------------------------------------------------- login
def cmd_login(pw, args):
    sl = C.state_path(args.uid)
    interactive = not (args.user and args.password)
    browser, ctx, _page = session.open_session(
        pw, sl, headless=not interactive, interactive=interactive,
        username=args.user, password=args.password)
    ctx.storage_state(path=str(sl))
    print(f"[*] 登录态文件: {sl}")
    browser.close()


# ---------------------------------------------------------------- fetch
def cmd_fetch(pw, args):
    res = spider.collect_sync(args.uid, args.user, args.password,
                              args.xnm, args.xqm, args.refresh_clock)
    if not res["ok"]:
        raise SystemExit(f"[!] {res.get('error')}")

    sem = res["semester"]
    clock_info = res["clock"]
    start = args.start or res["first_monday"]
    print(f"[*] 学期: {sem['current'] or '(未识别)'}"
          f"  可选: {', '.join(sem['options'][:4])}")
    print(f"[*] 第一周 {sem['first_week_start']} 起，周一 = {start or '(未识别)'}")
    print(f"[*] 作息时间: {clock_info['origin']} <- {clock_info['source']}")
    print(f"[*] 数据源: {res.get('sources')}")
    print(f"[+] {len(res['courses'])} 门课，{len(res['remarks'])} 条实践课备注，"
          f"{len(res.get('exams') or [])} 场考试，"
          f"{len(res.get('grades') or [])} 门成绩")

    tag = (sem["current"] or "current").replace("/", "_")
    (C.DATA / f"kb_{tag}.html").write_text(res["raw_html"], encoding="utf-8")
    (C.DATA / "remarks.json").write_text(
        json.dumps(res["remarks"], ensure_ascii=False, indent=2), encoding="utf-8")
    (C.DATA / "exams.json").write_text(
        json.dumps(res.get("exams") or [], ensure_ascii=False, indent=2),
        encoding="utf-8")
    (C.DATA / "grades.json").write_text(
        json.dumps({
            "summary": res.get("grade_summary") or {},
            "grades": res.get("grades") or [],
        }, ensure_ascii=False, indent=2), encoding="utf-8")
    (C.DATA / "semester.json").write_text(
        json.dumps(sem, ensure_ascii=False, indent=2), encoding="utf-8")

    for exam in res.get("exams") or []:
        print(f"    [考试] {exam['date']} {exam['start']}-{exam['end']} "
              f"{exam['name']} @ {exam['room']} 座{exam['seat']}")

    if not start:
        raise SystemExit("[!] 读不出第一周日期，用 --start 手动给一个")
    info = E.export_all(res["courses"], C.DATA, start, clock_info)
    for k, v in info.items():
        print(f"    {k}: {v}")


def cmd_export(pw, args):
    src = C.DATA / "schedule.json"
    if not src.exists():
        raise SystemExit(f"没有 {src}，先跑 fetch")
    courses = json.loads(src.read_text(encoding="utf-8"))
    sem_file = C.DATA / "semester.json"
    sem = json.loads(sem_file.read_text(encoding="utf-8")) if sem_file.exists() else {}
    start = args.start or sem.get("first_monday")
    if not start:
        raise SystemExit("没有第一周日期，用 --start 给一个")
    print(E.export_all(courses, C.DATA, start, clock.get_clock()))


def cmd_clock(pw, args):
    info = clock.get_clock(force=args.force)
    print(f"[*] {info['origin']} <- {info['source']} @ {info['fetched_at']}")
    for k, v in (info.get("blocks") or {}).items():
        print(f"    {k}: {v[0]}-{v[1]}")
    if info.get("error"):
        print("[!]", info["error"])


# ---------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description="中南大学课表抓取 CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("probe", help="探测登录页 DOM")
    p1.set_defaults(func=do_probe)

    p2 = sub.add_parser("login", help="登录并保存登录态")
    p2.add_argument("--uid", required=True)
    p2.add_argument("--user")
    p2.add_argument("--password")
    p2.set_defaults(func=cmd_login)

    p3 = sub.add_parser("fetch", help="抓课表 + 作息并导出")
    p3.add_argument("--uid", required=True)
    p3.add_argument("--xnm", default=None)
    p3.add_argument("--xqm", default=None)
    p3.add_argument("--start", default=None, help="第一周周一 YYYYMMDD")
    p3.add_argument("--refresh-clock", action="store_true")
    p3.add_argument("--user")
    p3.add_argument("--password")
    p3.set_defaults(func=cmd_fetch)

    p4 = sub.add_parser("export", help="从 schedule.json 重新导出")
    p4.add_argument("--uid", required=True)
    p4.add_argument("--start", default=None)
    p4.set_defaults(func=cmd_export)

    p5 = sub.add_parser("clock", help="抓作息时间")
    p5.add_argument("--force", action="store_true")
    p5.set_defaults(func=cmd_clock)

    args = ap.parse_args(argv)
    if not hasattr(args, "uid"):
        args.uid = "default"
    # 只有 probe / login 需要外层浏览器上下文；fetch 内部自己开（避免嵌套 sync_playwright）
    if args.cmd in ("probe", "login"):
        with sync_playwright() as pw:
            args.func(pw, args)
    else:
        args.func(None, args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
