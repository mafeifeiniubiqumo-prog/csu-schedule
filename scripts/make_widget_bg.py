# -*- coding: utf-8 -*-
"""从用户提供的 4 张素材裁出卡片区域。

    python scripts/make_widget_bg.py

要点：
  * 裁切框收紧到圆角卡片本身（不再保留外圈方形底色）
  * 圆角之外的四个角做成透明，桌面直接透出壁纸，不再有“方形边框”
  * 保留高斯模糊底区，时间/地点文字仍落在模糊区
  * 输出缩到覆盖 xxxhdpi，避免 HyperOS 桌面 decode 大图失败

输出（同名资源放浅色/深色目录，系统 UI Mode 自动切换）：
    res/drawable-nodpi/widget_bg_{small,wide}.png
    res/drawable-night-nodpi/widget_bg_{small,wide}.png
"""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "app" / "android" / "app" / "src" / "main" / "res"
SRC = Path(r"C:\Users\张\.workbuddy\clipboard-images")

MAX_SIZE = {
    "small": (720, 720),
    "wide": (1000, 520),
}

# 裁切框收紧到圆角卡片边界（像素）。浅色素材实测：卡片 x 200~1335、y 210~1311。
# 深色素材同一模板、边界一致。wide 卡片 x 80~1840、y 60~905。
CROPS = {
    ("small", False): ("clipboard-2026-12-07T11-42-08-373Z-e66cf4bc.jpg", (205, 210, 1330, 1315)),
    ("small", True): ("clipboard-2026-12-07T11-42-08-376Z-7849b131.jpg", (205, 210, 1330, 1315)),
    ("wide", False): ("clipboard-2026-12-07T11-42-08-377Z-f556e744.jpg", (80, 60, 1840, 910)),
    ("wide", True): ("clipboard-2026-12-07T11-42-08-378Z-20d3c891.jpg", (80, 60, 1840, 910)),
}

# 圆角半径占图片短边的比例：卡片本身是 ~10% 短边的圆角
CORNER_RATIO = {
    "small": 0.10,
    "wide": 0.085,
}


def rounded_alpha(size, radius):
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=255
    )
    return mask


def main() -> None:
    for (size, dark), (name, box) in CROPS.items():
        folder = RES / ("drawable-night-nodpi" if dark else "drawable-nodpi")
        folder.mkdir(parents=True, exist_ok=True)
        im = Image.open(SRC / name).convert("RGB").crop(box)
        im.thumbnail(MAX_SIZE[size], Image.LANCZOS)
        # 圆角外透明：只保留圆角卡片，去掉方形外框
        short = min(im.size)
        radius = max(2, round(short * CORNER_RATIO[size]))
        rgba = im.convert("RGBA")
        rgba.putalpha(rounded_alpha(im.size, radius))
        out = folder / f"widget_bg_{size}.png"
        rgba.save(out, format="PNG", optimize=True)
        print(f"  ✓ {out.relative_to(ROOT)}  {im.size}  radius={radius}")


if __name__ == "__main__":
    main()
