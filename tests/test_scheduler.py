# -*- coding: utf-8 -*-
"""调度器自测：用假订阅跑一轮 tick（dry_run，不会真发）

    python tests/test_scheduler.py
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from internal.push import scheduler, store   # noqa: E402
from internal.store import db               # noqa: E402

UID = "__test_scheduler__"


def cleanup():
    store.delete_sub("https://example.invalid/push/abc")
    with db.conn() as c:
        c.execute("DELETE FROM push_subs WHERE uid=?", (UID,))
        c.execute("DELETE FROM push_log WHERE uid=?", (UID,))
        c.execute("DELETE FROM schedules WHERE uid=?", (UID,))
        c.execute("DELETE FROM grade_seen WHERE uid=?", (UID,))


def fake_collect(uid, score="92"):
    return {
        "ok": True,
        "courses": [{"name": "自测课程", "day": 1, "sec": "01-02",
                     "weeks": "1-20(周)", "weeks_list": list(range(1, 21)),
                     "room": "A101", "teacher": "测试"}],
        "remarks": [],
        "semester": {"current": "test", "first_monday": "20260907"},
        "first_monday": "20260907",
        "clock": {"blocks": {"01-02": ["08:00", "09:40"]}},
        "exams": [],
        "grades": [{"name": "军事理论", "term": "2026-2027-1", "score": score,
                    "score_num": float(score), "credit": "2.0", "credit_num": 2.0}],
        "grade_summary": {},
        "level_exams": [],
        "sources": {},
    }


def test_grade_scan():
    cleanup()
    store.save_grade_seen(UID, {})          # 从空快照开始

    # 非 dry_run 才会写快照（这里没有订阅，所以推送数会是 0）
    first = scheduler.scan_grades(UID, collect=fake_collect)
    print(f"[✓] 首次扫描: 新增 {first['new']}，推送 {first['pushed']}")
    assert first["new"] == 1, first

    # 同一份成绩再扫一次，不该重复提醒
    again = scheduler.scan_grades(UID, collect=fake_collect)
    assert again["new"] == 0 and again["pushed"] == 0, again
    print("[✓] 重复扫描不重复推")

    # 成绩变了 -> 变更提醒
    changed = scheduler.scan_grades(
        UID, collect=lambda uid: fake_collect(uid, "95"), dry_run=True)
    assert changed["changed"] == 1 and changed["pushed"] == 1, changed
    print("[✓] 成绩变更提醒")

    # 快照确实写进去了
    seen = store.get_grade_seen(UID)
    assert any(v == "92" for v in seen.values()), seen
    print("[✓] 快照已落库")
    cleanup()


def main():
    cleanup()
    now = datetime.now()
    start = (now + timedelta(minutes=15)).replace(second=0, microsecond=0)
    monday = now.date() - timedelta(days=now.weekday())

    db.save_schedule(UID, {
        "courses": [{
            "name": "自测课程", "teacher": "测试老师", "room": "A101",
            "day": now.isoweekday(), "sec": "01-02",
            "weeks": "1-20(周)", "weeks_list": list(range(1, 21)),
        }],
        "remarks": [],
        "semester": {"current": "test"},
        "first_monday": monday.strftime("%Y%m%d"),
        "clock": {"blocks": {"01-02": [start.strftime("%H:%M"), "23:59"]}},
        "sources": {},
    })

    store.save_sub(UID, {
        "endpoint": "https://example.invalid/push/abc",
        "keys": {"p256dh": "x", "auth": "y"},
    }, advance=15)

    subs = store.list_subs(UID)
    assert len(subs) == 1, subs
    print(f"[✓] 订阅已写入: advance={subs[0]['advance']}")

    # 时间点正好落在窗口内
    hit_now = start - timedelta(minutes=15) + timedelta(seconds=30)
    n = scheduler.tick(now=hit_now, dry_run=True)
    print(f"[✓] dry_run tick 命中 {n} 条")
    assert n == 1, n

    # 换个不在窗口的时间点
    n2 = scheduler.tick(now=hit_now + timedelta(hours=3), dry_run=True)
    assert n2 == 0, n2
    print("[✓] 非窗口时间不发")

    # 真正的发送逻辑对坏端点要优雅失败
    from internal.push import reminder
    ok, err = reminder.send_push(subs[0]["subscription"], {"title": "t"})
    print(f"[✓] 坏端点发送结果: ok={ok} err={err[:40]}")
    assert ok is False and err

    cleanup()

    # 出分提醒：快照比对
    test_grade_scan()

    print("\n全部通过")


if __name__ == "__main__":
    main()