# -*- coding: utf-8 -*-
"""Web Push（VAPID）密钥管理

密钥落盘在 data/ 下，**不随仓库/镜像分发**（打包脚本会排除）。
生产建议用环境变量 ZONENAN_VAPID_PRIVATE 指定私钥路径。
"""
import base64
import os
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from py_vapid import Vapid

from internal import config as C

DEFAULT_KEY = C.DATA / "vapid_private.pem"


def key_path() -> Path:
    env = os.getenv("ZONENAN_VAPID_PRIVATE")
    return Path(env) if env else DEFAULT_KEY


def get_vapid(create=True) -> Vapid | None:
    path = key_path()
    if path.exists():
        return Vapid.from_file(str(path))
    if not create:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    vapid = Vapid()
    vapid.generate_keys()
    vapid.save_key(str(path))
    print(f"[push] 生成 VAPID 私钥 -> {path}")
    return vapid


def public_key_b64(vapid: Vapid = None) -> str:
    """给浏览器的 applicationServerKey（base64url，去掉 padding）"""
    vapid = vapid or get_vapid()
    if not vapid:
        return ""
    raw = vapid.public_key.public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def claims() -> dict:
    sub = os.getenv("ZONENAN_VAPID_SUB", "mailto:admin@example.com")
    return {"sub": sub}


if __name__ == "__main__":
    v = get_vapid()
    print("私钥:", key_path())
    print("公钥:", public_key_b64(v))
    print("长度:", len(public_key_b64(v)))
