# -*- coding: utf-8 -*-
"""打包：产出**不含任何个人数据**的发布包

    python scripts/pack.py                 # 生成 release/zonenan-csu-<日期>.zip
    python scripts/pack.py --verify-only   # 只检查现有包

排除的东西（宁可多排，不可漏排）：
  data/                登录态 state_*.json（含教务 Cookie）、app.db、课表 json/csv/ics、原始 HTML
  docs/screenshots/    本地截图（里面有真实课表）
  deploy/.env          生产密钥
  app/node_modules     依赖
  app/dist             构建产物
  *.pem                VAPID 私钥
  tests/_out           测试产物
  __pycache__ / *.pyc
"""
import argparse
import os
import sys
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASE = ROOT / "release"

INCLUDE = [
    "README.md", "cli.py", "requirements.txt", "manage.sh", ".gitignore",
    "internal", "server", "app", "deploy", "docs", "tests", "scripts",
]

EXCLUDE_DIR_NAMES = {
    ".git", ".github", "node_modules", "dist", "dev-dist", ".vite",
    "__pycache__", "data", "_out", "screenshots", "release", ".venv", "env",
}

EXCLUDE_FILE_NAMES = {".env", ".env.local", "app.db", "clock.json"}
EXCLUDE_SUFFIXES = {".pyc", ".pyo", ".db", ".pem", ".log", ".ics", ".tmp"}
# 路径里带这些片段的文件不进包（Android 构建产物、生成的 web assets 副本）
EXCLUDE_SUBSTR = (
    "android/app/src/main/assets/public",
    "android/.gradle",
    "android/build",
    "android/app/build",
    "android/local.properties",
    "android/.idea",
    "android/app/src/main/assets/capacitor.config.json",
)

TEXT_SUFFIXES = {
    ".py", ".js", ".vue", ".md", ".json", ".yaml", ".yml", ".html",
    ".sh", ".txt", ".css", ".toml", ".ini",
}

# 内容扫描只查“个人信息”类标记；结构性标记（state_、vapid_private）是正常代码标识，
# 只在文件名层面拦截，不做全文搜索，否则会把源码自己扫出来。
# 个人标记从本地 .pack-secrets 或环境变量读，打包脚本本身不含任何个人数据
DEFAULT_FORBIDDEN = []
SECRET_FILE = ROOT / ".pack-secrets"


def iter_files():
    for item in INCLUDE:
        path = ROOT / item
        if not path.exists():
            continue
        if path.is_file():
            yield path
            continue
        for dirpath, dirnames, filenames in os.walk(path):
            dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIR_NAMES]
            for name in filenames:
                f = Path(dirpath) / name
                rel = f.relative_to(ROOT).as_posix()
                if any(part in rel for part in EXCLUDE_SUBSTR):
                    continue
                # 任何 build 产物目录都不进包
                if "/build/" in rel or rel.endswith("/build"):
                    continue
                if name in EXCLUDE_FILE_NAMES:
                    continue
                if f.suffix.lower() in EXCLUDE_SUFFIXES:
                    continue
                if name.startswith("state_") and name.endswith(".json"):
                    continue
                yield f


def build(out: Path) -> zipfile.ZipFile:
    files = sorted(set(iter_files()))
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            zf.write(f, f.relative_to(ROOT).as_posix())
    return out, len(files)


def forbidden_list(extra):
    markers = list(DEFAULT_FORBIDDEN)
    if SECRET_FILE.exists():
        for line in SECRET_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                markers.append(line)
    env = os.getenv("PACK_SECRETS", "")
    markers += [m.strip() for m in env.split(",") if m.strip()]
    markers += list(extra or [])
    return [m for m in dict.fromkeys(markers) if m]


def verify(zip_path: Path, extra_forbidden=None) -> bool:
    markers = forbidden_list(extra_forbidden)
    problems = []
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        if not names:
            problems.append("包是空的")

        for name in names:
            low = name.lower()
            if low.startswith("data/") or "/data/" in low:
                problems.append(f"包含私有数据目录: {name}")
            if Path(low).name.startswith("state_"):
                problems.append(f"包含登录态文件: {name}")
            if low.endswith((".db", ".pem", ".ics", ".log")):
                problems.append(f"包含不该发布的文件: {name}")
            if low.endswith("deploy/.env"):
                problems.append(f"包含生产环境变量: {name}")
            if "screenshots/" in low:
                problems.append(f"包含本地截图: {name}")
            if "node_modules/" in low:
                problems.append(f"包含依赖目录: {name}")

        for name in names:
            if Path(name).suffix.lower() not in TEXT_SUFFIXES:
                continue
            try:
                text = zf.read(name).decode("utf-8", "ignore")
            except Exception:
                continue
            for marker in markers:
                if marker and marker in text:
                    problems.append(f"{name} 里出现敏感标记「{marker}」")

    print(f"\n== 打包校验：{zip_path.name} ==")
    print(f"  文件数: {len(names)}")
    print(f"  包大小: {zip_path.stat().st_size / 1024:.1f} KB")
    print(f"  敏感标记: {', '.join(markers)}")
    if problems:
        print("  ✗ 不合格:")
        seen = set()
        for p in problems:
            if p in seen:
                continue
            seen.add(p)
            print("    - " + p)
        return False
    print("  ✓ 通过：没有个人数据、登录态、密钥、截图")
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description="打不含个人数据的发布包")
    ap.add_argument("--out", help="输出路径")
    ap.add_argument("--verify-only", action="store_true")
    ap.add_argument("--forbid", action="append", help="额外敏感标记，可多次")
    args = ap.parse_args(argv)

    if args.verify_only:
        zips = sorted(RELEASE.glob("*.zip"))
        if not zips:
            raise SystemExit("release/ 下没有 zip")
        return 0 if verify(zips[-1], args.forbid) else 1

    name = args.out or f"zonenan-csu-{datetime.now():%Y%m%d-%H%M}.zip"
    out = Path(name)
    if not out.is_absolute():
        out = RELEASE / out
    out, count = build(out)
    print(f"[*] 已打包 {count} 个文件 -> {out}")
    ok = verify(out, args.forbid)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
