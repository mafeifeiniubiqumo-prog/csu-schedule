# -*- coding: utf-8 -*-
"""SQLite 存取：用户登录态 + 课表缓存 + token"""
import json
import secrets
import sqlite3
from datetime import datetime

from internal import config as C

DB = C.DB_PATH


def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def init():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            uid        TEXT PRIMARY KEY,
            state_file TEXT NOT NULL,
            token      TEXT UNIQUE,
            created_at TEXT,
            updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS schedules (
            uid        TEXT PRIMARY KEY,
            payload    TEXT,
            updated_at TEXT
        );
        """)


def upsert_user(uid: str, token: str = None):
    init()
    token = token or secrets.token_urlsafe(24)
    now = datetime.now().isoformat(timespec="seconds")
    with conn() as c:
        c.execute("""INSERT INTO users(uid, state_file, token, created_at, updated_at)
                     VALUES(?,?,?,?,?)
                     ON CONFLICT(uid) DO UPDATE SET
                       token=excluded.token, updated_at=excluded.updated_at""",
                  (uid, str(C.state_path(uid)), token, now, now))
    return token


def get_user(uid: str):
    init()
    with conn() as c:
        row = c.execute("SELECT * FROM users WHERE uid=?", (uid,)).fetchone()
    return dict(row) if row else None


def auth(token: str):
    init()
    with conn() as c:
        row = c.execute("SELECT * FROM users WHERE token=?", (token,)).fetchone()
    if not row:
        return None
    return {"uid": row["uid"], "state_file": row["state_file"]}


def save_schedule(uid: str, payload: dict):
    init()
    now = datetime.now().isoformat(timespec="seconds")
    with conn() as c:
        c.execute("""INSERT INTO schedules(uid, payload, updated_at) VALUES(?,?,?)
                     ON CONFLICT(uid) DO UPDATE SET
                       payload=excluded.payload, updated_at=excluded.updated_at""",
                  (uid, json.dumps(payload, ensure_ascii=False), now))


def get_schedule(uid: str):
    init()
    with conn() as c:
        row = c.execute("SELECT payload, updated_at FROM schedules WHERE uid=?",
                        (uid,)).fetchone()
    if not row:
        return None
    data = json.loads(row["payload"])
    data["updated_at"] = row["updated_at"]
    return data
