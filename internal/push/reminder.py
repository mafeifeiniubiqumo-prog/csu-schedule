# -*- coding: utf-8 -*-
"""上课提醒的核心逻辑（纯函数，方便离线测试）+ 发送

提醒规则：
  * 用课表里的 weeks_list 判断本周是否有这门课
  * 用服务端抓来的作息时间（clock.blocks）算上课开始时刻
  * 在「开始前 advance 分钟」这个时间点落进检查窗口就发
  * 发过就记 push_log，重启也不会重复轰炸
"""
import json
from datetime import datetime, timedelta

from internal import config as C


def parse_first_monday(first_monday: str):
    if not first_monday or len(first_monday) != 8:
        return None
    return datetime(int(first_monday[:4]), int(first_monday[4:6]),
                    int(first_monday[6:8]))


def week_of(first_monday: str, now: datetime) -> int:
    start = parse_first_monday(first_monday)
    if not start:
        return 0
    days = (now.date() - start.date()).days
    return days // 7 + 1


def class_start(first_monday: str, week: int, day: int, hhmm: str):
    start = parse_first_monday(first_monday)
    if not start or not (1 <= day <= 7):
        return None
    hour, minute = (int(x) for x in hhmm.split(":"))
    base = start + timedelta(days=(week - 1) * 7 + day - 1)
    return base.replace(hour=hour, minute=minute, second=0, microsecond=0)


def due_reminders(courses, clock_blocks, first_monday, now, advance_minutes,
                  sent, window_seconds=150):
    """返回 [(key, payload)]，payload 可直接塞进通知"""
    week = week_of(first_monday, now)
    if week <= 0:
        return []
    out = []
    for c in courses or []:
        weeks = c.get("weeks_list") or []
        if week not in weeks:
            continue
        span = (clock_blocks or {}).get(c.get("sec"))
        if not span:
            continue
        start = class_start(first_monday, week, int(c.get("day") or 0), span[0])
        if not start:
            continue
        remind_at = start - timedelta(minutes=int(advance_minutes))
        delta = (now - remind_at).total_seconds()
        if not (0 <= delta < window_seconds):
            continue
        key = "%s|%s|%s|%s|%s" % (now.strftime("%Y%m%d"), c.get("day"),
                                  c.get("sec"), c.get("name"),
                                  advance_minutes)
        if key in sent:
            continue
        out.append((key, {
            "title": f"{advance_minutes} 分钟后上课：{c.get('name')}",
            "body": " · ".join(x for x in [
                c.get("room") or "地点未填",
                span[0] + "-" + span[1],
                c.get("teacher") or "",
            ] if x),
            "tag": key,
            "url": "/",
            "start": start.strftime("%H:%M"),
            "week": week,
        }))
    return out


# ---------------------------------------------------------------- 出分提醒
def grade_key(name, term=""):
    return "grade|%s|%s" % (name or "", term or "")


def level_key(name, date=""):
    return "level|%s|%s" % (name or "", date or "")


def diff_scores(seen: dict, grades: list, kind: str = "grade"):
    """对比上次快照，返回 (变更列表[(key, payload)], 当前快照)

    kind: "grade" 课程成绩 / "level" 等级考试成绩
    """
    current = {}
    changes = []
    for g in grades or []:
        if kind == "grade":
            key = grade_key(g.get("name"), g.get("term"))
            score = str(g.get("score") or "").strip()
            extra = g.get("credit")
            suffix = f"{extra} 学分" if extra else ""
        else:
            key = level_key(g.get("name"), g.get("date"))
            score = (str(g.get("score_total") or "").strip()
                     or str(g.get("level_total") or "").strip())
            suffix = g.get("date") or ""
        current[key] = score
        old = seen.get(key)
        if old is None:
            title = ("出分了：%s" if kind == "grade" else "等级考试出成绩：%s") % (
                g.get("name") or "")
            body = " · ".join(x for x in (score, suffix) if x)
            changes.append((key, {"title": title, "body": body,
                                  "tag": key, "url": "/"}))
        elif old != score and score:
            title = ("成绩更新：%s" if kind == "grade" else "等级考试成绩更新：%s") % (
                g.get("name") or "")
            changes.append((key, {"title": title,
                                  "body": f"{old or '空'} → {score}" + (f" · {suffix}" if suffix else ""),
                                  "tag": key, "url": "/"}))
    return changes, current


def send_push(subscription: dict, payload: dict, ttl=3600) -> tuple[bool, str]:
    """真正发一条推送；返回 (ok, 错误信息)

    离线模式下直接返回 OFFLINE：Web Push 必须经过浏览器的推送通道
    （Chrome→FCM、Firefox→Mozilla autopush），这条链路本地化不了。
    """
    if C.OFFLINE:
        return False, "OFFLINE"
    try:
        from pywebpush import WebPushException, webpush
        from internal.push import vapid
    except Exception as exc:                     # 依赖没装
        return False, f"依赖缺失: {exc}"

    try:
        webpush(
            subscription_info=subscription,
            data=json.dumps(payload, ensure_ascii=False),
            vapid_private_key=str(vapid.key_path()),
            vapid_claims=vapid.claims(),
            ttl=ttl,
        )
        return True, ""
    except Exception as exc:
        name = type(exc).__name__
        status = getattr(getattr(exc, "response", None), "status_code", None)
        if status in (404, 410):
            return False, "EXPIRED"
        return False, f"{name}: {exc}"
