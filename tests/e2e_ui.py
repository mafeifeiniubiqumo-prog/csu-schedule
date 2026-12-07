# -*- coding: utf-8 -*-
"""端到端 UI 验证：真浏览器登录 → 周课表 → 考试 → 成绩 → 设置 → 刷新

前置：
  python -m server                    (127.0.0.1:8015)
  node node_modules/vite/bin/vite.js preview --port 5274   (app/)

运行：
  $env:APP_URL="http://127.0.0.1:5274"
  $env:CSU_UID="学号"; $env:CSU_PWD="密码"
  python tests/e2e_ui.py
"""
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = os.getenv("APP_URL", "http://127.0.0.1:5273")
UID = os.getenv("CSU_UID", "")
PWD = os.getenv("CSU_PWD", "")
SHOT = Path(__file__).resolve().parent / "_out"


def tab(page, name):
    """点顶部 tab（用 role，避免和卡片标题撞文本）"""
    page.get_by_role("button", name=name, exact=True).click()


def main():
    if not PWD or not UID:
        raise SystemExit("请设置 CSU_UID 与 CSU_PWD 环境变量")
    SHOT.mkdir(exist_ok=True)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ctx = browser.new_context(
            viewport={"width": 390, "height": 844},
            device_scale_factor=2,
            locale="zh-CN",
            user_agent=("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                        "AppleWebKit/605.1.15 (KHTML, like Gecko) "
                        "Version/17.0 Mobile/15E148 Safari/604.1"),
        )
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        page.goto(BASE, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(800)
        page.screenshot(path=str(SHOT / "01_login.png"), full_page=True)
        print("[*] 登录页:", page.title())

        inputs = page.locator("input")
        print("[*] 输入框数量:", inputs.count())
        inputs.nth(0).fill(UID)
        inputs.nth(1).fill(PWD)
        page.get_by_role("button", name="登录", exact=True).click()

        page.wait_for_function(
            "() => /第\\s*\\d+\\s*周/.test(document.body.innerText)", timeout=180000)
        page.wait_for_timeout(1500)
        week = page.evaluate(
            "() => (document.body.innerText.match(/第\\s*(\\d+)\\s*周/) || [])[1]")
        print("[*] 当前周:", week)

        names = page.evaluate("""() => [...document.querySelectorAll('.course .n')]
            .map(e => e.innerText.trim())""")
        uniq = sorted(set(names))
        print(f"[*] 本屏课程 {len(names)} 个，去重 {len(uniq)} 门：{uniq[:8]}")
        page.screenshot(path=str(SHOT / "02_week.png"), full_page=True)
        assert len(uniq) >= 3, f"课表渲染异常: {uniq}"

        page.locator(".course").first.click()
        page.wait_for_selector(".sheet", timeout=8000)
        sheet = page.locator(".sheet").inner_text().replace("\n", " ")[:80]
        print("[*] 详情:", sheet)
        page.screenshot(path=str(SHOT / "03_detail.png"))
        page.get_by_role("button", name="知道了").click()

        # 考试
        tab(page, "考试")
        page.wait_for_timeout(2500)
        exam_body = page.inner_text("body")
        print("[*] 考试页渲染:", "期末考试" in exam_body)
        assert "期末考试" in exam_body, exam_body[:200]
        rows = page.locator(".exam").count()
        print(f"[*] 考试条目 {rows} 条")
        if rows:
            print("[*] 首条:",
                  page.locator(".exam").first.inner_text().replace("\n", " ")[:90])
        page.screenshot(path=str(SHOT / "06_exam.png"), full_page=True)

        # 成绩
        tab(page, "成绩")
        page.wait_for_timeout(2500)
        grade_body = page.inner_text("body")
        has_grade = "成绩" in grade_body and (
            "加权平均" in grade_body or "还没有出成绩" in grade_body)
        print("[*] 成绩页渲染:", has_grade)
        assert has_grade, grade_body[:200]
        grade_rows = page.locator(".grade-row").count()
        print(f"[*] 成绩条目 {grade_rows} 条")
        level_ok = "等级考试" in grade_body
        print("[*] 等级考试卡片:", level_ok)
        assert level_ok, "成绩页缺等级考试卡片"
        page.screenshot(path=str(SHOT / "07_grade.png"), full_page=True)

        # 设置
        tab(page, "设置")
        page.wait_for_timeout(700)
        body = page.inner_text("body")
        print("[*] 设置页含设备凭证说明:", "设备" in body)
        print("[*] 设置页含上课提醒:", "上课提醒" in body)
        print("[*] 设置页含出分提醒:", "出分提醒" in body)
        assert "上课提醒" in body and "出分提醒" in body

        key = page.evaluate("""async () => {
            const r = await fetch('/api/push/public-key')
            const j = await r.json()
            return j.key || ''
        }""")
        print(f"[*] VAPID 公钥长度: {len(key)}")
        assert len(key) >= 80, key
        page.screenshot(path=str(SHOT / "04_settings.png"), full_page=True)

        # 刷新
        page.get_by_role("button", name="重新抓取课表", exact=True).click()
        page.wait_for_timeout(7000)
        tab(page, "课表")
        page.wait_for_timeout(1500)
        ok_after = page.evaluate(
            "() => /第\\s*\\d+\\s*周/.test(document.body.innerText)")
        print("[*] 刷新后周课表仍在:", ok_after)
        assert ok_after, "刷新后课表没了"
        page.screenshot(path=str(SHOT / "05_after_refresh.png"), full_page=True)

        real_errors = [e for e in errors if "favicon" not in e.lower()]
        print("[*] 控制台错误:", real_errors[:5] or "无")
        browser.close()

    print("[✓] UI 端到端通过，截图在", SHOT)


if __name__ == "__main__":
    sys.exit(main())
