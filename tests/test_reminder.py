# -*- coding: utf-8 -*-
"""上课提醒逻辑自测（完全离线）

    python tests/test_reminder.py
"""
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from internal.push import reminder as R   # noqa: E402

FIRST_MONDAY = "20260907"
BLOCKS = {
    "01-02": ["08:00", "09:40"],
    "03-04": ["10:00", "11:40"],
    "07-08": ["16:00", "17:40"],
}
COURSES = [
    {"name": "现代汉语（一）", "teacher": "陶瑷丽", "room": "B座217",
     "day": 1, "sec": "03-04", "weeks": "2-4,9-15(周)",
     "weeks_list": [2, 3, 4, 9, 10, 11, 12, 13, 14, 15]},
    {"name": "体育（一）", "teacher": "徐清磊", "room": "",
     "day": 2, "sec": "07-08", "weeks": "2-4,8-20(周)",
     "weeks_list": list(range(2, 21))},
]


def main():
    # 第一周周一 → 第几周
    assert R.week_of(FIRST_MONDAY, datetime(2026, 9, 7, 9, 0)) == 1
    assert R.week_of(FIRST_MONDAY, datetime(2026, 9, 14, 9, 0)) == 2
    assert R.week_of(FIRST_MONDAY, datetime(2026, 12, 3, 9, 0)) == 13
    print("[✓] week_of")

    # 第 2 周周一 10:00 上课，提前 15 分钟 → 09:45
    now = datetime(2026, 9, 14, 9, 45, 10)
    due = R.due_reminders(COURSES, BLOCKS, FIRST_MONDAY, now, 15, set())
    assert len(due) == 1, due
    key, payload = due[0]
    assert "现代汉语" in payload["title"], payload
    assert "09:45" not in payload["title"] and "15 分钟" in payload["title"]
    assert payload["start"] == "10:00", payload
    assert payload["week"] == 2
    print("[✓] 到点提醒:", payload["title"], "|", payload["body"])

    # 已经发过 → 不重复
    again = R.due_reminders(COURSES, BLOCKS, FIRST_MONDAY, now, 15, {key})
    assert again == [], again
    print("[✓] 去重生效")

    # 不在窗口内（早了一小时）
    early = R.due_reminders(COURSES, BLOCKS, FIRST_MONDAY,
                            datetime(2026, 9, 14, 8, 45), 15, set())
    assert early == [], early
    print("[✓] 窗口外不发")

    # 提前 30 分钟 → 09:30 才提醒
    t30 = datetime(2026, 9, 14, 9, 30, 5)
    d30 = R.due_reminders(COURSES, BLOCKS, FIRST_MONDAY, t30, 30, set())
    assert len(d30) == 1 and d30[0][1]["week"] == 2, d30
    print("[✓] 提前 30 分钟")

    # 该周没这门课（第 1 周 现代汉语是 2-4 周）
    w1 = R.due_reminders(COURSES, BLOCKS, FIRST_MONDAY,
                         datetime(2026, 9, 7, 9, 45, 5), 15, set())
    assert w1 == [], w1
    print("[✓] 无课周不发")

    # 作息里没有的节次 → 跳过
    no_span = R.due_reminders(
        [{"name": "夜课", "day": 1, "sec": "11-12", "weeks_list": [2]}],
        BLOCKS, FIRST_MONDAY, datetime(2026, 9, 14, 20, 45, 5), 15, set())
    assert no_span == [], no_span
    print("[✓] 缺作息时间跳过")

    print("\n全部通过")


if __name__ == "__main__":
    main()
