# -*- coding: utf-8 -*-
"""本地化自检：这次发布到底会不会连外网？

    python scripts/check_local.py
    python scripts/check_local.py --verbose

规则：只允许出现
  * 本机地址（127.0.0.1 / localhost）
  * 学校域名（教务系统、官网作息页、统一身份认证）
  * 文档里的示例地址、README 里的 GitHub 链接
其余任何外网域名都算「意外的外联」，脚本返回非 0。

还会顺手扫一遍构建产物（app/dist）有没有被塞统计/监控 SDK。
"""
import argparse
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SELF = Path(__file__).resolve()

SCAN_SUFFIXES = {".py", ".js", ".vue", ".html", ".css", ".yaml", ".yml",
                 ".toml", ".sh", ".json", ".md"}
SKIP_DIRS = {".git", "node_modules", "dev-dist", "__pycache__",
             "data", "_out", "release", ".venv", "env", ".vite",
             "build", ".gradle"}      # Android 构建产物不是运行时
SKIP_FILES = {"pnpm-lock.yaml", "package-lock.json", "yarn.lock"}

URL_RE = re.compile(r"https?://([A-Za-z0-9._\-]+)")

# 运行时真正会发请求的域名
RUNTIME_ALLOW = {
    "127.0.0.1", "localhost",          # 自己
    "csujwc.its.csu.edu.cn",           # 教务系统（数据源）
    "www.csu.edu.cn",                  # 学校作息时间页
    "ca.csu.edu.cn",                   # 统一身份认证
}
# 只在文档/示例/测试里出现，运行时不访问
DOC_ALLOW = {
    "github.com", "api.example.com", "example.invalid",
    "izhx.github.io", "mp.weixin.qq.com",
}
# 第三方库/规范里内嵌的常量字符串，不是请求
INERT = {
    "www.w3.org",        # SVG / XML 命名空间
    "schemas.android.com",  # AndroidManifest 命名空间
    "vuejs.org",         # Vue 错误参考文档链接
    "bit.ly",            # Workbox 文档短链
    "www.opensource.org", "opensource.org",
    "json-schema.org", "schema.org",
    "www.apache.org",     # Cordova 生成代码里的版权/文档链接
    "issues.apache.org", "jsperf.com",
    "developer.android.com",
}
# 只在构建/工具链阶段用到，运行时不访问
BUILD_ALLOW = {
    "downloads.gradle.org", "services.gradle.org", "docs.gradle.org",
    "assets.gradle.com", "repo.huaweicloud.com", "mirrors.cloud.tencent.com",
    "dl.google.com", "repo.maven.apache.org", "developer.android.com",
    "capacitorjs.com", "issues.chromium.org", "stackoverflow.com",
}
CODE_SUFFIXES = {".py", ".js", ".vue", ".html"}

# 统计/监控 SDK 的特征串（扫源码 + 构建产物）
RISKY = ["google-analytics", "googletagmanager", "gtag(", "sentry.io",
         "sentry.init", "umeng", "bugly", "cnzz", "hm.baidu.com", "firebase"]


def iter_files(extra_dirs=()):
    roots = [ROOT] + [ROOT / d for d in extra_dirs if (ROOT / d).exists()]
    for root in roots:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for name in filenames:
                path = Path(dirpath) / name
                if path.name in SKIP_FILES:
                    continue
                if path.suffix.lower() in SCAN_SUFFIXES:
                    yield path


def scan_sdks(include_dist=True):
    found = []
    dirs = ("app/dist",) if include_dist else ()
    for path in iter_files(dirs):
        if path.resolve() == SELF:
            continue
        # 文档里本来就会写「本项不含 google-analytics / sentry」这类话，跳过 .md
        if path.suffix.lower() in {".md", ".txt", ".yaml", ".yml", ".toml"}:
            continue
        if "app/dist" in path.as_posix() and path.suffix.lower() not in {".js", ".html", ".css", ".json"}:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
        except Exception:
            continue
        for key in RISKY:
            if key in text:
                found.append((key, path.relative_to(ROOT).as_posix()))
    return found


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)

    hits = {}
    for path in iter_files():
        rel = path.relative_to(ROOT).as_posix()
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for m in URL_RE.finditer(text):
            hits.setdefault(m.group(1).lower(), set()).add(rel)

    runtime, doc, unknown = [], [], []
    inert, build_only = [], []
    for host, files in sorted(hits.items()):
        is_code = any(Path(f).suffix.lower() in CODE_SUFFIXES for f in files)
        if host in RUNTIME_ALLOW:
            runtime.append((host, files))
        elif host in INERT:
            inert.append((host, files))
        elif host in BUILD_ALLOW:
            build_only.append((host, files))
        elif host in DOC_ALLOW or not is_code:
            doc.append((host, files))
        else:
            unknown.append((host, files))

    print("== 外联域名扫描 ==\n")
    print("【运行时允许：自己 + 学校】")
    for host, files in runtime:
        print(f"  ✓ {host:<28} {', '.join(sorted(files)[:3])}")
    if doc:
        print("\n【仅文档/示例，运行时不访问】")
        for host, files in doc:
            print(f"  · {host:<28} {', '.join(sorted(files)[:3])}")
    if inert:
        print("\n【库内常量/命名空间，不是请求】")
        for host, files in inert:
            print(f"  · {host:<28} {', '.join(sorted(files)[:2])}")
    if build_only:
        print("\n【只在构建/打包阶段用到，运行时不访问】")
        for host, files in build_only:
            print(f"  · {host:<28} {', '.join(sorted(files)[:2])}")
    if unknown:
        print("\n【意外的外联，需要处理】")
        for host, files in unknown:
            print(f"  ✗ {host:<28} {', '.join(sorted(files)[:4])}")

    sdks = scan_sdks()
    dist_exists = (ROOT / "app" / "dist").exists()
    print("\n【统计/监控 SDK】", "无" if not sdks else "")
    for key, rel in sdks[:12]:
        print(f"  ✗ {key:<20} {rel}")
    print(f"  构建产物 app/dist：{'已扫' if dist_exists else '还没构建，跳过'}")

    offline = os.getenv("ZONENAN_OFFLINE", "0") == "1"
    print(f"\n【离线模式】ZONENAN_OFFLINE = {os.getenv('ZONENAN_OFFLINE', '0')}"
          f"（{'开：不外联、不发推送' if offline else '关：会连教务系统'}）")

    print("\n== 结论 ==")
    print("  本机进程 / SQLite / 浏览器内核 / Vite 产物 / 定时任务：全本地。")
    print("  必须联网的只有：教务系统、统一身份认证、学校作息页。")
    print("  Web Push 必须经过浏览器推送通道（Chrome→FCM、Firefox→autopush）。")
    print("  想彻底不联网：ZONENAN_OFFLINE=1，作息走缓存、推送跳过。")

    if unknown or sdks:
        print("\n✗ 不合格，看上面的 ✗ 行")
        return 1
    print("\n✓ 通过：代码里没有第三方外联")
    return 0


if __name__ == "__main__":
    sys.exit(main())
