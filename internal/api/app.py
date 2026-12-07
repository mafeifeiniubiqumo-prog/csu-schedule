# -*- coding: utf-8 -*-
"""HTTP 层（FastAPI）

对外契约集中在这里，App 只认这些路径。
每次登录都是一次真实抓取：不读既定数据，不缓存密码。
"""
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import Response

from internal import config as C
from internal.api import devices, security
from internal.api.models import (CampusLoginIn, CampusLoginOut, PushSubscribeIn,
                                 PushUnsubscribeIn, RestoreIn)
from internal.calendar import exporter as E
from internal.campus import clock, parser as P, spider
from internal.push import reminder as push_reminder
from internal.push import scheduler as push_scheduler
from internal.push import store as push_store
from internal.push import vapid
from internal.store import db


@asynccontextmanager
async def lifespan(app: FastAPI):
    import asyncio
    tasks = [asyncio.create_task(push_scheduler.run_forever()),
             asyncio.create_task(push_scheduler.run_grade_scanner())]
    try:
        yield
    finally:
        for t in tasks:
            t.cancel()


app = FastAPI(title="ZoneNaN 课表服务", version="0.4.0", lifespan=lifespan)


# ---------------------------------------------------------------- 鉴权
def current_uid(authorization: str | None = Header(None),
                token: str | None = Query(None)) -> str:
    raw = token or ""
    if not raw and authorization and authorization.lower().startswith("bearer "):
        raw = authorization[7:].strip()
    payload = security.verify(raw, kind="access")
    if not payload:
        raise HTTPException(401, "token 无效或已过期")
    return payload["uid"]


def _pack(uid: str, res: dict) -> dict:
    payload = {
        "courses": res["courses"],
        "remarks": res["remarks"],
        "semester": res["semester"],
        "first_monday": res["first_monday"],
        "clock": res["clock"],
        "exams": res.get("exams", []),
        "grades": res.get("grades", []),
        "grade_summary": res.get("grade_summary", {}),
        "level_exams": res.get("level_exams", []),
        "sources": res.get("sources", {}),
    }
    db.save_schedule(uid, payload)
    try:
        tag = (res["semester"].get("current") or "current").replace("/", "_")
        (C.DATA / f"kb_{tag}.html").write_text(res["raw_html"], encoding="utf-8")
    except Exception:
        pass
    return payload


# ---------------------------------------------------------------- 登录
@app.post("/auth/campus-login", response_model=CampusLoginOut)
async def campus_login(body: CampusLoginIn):
    uid = body.username.strip()
    res = await spider.collect(uid, body.username, body.password,
                               body.xnm, body.xqm, body.refresh_clock)
    if not res["ok"]:
        raise HTTPException(400, res.get("error", "抓取失败"))
    payload = _pack(uid, res)
    devices.trust(uid, body.device_id)
    return CampusLoginOut(
        token=security.issue_access(uid, body.device_id),
        device_credential=security.issue_device(uid, body.device_id),
        uid=uid,
        semester=payload["semester"].get("current"),
        first_monday=payload["first_monday"],
        count=len(payload["courses"]),
        remarks=len(payload["remarks"]),
        clock_origin=payload["clock"].get("origin", ""),
        sources=payload.get("sources", {}),
    )


@app.post("/auth/login", response_model=CampusLoginOut, include_in_schema=False)
async def login_alias(body: CampusLoginIn):
    """旧路径兼容"""
    return await campus_login(body)


@app.post("/auth/restore")
async def restore(body: RestoreIn):
    """用设备凭证换新 token（不提交密码）"""
    payload = security.verify(body.device_credential, kind="device")
    if not payload:
        raise HTTPException(401, "设备凭证无效或已过期")
    uid, dev = payload["uid"], payload.get("dev", "")
    if dev and not devices.is_trusted(uid, dev):
        raise HTTPException(403, "设备已被撤销信任")
    if not db.get_schedule(uid):
        raise HTTPException(404, "服务端没有该账号的课表，请先用密码登录一次")
    return {"token": security.issue_access(uid, dev), "uid": uid}


@app.get("/auth/me")
async def me(uid: str = Depends(current_uid)):
    data = db.get_schedule(uid) or {}
    return {
        "uid": uid,
        "campus_verified": bool(data),
        "semester": (data.get("semester") or {}).get("current"),
        "first_monday": data.get("first_monday"),
        "updated_at": data.get("updated_at"),
        "count": len(data.get("courses") or []),
    }


# ---------------------------------------------------------------- 课表
@app.post("/schedule/refresh")
async def schedule_refresh(uid: str = Depends(current_uid),
                           xnm: str | None = Query(None),
                           xqm: str | None = Query(None)):
    res = await spider.collect(uid, None, None, xnm, xqm)
    if not res["ok"]:
        raise HTTPException(400, res.get("error", "登录态可能失效，请重新登录"))
    payload = _pack(uid, res)
    return {"ok": True, "count": len(payload["courses"]),
            "semester": payload["semester"].get("current")}


