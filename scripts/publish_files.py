# -*- coding: utf-8 -*-
"""增量发布：只推指定文件 + 建 Release + 传 APK（请求数最少，抗抖动）

    set GH_TOKEN=ghp_xxx
    python scripts/publish_files.py                    # 推默认的几个新文件 + 发 Release
    python scripts/publish_files.py --only a.md b.py   # 只推指定文件
"""
import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.github.com"
TOKEN = os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN") or ""

DEFAULT_FILES = [
    "docs/release-notes-v2.13.md",
    "scripts/publish_api.py",
    "scripts/check_publish.py",
    "scripts/cleanup_release.py",
    "scripts/publish_files.py",
]


def http(method, url, data=None, ctype="application/json", raw=False, tries=8):
    body = data
    if data is not None and not raw:
        body = json.dumps(data).encode()
    headers = {
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "zonenan-publish-files",
        "Connection": "close",
    }
    if body is not None:
        headers["Content-Type"] = ctype

    last = ""
    for attempt in range(1, tries + 1):
        try:
            req = urllib.request.Request(url, data=body, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=120) as resp:
                payload = resp.read()
                return json.loads(payload) if payload else {}
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "ignore")[:300]
            if e.code in (401, 403):
                raise RuntimeError(f"{method} {url} -> {e.code}: {detail}")
            if e.code == 404:
                return {"__status__": 404}
            if e.code == 422:
                return {"__status__": 422, "detail": detail}
            last = f"{e.code}: {detail}"
        except Exception as e:
            last = f"{type(e).__name__}: {e}"
        wait = min(2 ** attempt, 30)
        print(f"    ! 第 {attempt} 次失败（{last[:80]}），{wait}s 后重试")
        time.sleep(wait)
    raise RuntimeError(f"{method} {url} 连续失败: {last}")


def put_file(owner, repo, branch, rel):
    path = ROOT / rel
    if not path.exists():
        print(f"  ! 跳过不存在: {rel}")
        return False
    rel_posix = rel.replace("\\", "/")
    url = f"{API}/repos/{owner}/{repo}/contents/{urllib.parse.quote(rel_posix)}"
    meta = http("GET", f"{url}?ref={branch}")
    sha = meta.get("sha") if meta and meta.get("__status__") is None else None

    payload = {
        "message": f"chore: 更新 {rel_posix}",
        "content": base64.b64encode(path.read_bytes()).decode(),
        "branch": branch,
    }
    if sha:
        payload["sha"] = sha
    res = http("PUT", url, payload)
    ok = bool(res.get("commit"))
    print(f"  {'✓' if ok else '✗'} {rel_posix}  ({path.stat().st_size} B)")
    return ok


def ensure_release(owner, repo, tag, notes_path, name=None):
    try:
        rel = http("GET", f"{API}/repos/{owner}/{repo}/releases/tags/{tag}")
        if rel.get("html_url"):
            print(f"  · Release {tag} 已存在")
            return rel
    except RuntimeError:
        pass
    notes = (ROOT / notes_path).read_text(encoding="utf-8")
    rel = http("POST", f"{API}/repos/{owner}/{repo}/releases", {
        "tag_name": tag,
        "target_commitish": "main",
        "name": name or f"中南小助手 {tag}",
        "body": notes,
        "draft": False,
        "prerelease": False,
    })
    print(f"  ✓ Release 已创建: {rel.get('html_url')}")
    return rel


def upload_apk(owner, repo, rel, apk_path):
    apk = ROOT / apk_path
    if not apk.exists():
        print(f"  ! 找不到 APK: {apk_path}")
        return None
    for asset in rel.get("assets", []):
        if asset["name"] == apk.name:
            http("DELETE", f"{API}/repos/{owner}/{repo}/releases/assets/{asset['id']}")
            print(f"  · 删除旧资产 {apk.name}")
    url = rel["upload_url"].split("{")[0] + "?name=" + urllib.parse.quote(apk.name)
    print(f"  · 上传 {apk.name}（{apk.stat().st_size/1048576:.2f} MB）…")
    asset = http("POST", url, apk.read_bytes(),
                 ctype="application/vnd.android.package-archive", raw=True)
    print(f"  ✓ {asset.get('browser_download_url')}")
    return asset


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--owner", default=os.getenv("GH_OWNER", "mafeifeiniubiqumo-prog"))
    ap.add_argument("--repo", default=os.getenv("GH_REPO", "csu-schedule"))
    ap.add_argument("--branch", default="main")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--tag", default="v2.13")
    ap.add_argument("--notes", default="docs/release-notes-v2.13.md")
    ap.add_argument("--apk", default="release/zn-csu-debug.apk")
    ap.add_argument("--skip-files", action="store_true")
    ap.add_argument("--skip-release", action="store_true")
    args = ap.parse_args()

    if not TOKEN:
        raise SystemExit("缺 GH_TOKEN")

    me = http("GET", f"{API}/user")
    print(f"[*] 登录为 {me.get('login')}")

    files = args.only if args.only else DEFAULT_FILES
    if not args.skip_files:
        print(f"[*] 推送 {len(files)} 个文件")
        for f in files:
            put_file(args.owner, args.repo, args.branch, f)

    if args.skip_release:
        return 0

    print(f"[*] Release {args.tag}")
    rel = ensure_release(args.owner, args.repo, args.tag, args.notes)
    upload_apk(args.owner, args.repo, rel, args.apk)

    print("\n完成：")
    print(f"  仓库    https://github.com/{args.owner}/{args.repo}")
    print(f"  Release https://github.com/{args.owner}/{args.repo}/releases/tag/{args.tag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
