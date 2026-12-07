# -*- coding: utf-8 -*-
"""Android 工程体检：不编译，只检查「能不能直接 Build」

    python scripts/check_android.py
"""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AND = ROOT / "app" / "android"
MAIN = AND / "app" / "src" / "main"
RES = MAIN / "res"
NS = "{http://schemas.android.com/apk/res/android}"

problems = []
notes = []


def ok(msg):
    print(f"  ✓ {msg}")


def bad(msg):
    problems.append(msg)
    print(f"  ✗ {msg}")


def check_project():
    print("\n[工程结构]")
    for rel in ("build.gradle", "settings.gradle", "gradle.properties",
                "variables.gradle", "gradlew.bat",
                "gradle/wrapper/gradle-wrapper.jar"):
        (ok if (AND / rel).exists() else bad)(f"android/{rel}")


def check_manifest():
    print("\n[AndroidManifest]")
    path = MAIN / "AndroidManifest.xml"
    if not path.exists():
        return bad("缺 AndroidManifest.xml")
    root = ET.parse(path).getroot()
    app = root.find("application")
    cleartext = app.get(NS + "usesCleartextTraffic")
    (ok if cleartext == "true" else bad)(
        f"usesCleartextTraffic = {cleartext}（教务系统是 http，必须开）")

    perms = [p.get(NS + "name").split(".")[-1] for p in root.findall("uses-permission")]
    for need in ("INTERNET", "POST_NOTIFICATIONS"):
        (ok if need in perms else bad)(f"权限 {need}  {'已声明' if need in perms else '缺失'}")
    print(f"    全部权限: {perms}")


def check_icons():
    print("\n[图标]")
    densities = ("mdpi", "hdpi", "xhdpi", "xxhdpi", "xxxhdpi")
    missing = []
    for d in densities:
        for name in ("ic_launcher.png", "ic_launcher_round.png",
                     "ic_launcher_foreground.png"):
            p = RES / f"mipmap-{d}" / name
            if not p.exists() or p.stat().st_size < 200:
                missing.append(f"{d}/{name}")
    (bad if missing else ok)("五套密度图标齐全" if not missing else f"缺图标: {missing[:5]}")
    adaptive = list((RES / "mipmap-anydpi-v26").glob("*.xml"))
    (ok if adaptive else bad)(f"自适应图标 xml {len(adaptive)} 个")
    bg = RES / "values" / "ic_launcher_background.xml"
    if bg.exists():
        text = bg.read_text(encoding="utf-8")
        ok("自定义背景色 " + ("#0b6bcb" if "#0b6bcb" in text else "(默认白)"))


def check_strings():
    print("\n[应用名]")
    path = RES / "values" / "strings.xml"
    if not path.exists():
        return bad("缺 strings.xml")
    text = path.read_text(encoding="utf-8")
    (ok if ("中南小助手" in text or "中南课表" in text) else bad)("app_name 已设置")
    (ok if "com.example.zonenan" in text else notes.append("包名不是 com.example.zonenan"))


def check_plugins():
    print("\n[插件]")
    cfg_path = MAIN / "assets" / "capacitor.config.json"
    if cfg_path.exists():
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        ok(f"appId={cfg.get('appId')}  webDir={cfg.get('webDir')}")
    else:
        bad("assets/capacitor.config.json 缺失（先跑 cap sync）")

    assets = MAIN / "assets" / "public" / "index.html"
    (ok if assets.exists() else bad)("web 产物已同步到 assets/public（cap sync）")

    settings = AND / "capacitor.settings.gradle"
    if settings.exists():
        text = settings.read_text(encoding="utf-8")
        (ok if "local-notifications" in text else bad)(
            "Capacitor 插件已挂上 gradle: local-notifications")

    # Cordova 插件会被拷进 capacitor-cordova-android-plugins 的 java 目录
    cordova_java = (AND / "capacitor-cordova-android-plugins" / "src" / "main"
                    / "java" / "org" / "apache" / "cordova" / "inappbrowser")
    (ok if cordova_java.exists() else bad)(
        "Cordova 插件已拷入: inappbrowser" if cordova_java.exists()
        else "Cordova 插件缺失: inappbrowser")


def check_toolchain():
    print("\n[本机工具链]")
    import os
    import shutil
    java = shutil.which("java")
    if java:
        ok(f"JDK: {java}")
    else:
        bad("没有 java（需要 JDK 17 或 21）")

    android_home = os.getenv("ANDROID_HOME") or os.getenv("ANDROID_SDK_ROOT")
    if android_home and Path(android_home).exists():
        ok(f"Android SDK: {android_home}")
    else:
        notes.append("没检测到 ANDROID_HOME：直接用 Android Studio 打开 android/ 目录也行")
        print("  · ANDROID_HOME 未设置（Android Studio 打开时会自动配置）")


def main():
    print("== Android 工程体检 ==")
    check_project()
    check_manifest()
    check_icons()
    check_strings()
    check_plugins()
    check_toolchain()

    print("\n== 结论 ==")
    if problems:
        print(f"  ✗ {len(problems)} 个问题：")
        for p in problems:
            print("    - " + p)
        return 1
    print("  ✓ 工程完整，可以直接 Build：")
    print("     cd app/android && gradlew.bat assembleDebug")
    print("     或 Android Studio 打开 app/android 目录")
    if notes:
        for n in notes:
            print("  · " + n)
    print("  产物：app/android/app/build/outputs/apk/debug/app-debug.apk")
    return 0


if __name__ == "__main__":
    sys.exit(main())
