# -*- coding: utf-8 -*-
"""作息时间抓取：从学校官网实时抓，不写死

来源：中南大学官网「作息时间表」（教务系统首页那个链接指过去的就是它）
      https://www.csu.edu.cn/info/1050/1215.htm

拿到的是单节时间（第一节 08:00-08:45 …），再合成本项目用的“大节”表：
      01-02 = 08:00-09:40
      03-04 = 10:00-11:40
      …
三级兜底：实时抓取 -> 本地缓存 -> 内置种子（仅当网络彻底不通时）
"""
import json
import re
import urllib.request
from datetime import datetime, timedelta

from internal import config as C

SOURCES = C.CLOCK_SOURCES
CACHE = C.DATA / "clock.json"
TTL_DAYS = C.CLOCK_TTL_DAYS

CN_DIGITS = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
             "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}

# 网络完全不可用时的种子（数值与官网 2013 版一致）
SEED_SECTIONS = {
    1: ["08:00", "08:45"], 2: ["08:55", "09:40"],
    3: ["10:00", "10:45"], 4: ["10:55", "11:40"],
    5: ["14:00", "14:45"], 6: ["14:55", "15:40"],
    7: ["16:00", "16:45"], 8: ["16:55", "17:40"],
    9: ["19:00", "19:45"], 10: ["19:55", "20:40"],
    11: ["21:00", "21:45"], 12: ["21:55", "22:40"],
}

TEXT_RE = re.compile(
    r"(\d{1,2}\s*[:：]\s*\d{2})\s*[－—\-~至]\s*(\d{1,2}\s*[:：]\s*\d{2})\s*第([一二三四五六七八九十]+)节课"
)


def _cn2int(text):
    if text == "十":
        return 10
    if text.startswith("十"):
        return 10 + CN_DIGITS.get(text[1:], 0)
    if text.endswith("十"):
        return CN_DIGITS.get(text[0], 0) * 10
    if "十" in text:
        a, b = text.split("十", 1)
        return CN_DIGITS.get(a, 0) * 10 + CN_DIGITS.get(b, 0)
    return CN_DIGITS.get(text, 0)


def _norm_time(t):
    h, m = re.split(r"[:：]", t)
    return "%02d:%02d" % (int(h), int(m))


def _fetch(url, timeout=15):
    req = urllib.request.Request(
        url, headers={"User-Agent": C.UA, "Accept-Language": "zh-CN,zh;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    for enc in ("utf-8", "gbk"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "ignore")


def parse_sections(html):
    """官方作息页 -> {节号: [开始, 结束]}"""
    text = re.sub(r"<[^>]+>", " ", html)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&")
    sections = {}
    for m in TEXT_RE.finditer(text):
        start, end = _norm_time(m.group(1)), _norm_time(m.group(2))
        idx = _cn2int(m.group(3))
        if 1 <= idx <= 12:
            sections[idx] = [start, end]
    return sections


def build_blocks(sections):
    """单节 -> 大节，如 '01-02': ['08:00','09:40']"""
    blocks = {}
    for start in range(1, 13, 2):
        a, b = sections.get(start), sections.get(start + 1)
        if not a:
            continue
        end = b[1] if b else a[1]
        blocks["%02d-%02d" % (start, start + 1)] = [a[0], end]
    return blocks


def _load_cache():
    if not CACHE.exists():
        return None
    try:
        data = json.loads(CACHE.read_text(encoding="utf-8"))
    except Exception:
        return None
    try:
        fetched = datetime.fromisoformat(data.get("fetched_at", ""))
    except Exception:
        return None
    data["age_days"] = (datetime.now() - fetched).total_seconds() / 86400
    return data


def _save_cache(payload):
    CACHE.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                     encoding="utf-8")


def _payload(sections, source, origin):
    return {
        "fetched_at": datetime.now().isoformat(timespec="seconds"),
        "source": source,
        "origin": origin,               # live / cache / seed
        "sections": {str(k): v for k, v in sorted(sections.items())},
        "blocks": build_blocks(sections),
    }


def get_clock(force=False, ttl_days=TTL_DAYS):
    """返回作息时间；origin 字段标明来自实时抓取/缓存/种子/离线"""
    cached = _load_cache()

    # 离线模式：一次外网都不碰，只用缓存，没缓存就用内置值
    if C.OFFLINE:
        if cached:
            cached["origin"] = "offline-cache"
            return cached
        payload = _payload({k: list(v) for k, v in SEED_SECTIONS.items()},
                           "builtin-seed", "offline-seed")
        payload["error"] = "offline mode"
        return payload

    if cached and not force and cached.get("age_days", 999) < ttl_days:
        cached["origin"] = "cache"
        return cached

    last_error = ""
    for url in SOURCES:
        try:
            html = _fetch(url)
            sections = parse_sections(html)
            if len(sections) >= 8:            # 至少要抓到 8 节才认
                payload = _payload(sections, url, "live")
                _save_cache(payload)
                return payload
            last_error = f"{url} 只解析到 {len(sections)} 节"
        except Exception as exc:
            last_error = f"{url}: {exc}"

    if cached:
        cached["origin"] = "cache"
        cached["error"] = last_error
        return cached

    payload = _payload({k: list(v) for k, v in SEED_SECTIONS.items()},
                       "builtin-seed", "seed")
    payload["error"] = last_error
    return payload


def section_time(clock, sec):
    """'01-02' -> ('08:00', '09:40')"""
    blocks = (clock or {}).get("blocks") or {}
    value = blocks.get(sec)
    return tuple(value) if value else None


if __name__ == "__main__":
    info = get_clock(force=True)
    print(f"来源: {info['origin']} {info['source']}")
    print(f"抓取时间: {info['fetched_at']}")
    print("单节:")
    for k, v in info["sections"].items():
        print(f"  第{k}节 {v[0]}-{v[1]}")
    print("大节:")
    for k, v in info["blocks"].items():
        print(f"  {k}: {v[0]}-{v[1]}")
    if info.get("error"):
        print("警告:", info["error"])
