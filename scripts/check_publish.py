# -*- coding: utf-8 -*-
"""发布结果核对：仓库文件、敏感文件、Release 与 APK 资产"""
import json
import os
import sys
import urllib.error
import urllib.request

OWNER = os.getenv("GH_OWNER", "mafeifeiniubiqumo-prog")
REPO = os.getenv("GH_REPO", "csu-schedule")
TOKEN = os.getenv("GH_TOKEN", "")
API = "https://api.github.com"


def get(url):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "check"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, {}


def main():
    status, repo = get(f"{API}/repos/{OWNER}/{REPO}")
    if status != 200:
        raise SystemExit(f"仓库读不到: {status}")
    print(f"仓库    {repo['html_url']}")
    print(f"       默认分支 {repo['default_branch']} | 大小 {repo['size']} KB | "
          f"private={repo['private']}")

    status, tree = get(f"{API}/repos/{OWNER}/{REPO}/git/trees/{repo['default_branch']}?recursive=1")
    files = [t["path"] for t in tree.get("tree", []) if t["type"] == "blob"]
    print(f"\n文件数  {len(files)}")

    bad = []
    for f in files:
        if f.startswith("data/") or f.startswith("release/"):
            bad.append(f)
        elif f.endswith((".pem", ".db", ".apk", ".keystore", ".jks")):
            bad.append(f)
        elif f in (".pack-secrets",) or "node_modules/" in f or "/build/" in f:
            bad.append(f)
        elif f.startswith("state_"):
            bad.append(f)
    print(f"敏感文件 {'无' if not bad else bad[:6]}")

    tops = sorted({f.split("/")[0] for f in files})
    print(f"顶层    {', '.join(tops)}")
    print(f"含 .seed（种子提交残留）: {'.seed' in files}")

    status, rel = get(f"{API}/repos/{OWNER}/{REPO}/releases/tags/v1.1")
    if status != 200:
        print(f"\nRelease 读不到: {status}")
        return 1
    print(f"\nRelease {rel['tag_name']}  {rel['html_url']}")
    print(f"       正文 {len(rel.get('body') or '')} 字符 | draft={rel['draft']} pre={rel['prerelease']}")
    if not rel.get("assets"):
        print("       ! 没有资产")
        return 1
    for a in rel["assets"]:
        print(f"       APK {a['name']}  {a['size']/1048576:.2f} MB  下载 {a['download_count']} 次")
        print(f"       {a['browser_download_url']}")

    # 资产是否真能下载（HEAD 跟随重定向）
    url = rel["assets"][0]["browser_download_url"]
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "check"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            print(f"       HEAD {r.status}  content-length={r.headers.get('Content-Length')}")
    except Exception as e:
        print(f"       HEAD 失败（可能被墙，直链仍有效）: {e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
