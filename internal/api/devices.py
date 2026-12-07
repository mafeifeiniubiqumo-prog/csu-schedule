# -*- coding: utf-8 -*-
"""设备信任：签发/校验/撤销

devices 表存 学号 + 设备标识；凭证本身是签名 JWT 风格串，
每次校验都回查表，撤销后立即失效。
"""
import sqlite3

from internal import config as C
from internal.store import db


def schema():
    with db.conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS devices (
            device_id  TEXT PRIMARY KEY,
            uid        TEXT NOT NULL,
            created_at TEXT,
            revoked    INTEGER DEFAULT 0
        );
        """)


def trust(uid: str, device_id: str):
    if not device_id:
        return
    schema()
    with db.conn() as c:
        c.execute("""INSERT INTO devices(device_id, uid, created_at, revoked)
                     VALUES(?,?,datetime('now'),0)
                     ON CONFLICT(device_id) DO UPDATE SET uid=excluded.uid""",
                  (device_id, uid))


def is_trusted(uid: str, device_id: str) -> bool:
    if not device_id:
        return False
    schema()
    with db.conn() as c:
        row = c.execute(
            "SELECT uid, revoked FROM devices WHERE device_id=?",
            (device_id,)).fetchone()
    return bool(row and row["uid"] == uid and not row["revoked"])


def revoke(device_id: str):
    schema()
    with db.conn() as c:
        c.execute("UPDATE devices SET revoked=1 WHERE device_id=?", (device_id,))
