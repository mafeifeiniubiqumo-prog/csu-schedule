# -*- coding: utf-8 -*-
"""用用户提供的「中南大学日程蓝色图标」生成 Android 启动图标。

    python scripts/make_android_icons.py

覆盖 android/app/src/main/res/mipmap-*/ic_launcher*.png 与自适应图标前景。
自适应图标按 108dp 画布、内容限制在中间约 66dp 安全区。
"""
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "app" / "android" / "app" / "src" / "main" / "res"
SOURCE = ROOT / "app" / "assets" / "icon-source.jpg"

DENSITIES = {
    "mdpi": 1.0,
    "hdpi": 1.5,
    "xhdpi": 2.0,
    "xxhdpi": 3.0,
    "xxxhdpi": 4.0,
}
BASE_ICON = 48          # mdpi 启动图标 48dp
BASE_ADAPTIVE = 108     # 自适应图标画布 108dp
BACKGROUND = "#023a99"  # 取自图标深蓝底色


def source_square():
    """裁掉白边，返回正方形 RGBA 图标。"""
    if not SOURCE.exists():
        raise SystemExit(f"找不到图标源图：{SOURCE}")
    im = Image.open(SOURCE).convert("RGBA")
    rgb = im.convert("RGB")
    diff = ImageChops.difference(rgb, Image.new("RGB", rgb.size, (255, 255, 255)))
    mask = diff.convert("L").point(lambda x: 255 if x > 24 else 0)
    bbox = mask.getbbox() or (0, 0, rgb.width, rgb.height)
    im = im.crop(bbox)
    side = min(im.size)
    left = (im.width - side) // 2
    top = (im.height - side) // 2
    return im.crop((left, top, left + side, top + side))


def make_legacy(size):
    """普通启动图标：保留圆角，让系统再自行裁切。"""
    src = source_square().resize((size, size), Image.Resampling.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, size - 1, size - 1], radius=int(size * 0.22), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(src, (0, 0), mask)
    return out


def make_foreground(size):
    """自适应图标前景：108dp 画布，内容缩到中间 66dp 安全区。"""
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    inner = int(size * 0.62)
    src = source_square().resize((inner, inner), Image.Resampling.LANCZOS)
    out.paste(src, ((size - inner) // 2, (size - inner) // 2))
    return out


def main():
    if not RES.exists():
        raise SystemExit(f"没找到 Android 资源目录：{RES}")
    written = []
    for name, scale in DENSITIES.items():
        folder = RES / f"mipmap-{name}"
        folder.mkdir(parents=True, exist_ok=True)

        icon_px = int(BASE_ICON * scale)
        icon = make_legacy(icon_px)
        icon.save(folder / "ic_launcher.png")
        icon.save(folder / "ic_launcher_round.png")
        written += [folder / "ic_launcher.png", folder / "ic_launcher_round.png"]

        fg_px = int(BASE_ADAPTIVE * scale)
        fg = make_foreground(fg_px)
        fg.save(folder / "ic_launcher_foreground.png")
        written.append(folder / "ic_launcher_foreground.png")

    colors = RES / "values" / "ic_launcher_background.xml"
    colors.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<resources>\n"
        f'    <color name="ic_launcher_background">{BACKGROUND}</color>\n'
        "</resources>\n",
        encoding="utf-8")
    written.append(colors)

    for path in written:
        print(f"  {path.relative_to(ROOT)}  {path.stat().st_size} B")
    print(f"\n共生成 {len(written)} 个文件")


if __name__ == "__main__":
    main()