@app.get("/schedule")
async def schedule(uid: str = Depends(current_uid), week: int = 1):
    data = db.get_schedule(uid)
    if not data:
        raise HTTPException(404, "还没有课表，先调 /auth/campus-login")
    return {
        "week": week,
        "updated_at": data["updated_at"],
        "semester": (data.get("semester") or {}).get("current"),
        "first_monday": data.get("first_monday"),
        "weeks": P.semester_weeks(data["courses"]),
        "clock": (data.get("clock") or {}).get("blocks", {}),
        "courses": P.week_view(data["courses"], week),
        "remarks": data.get("remarks", []),
    }


@app.get("/schedule/all")
async def schedule_all(uid: str = Depends(current_uid)):
    data = db.get_schedule(uid)
    if not data:
        raise HTTPException(404, "还没有课表")
    return data


@app.get("/exams")
async def exams(uid: str = Depends(current_uid)):
    """期末考试安排（按考试时间升序）"""
    data = db.get_schedule(uid)
    if not data:
        raise HTTPException(404, "还没有数据，先登录一次")
    items = data.get("exams") or []
    return {
        "semester": (data.get("semester") or {}).get("current"),
        "count": len(items),
        "updated_at": data.get("updated_at"),
        "exams": items,
    }


@app.get("/grades")
async def grades(uid: str = Depends(current_uid)):
    """有效成绩（全部学期，按获得学期倒序）"""
    data = db.get_schedule(uid)
    if not data:
        raise HTTPException(404, "还没有数据，先登录一次")
    items = data.get("grades") or []
    items = sorted(items, key=lambda g: (g.get("term") or ""), reverse=True)
    return {
        "count": len(items),
        "summary": data.get("grade_summary") or {},
        "updated_at": data.get("updated_at"),
        "grades": items,
    }


@app.get("/level-exams")
async def level_exams(uid: str = Depends(current_uid)):
    """等级考试成绩（四六级、计算机等级、普通话…）"""
    data = db.get_schedule(uid)
    if not data:
        raise HTTPException(404, "还没有数据，先登录一次")
    items = data.get("level_exams") or []
    return {
        "count": len(items),
        "updated_at": data.get("updated_at"),
        "level_exams": items,
    }


@app.get("/schedule/ics")
async def schedule_ics(uid: str = Depends(current_uid)):
    data = db.get_schedule(uid)
    if not data:
        raise HTTPException(404, "还没有课表")
    start = data.get("first_monday")
    if not start:
        raise HTTPException(400, "缺少第一周周一日期，无法排 ics")
    tmp = C.DATA / f"tmp_{uid}.ics"
    path, events, skipped = E.to_ics(data["courses"], tmp, start,
                                     data.get("clock") or clock.get_clock())
    return Response(path.read_bytes(), media_type="text/calendar",
                    headers={"Content-Disposition":
                             'attachment; filename="schedule.ics"'})


# ---------------------------------------------------------------- 推送
@app.get("/push/public-key")
async def push_public_key():
    """浏览器/App 订阅时要用的 VAPID 公钥"""
    return {"key": vapid.public_key_b64(), "advance_default": 15}


@app.post("/push/subscribe")
async def push_subscribe(body: PushSubscribeIn, uid: str = Depends(current_uid)):
    try:
        endpoint = push_store.save_sub(uid, body.subscription, body.advance,
                                       body.grade_alerts)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return {"ok": True, "endpoint": endpoint, "advance": body.advance,
            "grade_alerts": body.grade_alerts}


@app.post("/push/grade-alerts")
async def push_grade_alerts(enabled: bool = Query(...),
                            uid: str = Depends(current_uid)):
    subs = push_store.list_subs(uid)
    if not subs:
        raise HTTPException(404, "这台设备还没订阅推送")
    for s in subs:
        push_store.set_grade_alerts(s["endpoint"], enabled)
    return {"ok": True, "grade_alerts": enabled, "count": len(subs)}


@app.post("/push/unsubscribe")
async def push_unsubscribe(body: PushUnsubscribeIn, uid: str = Depends(current_uid)):
    push_store.delete_sub(body.endpoint)
    return {"ok": True}


@app.get("/push/status")
async def push_status(uid: str = Depends(current_uid)):
    subs = push_store.list_subs(uid)
    return {
        "count": len(subs),
        "grade_alerts": any(s.get("grade_alerts") for s in subs),
        "subscriptions": [
            {"advance": s["advance"], "enabled": bool(s["enabled"]),
             "grade_alerts": bool(s["grade_alerts"]),
             "endpoint": s["endpoint"][:48] + "…"}
            for s in subs
        ],
    }


@app.post("/push/test")
async def push_test(uid: str = Depends(current_uid)):
    subs = [s for s in push_store.list_subs(uid) if s.get("enabled")]
    if not subs:
        raise HTTPException(404, "这台设备还没订阅推送")
    payload = {"title": "测试通知", "body": "看到这条就说明推送通了", "tag": "test"}
    sent, errors = 0, []
    for s in subs:
        ok, err = push_reminder.send_push(s["subscription"], payload)
        if ok:
            sent += 1
        elif err == "EXPIRED":
            push_store.delete_sub(s["endpoint"])
            errors.append("订阅已过期，已清理")
        else:
            errors.append(err)
    return {"sent": sent, "errors": errors}


# ---------------------------------------------------------------- 作息 / 健康
@app.get("/clock")
async def get_clock(force: bool = False):
    return await spider.refresh_clock() if force else clock.get_clock()


@app.get("/health")
async def health():
    return {"ok": True, "campus": C.HOME}
