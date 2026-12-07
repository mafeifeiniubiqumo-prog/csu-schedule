# -*- coding: utf-8 -*-
"""签名与凭证：HMAC-SHA256 自签 token / 设备凭证

效仿 zonenan-server 的设备信任模型：
  * 访问 token 短期（默认 30 天），只作会话标识。
  * 设备凭证长期（默认 365 天），绑定 学号 + 设备标识，
    让 App 不必反复提交密码；撤销设备后立即失效。
"""
import base64
import hashlib
import hmac
import json
import time

from internal import config as C


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _b64d(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


def _sign(raw: bytes) -> str:
    return _b64e(hmac.new(C.SECRET.encode(), raw, hashlib.sha256).digest())


def issue(payload: dict, ttl_days: int) -> str:
    body = dict(payload)
    body["exp"] = int(time.time()) + ttl_days * 86400
    raw = json.dumps(body, separators=(",", ":"), sort_keys=True).encode()
    return f"{_b64e(raw)}.{_sign(raw)}"


def verify(token: str, kind: str = None):
    if not token or "." not in token:
        return None
    head, sig = token.rsplit(".", 1)
    try:
        raw = _b64d(head)
    except Exception:
        return None
    if not hmac.compare_digest(sig, _sign(raw)):
        return None
    try:
        payload = json.loads(raw)
    except Exception:
        return None
    if payload.get("exp", 0) < time.time():
        return None
    if kind and payload.get("kind") != kind:
        return None
    return payload


def issue_access(uid: str, device_id: str = "") -> str:
    return issue({"kind": "access", "uid": uid, "dev": device_id},
                 C.TOKEN_TTL_DAYS)


def issue_device(uid: str, device_id: str) -> str:
    return issue({"kind": "device", "uid": uid, "dev": device_id},
                 C.DEVICE_CREDENTIAL_TTL_DAYS)
