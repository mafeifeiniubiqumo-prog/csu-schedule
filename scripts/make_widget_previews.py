# -*- coding: utf-8 -*-
"""用用户提供的卡片素材合成 2x2 / 2x4 浅色、深色预览图（示意图，不是真机截图）。

    python scripts/make_widget_previews.py
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "release"
RES = ROOT / "app" / "android" / "app" / "src" / "main" / "res"

BOLD = "C:/Windows/Fonts/msyhbd.ttc"
REG = "C:/Windows/Fonts/msyh.ttc"


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def draw_card(canvas, box, dark: bool, wide: bool) -> None:
    x, y, x2, y2 = box
    w, h = x2 - x, y2 - y
    name = "wide" if wide else "small"
    folder = RES / ("drawable-night-nodpi" if dark else "drawable-nodpi")
    bg = Image.open(folder / f"widget_bg_{name}.png").convert("RGBA")
    bg = bg.resize((w, h), Image.LANCZOS)
    canvas.alpha_composite(bg, (x, y))

    d = ImageDraw.Draw(canvas)
    primary = "#FFFFFF" if dark else "#101A2E"
    secondary = "#A6B8D8" if dark else "#5A6B88"
    accent = "#2E8BFF" if dark else "#1A73FF"

    pad = int(w * (0.075 if wide else 0.125))
    left = x + pad
    top = y + pad

    if wide:
        f_label, f_name, f_meta = font(REG, 20), font(BOLD, 46), font(REG, 26)
        f_sub, f_submeta = font(BOLD, 24), font(REG, 21)
        bar_h, gap = 26, 14
        fog_h = int(h * 0.30)
    else:
        # 2x2：单行课程名 + 紧凑时间/地点，避免放大后出框
        f_label, f_name, f_meta = font(REG, 15), font(BOLD, 25), font(REG, 15)
        f_sub, f_submeta = font(BOLD, 16), font(REG, 13)
        bar_h, gap = 18, 6
        fog_h = int(h * 0.28)

    d.rounded_rectangle((left, top + 2, left + (6 if wide else 5), top + bar_h),
                        radius=3, fill=accent)
    d.text((left + (13 if wide else 10), top), "下一节课", font=f_label, fill=secondary)

    name_y = top + bar_h + (8 if wide else 12)
    d.text((left, name_y), "高等数学（一）", font=f_name, fill=primary)

    meta_y = name_y + (52 if wide else 34)
    r = 10 if wide else 8
    d.text((left, meta_y), "08:00-09:40" if not wide else "08:00 - 09:40",
           font=f_meta, fill=secondary)

    py = meta_y + (38 if wide else 27)
    d.text((left, py), "新校区 教学楼A座 401", font=f_meta, fill=secondary)

    # 底部区域直接用素材自带的高斯模糊，不再叠加纯白/纯黑半透明层
    fog_h = int(h * 0.30)
    fog_y = y + h - fog_h
    rows = [
        ("数据结构", "10:00 - 11:40  教A 305"),
        ("大学英语（四）", "14:00 - 15:40  教B 101"),
    ]
    row_step = f_sub.size + gap
    ry = fog_y + max(2, (fog_h - (2 * row_step + 6)) // 2)
    content_right = x + w - pad
    for name, meta in rows:
        d.text((left, ry), name, font=f_sub, fill=primary)
        mw = d.textlength(meta, font=f_submeta)
        d.text((content_right - mw, ry + (4 if wide else 2)), meta,
               font=f_submeta, fill=secondary)
        ry += row_step


def make(dark: bool) -> Path:
    bg = "#E8EEF7" if dark else "#F5F8FF"
    title = "#1B2433"
    img = Image.new("RGBA", (1500, 470), bg + "FF")
    d = ImageDraw.Draw(img)
    d.text((36, 18), ("深色模式 · 2×2 / 2×4 预览" if dark else "浅色模式 · 2×2 / 2×4 预览"),
           font=font(BOLD, 22), fill=title)

    draw_card(img, (36, 62, 350, 376), dark, False)
    draw_card(img, (380, 62, 1464, 422), dark, True)

    d.text((36, 390), "2×2", font=font(REG, 16), fill=title)
    d.text((380, 434), "2×4 横条", font=font(REG, 16), fill=title)

    target = OUT / ("widget_material_dark.png" if dark else "widget_material_light.png")
    img.convert("RGB").save(target, format="PNG")
    print(f"  ✓ {target.relative_to(ROOT)}")
    return target


if __name__ == "__main__":
    print("== 生成基于素材的小组件预览 ==")
    make(False)
    make(True)
