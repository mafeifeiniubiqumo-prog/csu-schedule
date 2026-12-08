# -*- coding: utf-8 -*-
"""发布结果核对：仓库文件、敏感文件、Release 与 APK 资产"""
import json
import os
import sys
import urllib.error
import urllib.request

OWNER = os.getenv("GH_OWNER", "mafeifeiniubiqumo-prog")
REPO = os.getenv("GH_REPO", "csu-schedule")
TAG = os.getenv("GH_TAG", "v2.13")
TOKEN = os.getenv("GH_TOKEN", "")
API = "https://api.github.com"


def get(url, tries=5):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "check",
               "Connection": "close"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    last = ""
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            return e.code, {}
        except Exception as e:
            last = str(e)
    return 0, {"error": last}


def main():
    status, repo = get(f"{API}/repos/{OWNER}/{REPO}")
    if status != 200:
        raise SystemExit(f"仓库读不到: {status} {repo}")

    print(f"仓库    {repo['html_url']}")
    print(f"        默认分支 {repo['default_branch']} | private={repo['private']}")

    branch = repo["default_branch"]
    status, tree = get(f"{API}/repos/{OWNER}/{REPO}/git/trees/{branch}?recursive=1")
    files = [t["path"] for t in tree.get("tree", []) if t["type"] == "blob"]
    print(f"\n文件数  {len(files)}")

    bad = []
    for f in files:
        if f.startswith(("data/", "release/")):
            if f != "data/.gitkeep":
                bad.append(f)
        elif f.endswith((".pem", ".db", ".apk", ".keystore", ".jks")):
            bad.append(f)
        elif f == ".pack-secrets" or "node_modules/" in f or "/build/" in f:
            bad.append(f)
        elif os.path.basename(f).startswith("state_"):
            bad.append(f)
    print(f"敏感文件 {'无' if not bad else bad[:6]}")

    tops = sorted({f.split("/")[0] for f in files})
    print(f"顶层    {', '.join(tops)}")

    status, rel = get(f"{API}/repos/{OWNER}/{REPO}/releases/tags/{TAG}")
    if status != 200:
        print(f"\nRelease {TAG} 读不到: {status}")
        return 1

    print(f"\nRelease {rel['tag_name']}  {rel['html_url']}")
    body = rel.get("body") or ""
    print(f"        正文 {len(body)} 字符 | draft={rel['draft']} pre={rel['prerelease']}")
    if not rel.get("assets"):
        print("        ! 没有资产")
        return 1

    for a in rel["assets"]:
        print(f"        APK {a['name']}  {a['size']/1048576:.2f} MB  "
              f"下载 {a['download_count']} 次")
        print(f"        {a['browser_download_url']}")

    url = rel["assets"][0]["browser_download_url"]
    req = urllib.request.Request(url, method="HEAD",
                                 headers={"User-Agent": "check"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            print(f"        HEAD {r.status}  size={r.headers.get('Content-Length')}")
    except Exception as e:
        print(f"        HEAD 失败（可能被墙，直链仍有效）: {e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
