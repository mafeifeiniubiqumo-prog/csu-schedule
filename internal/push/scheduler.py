# -*- coding: utf-8 -*-
"""提醒调度

两个循环：
  1. 上课提醒：每 30 秒，看谁的课快开始了
  2. 出分提醒：每 N 分钟（默认 60），用已保存的登录态重抓一次成绩，
     和上次快照比对，有新成绩或成绩变动就推

出分扫描不需要密码：用的是 data/state_<学号>.json 里那份教务登录态。
"""
import asyncio
import os
import traceback
from datetime import datetime

from internal import config as C
from internal.push import reminder, store
from internal.store import db

TICK_SECONDS = int(os.getenv("ZONENAN_PUSH_TICK_SECONDS", "30"))
SCAN_MINUTES = int(os.getenv("ZONENAN_SCAN_MINUTES", "60"))


# ---------------------------------------------------------------- 上课提醒
def tick(now: datetime = None, dry_run: bool = False) -> int:
    """跑一轮上课提醒，返回真正发出的条数。dry_run 只算不发"""
    now = now or datetime.now()
    subs = store.list_subs()
    if not subs:
        return 0

    sent = store.sent_keys()
    by_uid = {}
    for item in subs:
        if item.get("enabled"):
            by_uid.setdefault(item["uid"], []).append(item)

    total = 0
    for uid, items in by_uid.items():
        data = db.get_schedule(uid)
        if not data:
            continue
        courses = data.get("courses") or []
        blocks = (data.get("clock") or {}).get("blocks") or {}
        first_monday = data.get("first_monday")

        for advance in sorted({int(i.get("advance") or 15) for i in items}):
            due = reminder.due_reminders(courses, blocks, first_monday,
                                         now, advance, sent)
            for key, payload in due:
                delivered = False
                for item in items:
                    if int(item.get("advance") or 15) != advance:
                        continue
                    if dry_run:
                        delivered = True
                        continue
                    ok, err = reminder.send_push(item["subscription"], payload)
                    if ok:
                        delivered = True
                    elif err == "EXPIRED":
                        print(f"[push] 订阅过期，删除 {item['endpoint'][:48]}")
                        store.delete_sub(item["endpoint"])
                    else:
                        print(f"[push] 发送失败: {err}")
                if delivered:
                    total += 1
                    if not dry_run:
                        store.mark_sent(key, uid)
                        sent.add(key)
    return total


# ---------------------------------------------------------------- 出分提醒
def _push_to_uid(uid, payload) -> int:
    sent = 0
    for item in store.list_subs(uid):
        if not (item.get("enabled") and item.get("grade_alerts")):
            continue
        ok, err = reminder.send_push(item["subscription"], payload)
        if ok:
            sent += 1
        elif err == "EXPIRED":
            store.delete_sub(item["endpoint"])
        else:
            print(f"[push] 出分提醒发送失败: {err}")
    return sent


def scan_grades(uid, collect=None, dry_run: bool = False) -> dict:
    """重抓一次成绩并比对快照；返回 {新增, 变更, 推送数, 错误}"""
    from internal.campus import spider

    seen = store.get_grade_seen(uid)
    result = {"uid": uid, "new": 0, "changed": 0, "pushed": 0, "error": ""}

    if collect is None:
        res = spider.collect_sync(uid)
    else:
        res = collect(uid)

    if not res or not res.get("ok"):
        result["error"] = (res or {}).get("error", "抓取失败")
        return result

    data = db.get_schedule(uid) or {}
    data.update({
        "courses": res["courses"],
        "remarks": res["remarks"],
        "semester": res["semester"],
        "first_monday": res["first_monday"],
        "clock": res["clock"],
        "exams": res.get("exams", []),
        "grades": res["grades"],
        "grade_summary": res["grade_summary"],
        "level_exams": res.get("level_exams", []),
        "sources": res.get("sources", {}),
    })
    db.save_schedule(uid, data)

    changes, current = reminder.diff_scores(seen, res["grades"], kind="grade")
    changes2, current2 = reminder.diff_scores(
        seen, res.get("level_exams") or [], kind="level")
    changes += changes2
    current.update(current2)

    result["new"] = len([c for c in changes if "出分了" in c[1]["title"]
                         or "出成绩" in c[1]["title"]])
    result["changed"] = len(changes) - result["new"]

    for _key, payload in changes:
        if dry_run:
            result["pushed"] += 1
            continue
        result["pushed"] += _push_to_uid(uid, payload)

    if not dry_run:
        store.save_grade_seen(uid, current)
    return result


def run_grade_scan(dry_run: bool = False) -> dict:
    """给所有开了出分提醒的学号扫一遍"""
    out = {}
    for uid in store.grade_alert_uids():
        try:
            out[uid] = scan_grades(uid, dry_run=dry_run)
        except Exception:
            out[uid] = {"uid": uid, "error": traceback.format_exc(limit=2)}
    return out


# ---------------------------------------------------------------- 循环
async def run_forever():
    print(f"[push] 上课提醒调度启动，间隔 {TICK_SECONDS}s")
    counter = 0
    while True:
        try:
            await asyncio.to_thread(tick)
            counter += 1
            if counter % 120 == 0:
                await asyncio.to_thread(store.prune_log)
        except Exception:
            print("[push] 调度异常:\n" + traceback.format_exc())
        await asyncio.sleep(TICK_SECONDS)


async def run_grade_scanner():
    print(f"[push] 出分扫描启动，间隔 {SCAN_MINUTES} 分钟")
    while True:
        await asyncio.sleep(SCAN_MINUTES * 60)
        try:
            result = await asyncio.to_thread(run_grade_scan)
            hit = {k: v for k, v in result.items() if v.get("pushed")}
            if hit:
                print(f"[push] 出分扫描: {hit}")
        except Exception:
            print("[push] 出分扫描异常:\n" + traceback.format_exc())
