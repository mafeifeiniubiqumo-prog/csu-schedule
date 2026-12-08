# -*- coding: utf-8 -*-
"""删除指定 tag 的旧 release 与 tag（发布前清理用）"""
import json
import os
import sys
import urllib.error
import urllib.request

OWNER = os.getenv("GH_OWNER", "mafeifeiniubiqumo-prog")
REPO = os.getenv("GH_REPO", "csu-schedule")
TOKEN = os.getenv("GH_TOKEN", "")
API = "https://api.github.com"
H = {
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
    "User-Agent": "cleanup",
}


def call(method, url):
    req = urllib.request.Request(url, headers=H, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, (json.loads(r.read()) if r.length else {})
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode("utf-8", "ignore")[:200]}


def main():
    for tag in sys.argv[1:] or ["v1.1"]:
        status, rel = call("GET", f"{API}/repos/{OWNER}/{REPO}/releases/tags/{tag}")
        if status == 200:
            code, _ = call("DELETE", f"{API}/repos/{OWNER}/{REPO}/releases/{rel['id']}")
            print(f"release {tag}: DELETE -> {code}")
        else:
            print(f"release {tag}: 不存在 ({status})")

        code, body = call("DELETE", f"{API}/repos/{OWNER}/{REPO}/git/refs/tags/{tag}")
        print(f"tag {tag}: DELETE -> {code}" + ("" if code < 400 else f" {body}"))


if __name__ == "__main__":
    main()
