# -*- coding: utf-8 -*-
"""分块下载 Gradle 发行包（专治「下到一半被 reset」）

    python scripts/fetch_gradle.py
    python scripts/fetch_gradle.py --url <镜像> --out C:\\Android\\gradle-9.8.2-bin.zip

思路：按 2MB 分块发 Range 请求，每块独立重试、独立校验，写进同一个文件；
连接被重置只会丢一块，不会把整个下载作废。下完用 zipfile 校验完整性。
"""
import argparse
import os
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

CHUNK = 2 * 1024 * 1024
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

MIRRORS = [
    "https://downloads.gradle.org/distributions/gradle-{v}-bin.zip",
    "https://services.gradle.org/distributions/gradle-{v}-bin.zip",
    "https://repo.huaweicloud.com/gradle/gradle-{v}-bin.zip",
    "https://mirrors.cloud.tencent.com/gradle/gradle-{v}-bin.zip",
]


def size_of(url, timeout=20):
    req = urllib.request.Request(url, method="HEAD", headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return int(resp.headers.get("Content-Length") or 0)


def fetch_range(url, start, end, timeout=60):
    req = urllib.request.Request(
        url, headers={**UA, "Range": f"bytes={start}-{end}"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status not in (200, 206):
            raise RuntimeError(f"HTTP {resp.status}")
        return resp.read()


def download(url, out: Path, total: int, retries_per_chunk=8):
    out.parent.mkdir(parents=True, exist_ok=True)
    done = out.stat().st_size if out.exists() else 0
    if done > total:
        out.unlink()
        done = 0
    if done:
        print(f"[*] 续传：已有 {done/1048576:.1f} MB / {total/1048576:.1f} MB")

    pos = done
    while pos < total:
        end = min(pos + CHUNK - 1, total - 1)
        ok = False
        for attempt in range(1, retries_per_chunk + 1):
            try:
                data = fetch_range(url, pos, end)
                if len(data) != end - pos + 1:
                    raise RuntimeError(f"长度不对 {len(data)} != {end-pos+1}")
                with out.open("ab") as f:
                    f.write(data)
                pos = end + 1
                pct = pos * 100 / total
                bar = "#" * int(pct // 4)
                print(f"\r[{bar:<25}] {pos/1048576:6.1f}/{total/1048576:.1f} MB "
                      f"({pct:5.1f}%)", end="", flush=True)
                ok = True
                break
            except Exception as exc:
                wait = min(2 * attempt, 10)
                print(f"\n  ! 块 {pos//CHUNK} 第 {attempt} 次失败: {exc}，{wait}s 后重试",
                      flush=True)
                time.sleep(wait)
        if not ok:
            raise RuntimeError(f"块 {pos//CHUNK} 连续失败，换镜像")
    print()
    return out


def verify(path: Path) -> bool:
    try:
        with zipfile.ZipFile(path) as z:
            return z.testzip() is None and len(z.namelist()) > 100
    except Exception as exc:
        print(f"[!] 校验失败: {exc}")
        return False


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="9.8.2")
    ap.add_argument("--out", default=r"C:\Android\gradle-9.8.2-bin.zip")
    ap.add_argument("--url")
    args = ap.parse_args(argv)

    out = Path(args.out)
    if out.exists() and verify(out):
        print(f"[✓] 已有可用文件: {out} ({out.stat().st_size/1048576:.1f} MB)")
        return 0

    urls = [args.url] if args.url else [m.format(v=args.version) for m in MIRRORS]

    # 先找能报总长的镜像
    total, url = 0, None
    for u in urls:
        try:
            total = size_of(u)
            if total > 50 * 1024 * 1024:
                url = u
                print(f"[*] 使用镜像: {u}（{total/1048576:.1f} MB）")
                break
        except Exception as exc:
            print(f"[.] {u} -> {exc}")
            continue
    if not url:
        print("[✗] 所有镜像都拿不到大小")
        return 1

    try:
        download(url, out, total)
    except Exception as exc:
        print(f"\n[!] 当前镜像失败: {exc}")
        for u in urls:
            if u == url:
                continue
            try:
                t = size_of(u)
                if t <= 0:
                    continue
                print(f"[*] 换镜像: {u}")
                download(u, out, t)
                break
            except Exception as e2:
                print(f"[.] {u} -> {e2}")
        else:
            print("[✗] 全部镜像都失败")
            return 1

    if verify(out):
        print(f"[✓] 下载完成并校验通过: {out} ({out.stat().st_size/1048576:.1f} MB)")
        return 0
    print("[✗] 文件校验不通过，删掉重来")
    return 1


if __name__ == "__main__":
    sys.exit(main())
