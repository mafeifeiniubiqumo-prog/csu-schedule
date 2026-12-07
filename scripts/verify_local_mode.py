# -*- coding: utf-8 -*-
"""本机模式端到端验证：不需要后端，只靠一份本地快照

    node scripts/make_snapshot.mjs > data/local_snapshot.json
    python scripts/verify_local_mode.py

前置：app/dist 已构建，vite preview 在 5274
"""
import json
import os
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SNAP = ROOT / "data" / "local_snapshot.json"
SHOT = ROOT / "tests" / "_out"
BASE = os.getenv("APP_URL", "http://127.0.0.1:5274")


def make_snapshot():
    node = os.getenv("NODE_BIN", "node")
    out = subprocess.run([node, "scripts/make_snapshot.mjs"], cwd=ROOT,
                         capture_output=True, check=True)
    text = out.stdout.decode("utf-8")
    SNAP.parent.mkdir(parents=True, exist_ok=True)
    SNAP.write_text(text, encoding="utf-8")
    data = json.loads(text)
    print(f"[*] 快照已生成：{len(data['courses'])} 门课 / "
          f"{len(data['exams'])} 场考试 / {data['semester']['current']} / "
          f"周一 {data['firstMonday']}")
    assert len(data["courses"]) == 22
    return data


def main():
    snapshot = make_snapshot()
    SHOT.mkdir(exist_ok=True)
    payload = json.dumps(snapshot, ensure_ascii=False)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 390, "height": 844},
                                  device_scale_factor=2, locale="zh-CN")
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        requests = []
        page.on("request", lambda r: requests.append(r.url))

        page.add_init_script(f"""
            localStorage.setItem('zn_mode', 'local');
            localStorage.setItem('zn_local_snapshot', {json.dumps(payload)});
            localStorage.removeItem('zn_token');
        """)
        page.goto(BASE, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(1200)

        courses = page.locator(".course .n").count()
        week_text = page.evaluate(
            "() => (document.body.innerText.match(/第\\s*(\\d+)\\s*周/) || [])[1]")
        print(f"[*] 本机模式渲染：当前第 {week_text} 周，课程块 {courses} 个")
        assert courses >= 8, f"课程块太少: {courses}"

        page.screenshot(path=str(SHOT / "12_local_week.png"), full_page=True)

        page.get_by_role("button", name="考试", exact=True).click()
        page.wait_for_timeout(1200)
        exam_rows = page.locator(".exam").count()
        print(f"[*] 考试条目 {exam_rows}")
        assert exam_rows == 1, exam_rows

        page.get_by_role("button", name="成绩", exact=True).click()
        page.wait_for_timeout(1200)
        body = page.inner_text("body")
        print("[*] 成绩页含等级考试卡片:", "等级考试" in body)
        assert "等级考试" in body

        page.get_by_role("button", name="设置", exact=True).click()
        page.wait_for_timeout(800)
        st = page.inner_text("body")
        print("[*] 设置页有运行模式卡:", "运行模式" in st)
        print("[*] 本机模式文案:", "数据不上传" in st)
        print("[*] 本地通知卡:", "本地通知" in st)
        assert "运行模式" in st and "数据不上传" in st
        assert "本地通知" in st, "本机模式应有本地通知卡片"
        page.screenshot(path=str(SHOT / "13_local_settings.png"), full_page=True)

        # 关键断言：全程没有打后端接口
        api_calls = [u for u in requests if "/api/" in u]
        print(f"[*] /api 请求数: {len(api_calls)}")
        assert not api_calls, f"本机模式不该打后端: {api_calls[:5]}"

        assert not errors, errors
        browser.close()

    print("\n✓ 本机模式通过：无后端、只吃本地快照")


if __name__ == "__main__":
    sys.exit(main())
