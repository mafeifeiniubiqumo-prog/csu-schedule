# -*- coding: utf-8 -*-
"""用 GitHub REST API 发布（绕开被 reset 的 git over HTTPS）

    set GH_TOKEN=ghp_xxx
    python scripts/publish_api.py --owner mafeifeiniubiqumo-prog --repo csu-schedule

流程：读 git ls-files -> 逐个建 blob -> 建 tree -> 建 commit -> 更新 refs/heads/main
      -> 建 release -> 上传 APK
api.github.com 通、github.com:443 被断时用这个。
"""
import argparse
import base64
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.github.com"
TOKEN = os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN") or ""


def req(method, url, data=None, content_type="application/json", raw=False, tries=3):
    body = data
    if data is not None and not raw:
        body = json.dumps(data).encode()
    headers = {
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "zonenan-publish-api",
    }
    if body is not None:
        headers["Content-Type"] = content_type

    last = None
    for attempt in range(1, tries + 1):
        try:
            r = urllib.request.Request(url, data=body, headers=headers, method=method)
            with urllib.request.urlopen(r, timeout=90) as resp:
                payload = resp.read()
                return json.loads(payload) if payload else {}
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "ignore")[:300]
            if e.code in (401, 403, 404):
                raise RuntimeError(f"{method} {url} -> {e.code}: {detail}")
            last = f"{e.code}: {detail}"
        except Exception as e:
            last = str(e)
        time.sleep(2 * attempt)
    raise RuntimeError(f"{method} {url} 连续失败: {last}")


def git_files():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True)
    if out.returncode != 0:
        raise SystemExit("git ls-files 失败（需要 git 在 PATH）")
    return [l for l in out.stdout.decode("utf-8").splitlines() if l.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--owner", required=True)
    ap.add_argument("--repo", default="csu-schedule")
    ap.add_argument("--branch", default="main")
    ap.add_argument("--tag", default="v1.1")
    ap.add_argument("--apk", default="release/zn-csu-debug.apk")
    ap.add_argument("--notes", default="docs/release-notes-v1.1.md")
    ap.add_argument("--message", default="chore: 导入 中南课表（服务器 + 本机双模式，含 Android 工程）")
    args = ap.parse_args()

    if not TOKEN:
        raise SystemExit("缺 GH_TOKEN")

    me = req("GET", f"{API}/user")
    print(f"[*] 登录为 {me['login']}")

    # 仓库
    try:
        repo = req("GET", f"{API}/repos/{args.owner}/{args.repo}")
        print(f"[*] 仓库已存在: {repo['html_url']}")
    except RuntimeError:
        repo = req("POST", f"{API}/user/repos", {
            "name": args.repo,
            "description": "中南大学课表 App：服务器模式 + 本机模式，WebView 同源抓取",
            "private": False,
        })
        print(f"[*] 仓库已创建: {repo['html_url']}")

    files = git_files()
    print(f"[*] 待上传文件 {len(files)} 个")

    # 空仓库不能直接建 blob（409），先用 Contents API 种一个提交
    parent = None
    try:
        ref = req("GET", f"{API}/repos/{args.owner}/{args.repo}/git/ref/heads/{args.branch}")
        parent = ref["object"]["sha"]
        print(f"[*] 已有分支 {args.branch}，父提交 {parent[:10]}")
    except RuntimeError:
        seed = base64.b64encode(b"seed\n").decode()
        req("PUT", f"{API}/repos/{args.owner}/{args.repo}/contents/.seed", {
            "message": "chore: init", "content": seed, "branch": args.branch,
        })
        ref = req("GET", f"{API}/repos/{args.owner}/{args.repo}/git/ref/heads/{args.branch}")
        parent = ref["object"]["sha"]
        print(f"[*] 空仓库已种初始提交 {parent[:10]}")

    # 1) blobs
    tree = []
    for i, rel in enumerate(files, 1):
        path = ROOT / rel
        if not path.exists():
            print(f"    ! 跳过不存在: {rel}")
            continue
        content = base64.b64encode(path.read_bytes()).decode()
        blob = req("POST", f"{API}/repos/{args.owner}/{args.repo}/git/blobs",
                   {"content": content, "encoding": "base64"})
        tree.append({"path": rel.replace("\\", "/"), "mode": "100644",
                     "type": "blob", "sha": blob["sha"]})
        if i % 25 == 0 or i == len(files):
            print(f"    blob {i}/{len(files)}")

    # 2) tree
    new_tree = req("POST", f"{API}/repos/{args.owner}/{args.repo}/git/trees", {"tree": tree})
    print(f"[*] tree: {new_tree['sha'][:10]}  条目 {len(new_tree['tree'])}")

    # 3) 父提交（上面已经拿到）
    parents = [parent] if parent else []

    commit = req("POST", f"{API}/repos/{args.owner}/{args.repo}/git/commits",
                 {"message": args.message, "tree": new_tree["sha"], "parents": parents})
    print(f"[*] commit: {commit['sha'][:10]}")

    # 4) 更新 ref
    if parents:
        req("PATCH", f"{API}/repos/{args.owner}/{args.repo}/git/refs/heads/{args.branch}",
            {"sha": commit["sha"], "force": False})
    else:
        req("POST", f"{API}/repos/{args.owner}/{args.repo}/git/refs",
            {"ref": f"refs/heads/{args.branch}", "sha": commit["sha"]})
    print(f"[✓] 分支 {args.branch} -> {commit['sha'][:10]}")

    # 5) release
    notes = (ROOT / args.notes).read_text(encoding="utf-8") if (ROOT / args.notes).exists() else args.tag
    try:
        rel = req("GET", f"{API}/repos/{args.owner}/{args.repo}/releases/tags/{args.tag}")
        print(f"[*] Release {args.tag} 已存在")
    except RuntimeError:
        rel = req("POST", f"{API}/repos/{args.owner}/{args.repo}/releases", {
            "tag_name": args.tag, "target_commitish": args.branch,
            "name": f"中南课表 {args.tag}", "body": notes,
            "draft": False, "prerelease": False,
        })
        print(f"[✓] Release 已创建: {rel['html_url']}")

    # 6) 上传 APK
    apk = ROOT / args.apk
    if not apk.exists():
        print(f"[!] 找不到 APK: {apk}，跳过上传")
        return 0
    name = apk.name
    # 已上传过就先删掉同名资产
    for asset in rel.get("assets", []):
        if asset["name"] == name:
            req("DELETE", f"{API}/repos/{args.owner}/{args.repo}/releases/assets/{asset['id']}")
            print(f"[*] 删除旧资产 {name}")

    upload = rel["upload_url"].split("{")[0] + f"?name={urllib.parse.quote(name)}"
    print(f"[*] 上传 {name}（{apk.stat().st_size/1048576:.2f} MB）…")
    asset = req("POST", upload, apk.read_bytes(),
                content_type="application/vnd.android.package-archive", raw=True, tries=5)
    print(f"[✓] APK: {asset['browser_download_url']}")

    print("\n完成：")
    print(f"  仓库    {repo['html_url']}")
    print(f"  Release {rel['html_url']}")
    return 0


if __name__ == "__main__":
    import urllib.parse  # noqa: E402
    sys.exit(main())
