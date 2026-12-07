# -*- coding: utf-8 -*-
"""生成小组件右侧的校园建筑剪影（浅色 / 深色各一张）。

    python scripts/make_widget_art.py

输出：
    app/android/app/src/main/res/drawable-nodpi/widget_campus.png
    app/android/app/src/main/res/drawable-night-nodpi/widget_campus.png

透明 PNG，由 RemoteViews 的 ImageView 以 fitEnd 放在卡片右侧，
所有文字都在左侧独立区域，不会被建筑遮挡。
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "app" / "android" / "app" / "src" / "main" / "res"

W, H = 1000, 760


def palette(dark: bool) -> dict:
    if dark:
        return {
            "arc": (150, 185, 240, 22),
            "glow": (70, 125, 210, 26),
            "body": (132, 170, 228, 86),
            "side": (92, 138, 208, 96),
            "roof": (188, 214, 248, 74),
            "win": (205, 226, 255, 108),
            "win_dim": (96, 142, 212, 82),
            "tree": (112, 158, 218, 62),
            "door": (46, 88, 156, 96),
        }
    return {
        "arc": (255, 255, 255, 128),
        "glow": (104, 164, 240, 52),
        "body": (124, 172, 240, 176),
        "side": (68, 128, 214, 190),
        "roof": (206, 226, 251, 188),
        "win": (246, 250, 255, 218),
        "win_dim": (88, 146, 224, 158),
        "tree": (148, 192, 240, 158),
        "door": (58, 116, 198, 178),
    }


def draw_building(draw: ImageDraw.ImageDraw, c: dict) -> None:
    # 底部柔和光晕
    draw.ellipse((280, 540, 1000, 860), fill=c["glow"])

    # 主教学楼：正面 + 右侧面（轻微透视）
    front = [(300, 360), (830, 306), (830, 640), (300, 690)]
    side = [(830, 306), (968, 352), (968, 610), (830, 640)]
    draw.polygon(side, fill=c["side"])
    draw.polygon(front, fill=c["body"])
    draw.line([(300, 360), (830, 306)], fill=c["roof"], width=12)
    draw.line([(830, 306), (968, 352)], fill=c["roof"], width=10)

    # 主楼窗户：9 列 x 4 行，随透视轻微上扬
    for col in range(9):
        x = 330 + col * 55
        y_top = 384 - (x - 300) * 0.102
        for row in range(4):
            y = y_top + row * 68
            draw.polygon(
                [(x, y), (x + 32, y - 3), (x + 32, y + 38), (x, y + 42)],
                fill=c["win"] if (col + row) % 5 else c["win_dim"],
            )

    # 侧面窗户
    for row in range(4):
        y = 350 + row * 68
        draw.polygon(
            [(852, y), (944, y + 14), (944, y + 52), (852, y + 40)],
            fill=c["win_dim"],
        )

    # 右侧塔楼
    tower_front = [(650, 132), (782, 116), (782, 344), (650, 372)]
    tower_side = [(782, 116), (866, 152), (866, 324), (782, 344)]
    draw.polygon(tower_side, fill=c["side"])
    draw.polygon(tower_front, fill=c["body"])
    draw.line([(650, 132), (782, 116)], fill=c["roof"], width=10)
    for row in range(5):
        y = 162 + row * 48
        draw.polygon(
            [(672, y), (760, y - 11), (760, y + 21), (672, y + 32)],
            fill=c["win"],
        )
        draw.polygon(
            [(798, y + 12), (850, y + 30), (850, y + 56), (798, y + 40)],
            fill=c["win_dim"],
        )

    # 主入口
    draw.polygon([(510, 552), (632, 538), (632, 678), (510, 692)], fill=c["door"])

    # 楼前树木
    for x, y, r in (
        (286, 652, 44), (362, 676, 38), (900, 620, 40), (952, 650, 34),
    ):
        draw.ellipse((x - r, y - r, x + r, y + r), fill=c["tree"])
        draw.ellipse((x - r // 2, y - r // 2, x + r // 2, y + r // 2), fill=c["tree"])


def make(dark: bool, target: Path) -> None:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img, "RGBA")
    c = palette(dark)

    # 右上角扫过的弧形玻璃高光
    draw.arc((-340, -480, 1120, 620), start=14, end=168, fill=c["arc"], width=168)
    draw_building(draw, c)

    img = img.filter(ImageFilter.GaussianBlur(0.7))
    target.parent.mkdir(parents=True, exist_ok=True)
    img.save(target, format="PNG", optimize=True)
    print(f"  ✓ {target.relative_to(ROOT)}  ({target.stat().st_size} bytes)")


def main() -> None:
    print("== 生成小组件建筑剪影 ==")
    make(False, RES / "drawable-nodpi" / "widget_campus.png")
    make(True, RES / "drawable-night-nodpi" / "widget_campus.png")


if __name__ == "__main__":
    main()
