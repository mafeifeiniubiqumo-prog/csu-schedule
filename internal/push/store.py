# -*- coding: utf-8 -*-
"""推送订阅、发送记录、成绩快照"""
import json
from datetime import datetime, timedelta

from internal.store import db


def _columns(c, table):
    try:
        return {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}
    except Exception:
        return set()


def schema():
    with db.conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS push_subs (
            endpoint      TEXT PRIMARY KEY,
            uid           TEXT NOT NULL,
            payload       TEXT NOT NULL,
            advance       INTEGER DEFAULT 15,
            enabled       INTEGER DEFAULT 1,
            grade_alerts  INTEGER DEFAULT 1,
            created_at    TEXT,
            updated_at    TEXT
        );
        CREATE TABLE IF NOT EXISTS push_log (
            key     TEXT PRIMARY KEY,
            uid     TEXT,
            sent_at TEXT
        );
        CREATE TABLE IF NOT EXISTS grade_seen (
            uid        TEXT NOT NULL,
            key        TEXT NOT NULL,
            score      TEXT,
            updated_at TEXT,
            PRIMARY KEY (uid, key)
        );
        """)
        # 老库没有 grade_alerts 时补上
        if "grade_alerts" not in _columns(c, "push_subs"):
            c.execute("ALTER TABLE push_subs ADD COLUMN grade_alerts INTEGER DEFAULT 1")


def save_sub(uid: str, subscription: dict, advance: int = 15,
             grade_alerts: bool = True):
    schema()
    endpoint = subscription.get("endpoint")
    if not endpoint:
        raise ValueError("subscription 缺 endpoint")
    now = datetime.now().isoformat(timespec="seconds")
    with db.conn() as c:
        c.execute("""INSERT INTO push_subs(endpoint, uid, payload, advance,
                                          enabled, grade_alerts, created_at, updated_at)
                     VALUES(?,?,?,?,1,?,?,?)
                     ON CONFLICT(endpoint) DO UPDATE SET
                       uid=excluded.uid, payload=excluded.payload,
                       advance=excluded.advance, enabled=1,
                       grade_alerts=excluded.grade_alerts,
                       updated_at=excluded.updated_at""",
                  (endpoint, uid, json.dumps(subscription, ensure_ascii=False),
                   int(advance), 1 if grade_alerts else 0, now, now))
    return endpoint


def set_grade_alerts(endpoint: str, enabled: bool):
    schema()
    with db.conn() as c:
        c.execute("UPDATE push_subs SET grade_alerts=? WHERE endpoint=?",
                  (1 if enabled else 0, endpoint))


def delete_sub(endpoint: str):
    schema()
    with db.conn() as c:
        c.execute("DELETE FROM push_subs WHERE endpoint=?", (endpoint,))


def set_enabled(endpoint: str, enabled: bool):
    schema()
    with db.conn() as c:
        c.execute("UPDATE push_subs SET enabled=? WHERE endpoint=?",
                  (1 if enabled else 0, endpoint))


def list_subs(uid: str = None):
    schema()
    sql = "SELECT * FROM push_subs"
    args = ()
    if uid:
        sql += " WHERE uid=?"
        args = (uid,)
    with db.conn() as c:
        rows = c.execute(sql, args).fetchall()
    out = []
    for r in rows:
        item = dict(r)
        item["subscription"] = json.loads(item.pop("payload"))
        out.append(item)
    return out


def grade_alert_uids():
    """开了出分提醒、且有有效订阅的学号"""
    schema()
    with db.conn() as c:
        rows = c.execute(
            """SELECT DISTINCT uid FROM push_subs
               WHERE enabled=1 AND grade_alerts=1""").fetchall()
    return [r["uid"] for r in rows]


def mark_sent(key: str, uid: str = ""):
    schema()
    with db.conn() as c:
        c.execute("INSERT OR REPLACE INTO push_log(key, uid, sent_at) VALUES(?,?,?)",
                  (key, uid, datetime.now().isoformat(timespec="seconds")))


def sent_keys(max_age_hours: int = 48):
    schema()
    since = (datetime.now() - timedelta(hours=max_age_hours)).isoformat(timespec="seconds")
    with db.conn() as c:
        rows = c.execute("SELECT key FROM push_log WHERE sent_at >= ?", (since,)).fetchall()
    return {r["key"] for r in rows}


def prune_log(max_age_hours: int = 72):
    schema()
    since = (datetime.now() - timedelta(hours=max_age_hours)).isoformat(timespec="seconds")
    with db.conn() as c:
        c.execute("DELETE FROM push_log WHERE sent_at < ?", (since,))


# ---------------------------------------------------------------- 成绩快照
def get_grade_seen(uid: str) -> dict:
    schema()
    with db.conn() as c:
        rows = c.execute("SELECT key, score FROM grade_seen WHERE uid=?",
                         (uid,)).fetchall()
    return {r["key"]: r["score"] for r in rows}


def save_grade_seen(uid: str, mapping: dict):
    if not mapping:
        return
    schema()
    now = datetime.now().isoformat(timespec="seconds")
    with db.conn() as c:
        c.executemany(
            """INSERT INTO grade_seen(uid, key, score, updated_at) VALUES(?,?,?,?)
               ON CONFLICT(uid, key) DO UPDATE SET
                 score=excluded.score, updated_at=excluded.updated_at""",
            [(uid, k, v, now) for k, v in mapping.items()])
