# -*- coding: utf-8 -*-
"""导出层：JSON / CSV / ICS

作息时间来自 clock.get_clock()（实时抓取学校官网），不再写死。
"""
import csv
import json
from datetime import date, datetime, timedelta
from pathlib import Path

from internal import config as C
from internal.campus import clock
from internal.campus import parser as P

CSV_FIELDS = ["课程", "教师", "星期", "节次", "开始", "结束", "周次", "地点"]


def _cn_weekday(day):
    day = int(day or 0)
    return C.WEEKDAY_CN[day - 1] if 1 <= day <= 7 else ""


def to_json(courses, path):
    path = Path(path)
    path.write_text(json.dumps(courses, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    return path


def to_csv(courses, path, times=None):
    path = Path(path)
    times = times or {}
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        for c in courses:
            span = times.get(c.get("sec")) or ("", "")
            w.writerow({
                "课程": c.get("name", ""),
                "教师": c.get("teacher", ""),
                "星期": _cn_weekday(c.get("day")),
                "节次": c.get("sec", ""),
                "开始": span[0],
                "结束": span[1],
                "周次": c.get("weeks", ""),
                "地点": c.get("room", ""),
            })
    return path


def _ics_escape(text):
    return (str(text or "").replace("\\", "\\\\").replace(";", r"\;")
            .replace(",", r"\,").replace("\n", r"\n"))


def to_ics(courses, path, semester_start, clock_info=None, default_weeks=None):
    """semester_start: '20260907' 第一周周一；clock_info: clock.get_clock() 的返回"""
    path = Path(path)
    clock_info = clock_info or clock.get_clock()
    start = date(int(semester_start[:4]), int(semester_start[4:6]),
                 int(semester_start[6:8]))
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0",
             "PRODID:-//csu-schedule//CN", "CALSCALE:GREGORIAN",
             "METHOD:PUBLISH", "X-WR-CALNAME:课表"]
    seq = 0
    scheduled, skipped = 0, 0
    for c in courses:
        day = int(c.get("day") or 0)
        sec = c.get("sec") or ""
        span = clock.section_time(clock_info, sec)
        weeks = c.get("weeks_list") or list(
            range(1, int(default_weeks or C.DEFAULT_WEEKS) + 1))
        if not (1 <= day <= 7) or not span:
            skipped += 1
            continue
        h1, m1 = (int(x) for x in span[0].split(":"))
        h2, m2 = (int(x) for x in span[1].split(":"))
        for week in weeks:
            d = start + timedelta(days=(week - 1) * 7 + day - 1)
            seq += 1
            scheduled += 1
            lines += [
                "BEGIN:VEVENT",
                f"UID:{seq}-{abs(hash((c.get('name'), day, sec, week))) % 10**8}@csu",
                f"DTSTAMP:{datetime.now():%Y%m%dT%H%M%S}",
                f"DTSTART;TZID=Asia/Shanghai:{d:%Y%m%d}T{h1:02d}{m1:02d}00",
                f"DTEND;TZID=Asia/Shanghai:{d:%Y%m%d}T{h2:02d}{m2:02d}00",
                f"SUMMARY:{_ics_escape(c.get('name'))}",
                f"LOCATION:{_ics_escape(c.get('room'))}",
                f"DESCRIPTION:{_ics_escape(c.get('teacher'))} 第{week}周 {sec}节",
                "END:VEVENT",
            ]
    lines.append("END:VCALENDAR")
    # 必须 newline="" ，否则 Windows 会把 \r\n 再翻一遍变成空行，日历会读坏
    with path.open("w", newline="", encoding="utf-8") as f:
        f.write("\r\n".join(lines))
    return path, scheduled, skipped


def export_all(courses, outdir, semester_start, clock_info=None):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    clock_info = clock_info or clock.get_clock()
    times = {k: tuple(v) for k, v in (clock_info.get("blocks") or {}).items()}
    j = to_json(courses, outdir / "schedule.json")
    c = to_csv(courses, outdir / "schedule.csv", times)
    i, events, skipped = to_ics(courses, outdir / "schedule.ics",
                                semester_start, clock_info)
    return {"json": j, "csv": c, "ics": i, "courses": len(courses),
            "events": events, "ics_skipped": skipped,
            "clock_origin": clock_info.get("origin")}
