# -*- coding: utf-8 -*-
"""接口出入参模型"""
from pydantic import BaseModel, Field


class CampusLoginIn(BaseModel):
    """校园账号登录：密码只在这一次请求里用，服务端不保存"""
    username: str = Field(..., description="学号")
    password: str = Field(..., description="教务系统密码，仅用于本次登录")
    device_id: str = Field("", description="客户端生成的设备标识")
    xnm: str | None = Field(None, description="学年，不传=教务当前学期")
    xqm: str | None = Field(None, description="学期 3/12/16，不传=当前")
    refresh_clock: bool = False


class RestoreIn(BaseModel):
    device_credential: str
    device_id: str = ""


class PushSubscribeIn(BaseModel):
    subscription: dict
    advance: int = Field(15, ge=1, le=120, description="提前多少分钟提醒")
    grade_alerts: bool = Field(True, description="是否接收出分提醒")


class PushUnsubscribeIn(BaseModel):
    endpoint: str


class CampusLoginOut(BaseModel):
    token: str
    device_credential: str
    uid: str
    semester: str | None
    first_monday: str | None
    count: int
    remarks: int
    clock_origin: str
    sources: dict
