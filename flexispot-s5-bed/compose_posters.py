# -*- coding: utf-8 -*-
"""
FlexiSpot S5 成品海报排版（Pillow）
把 renders_cozy/ 里的渲染图合成 3 张带文案的海报，输出到 posters/。
"""
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "renders_cozy")
OUT = os.path.join(ROOT, "posters")
os.makedirs(OUT, exist_ok=True)

F_CN_B = r"C:\Windows\Fonts\Dengb.ttf"     # 等线 Bold（中文标题）
F_CN_L = r"C:\Windows\Fonts\Dengl.ttf"     # 等线 Light（中文副标）
F_LAT_SB = r"C:\Windows\Fonts\segoeuib.ttf"  # Segoe UI Bold（拉丁字标）

INK = (247, 240, 228, 255)          # 暖白
INK_DIM = (247, 240, 228, 200)
BROWN = (42, 30, 22)                # 底部渐变的深暖棕


def spaced(draw, xy, text, font, fill, tracking=0, anchor=None):
    """带字距的文本绘制；anchor='ls' 以左上为基准"""
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill, anchor="ls" if anchor else None)
        x += draw.textlength(ch, font=font) + tracking
    return x


def v_grad(img, top_alpha=0, bottom_alpha=170, start=0.45, color=BROWN):
    """自 start 比例处到底部的垂直渐变遮罩"""
    w, h = img.size
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = ov.load()
    y0 = int(h * start)
    for y in range(y0, h):
        t = (y - y0) / max(h - y0 - 1, 1)
        a = int(top_alpha + (bottom_alpha - top_alpha) * (t ** 1.4))
        for x in range(w):
            px[x, y] = (*color, a)
    return Image.alpha_composite(img.convert("RGBA"), ov)


def fit_cover(img, w, h):
    """等比放大裁切到目标尺寸"""
    sw, sh = img.size
    s = max(w / sw, h / sh)
    img = img.resize((int(sw * s + 0.5), int(sh * s + 0.5)), Image.LANCZOS)
    x = (img.width - w) // 2
    y = (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def poster_vertical(src, out, headline, sub, eyebrow="FLEXISPOT · ADJUSTABLE BED BASE S5"):
    W, H = 1242, 1656
    img = fit_cover(Image.open(src).convert("RGB"), W, H).convert("RGBA")
    img = v_grad(img, 0, 185, 0.52)

    d = ImageDraw.Draw(img)
    f_eye = ImageFont.truetype(F_LAT_SB, 26)
    f_h1 = ImageFont.truetype(F_CN_B, 96)
    f_h2 = ImageFont.truetype(F_CN_B, 52)
    f_sub = ImageFont.truetype(F_CN_L, 30)

    x, y = 84, H - 120
    spaced(d, (x, y), eyebrow, f_eye, (*INK[:3], 205), tracking=7)
    y -= 92
    d.text((x, y), headline, font=f_h1, fill=INK)
    y -= 78
    d.text((x, y), sub, font=f_h2, fill=(*INK[:3], 235))
    y -= 62
    d.line((x, y, x + 150, y), fill=(*INK[:3], 190), width=3)
    y -= 44
    d.text((x, y), "头 0–60° · 腿 0–45° 双电机调节｜六腿钢架｜床下暖光",
           font=f_sub, fill=(*INK[:3], 190))
    img.convert("RGB").save(os.path.join(OUT, out), quality=92)
    print("[poster]", out)


def poster_landscape(src, out, headline, sub):
    W, H = 1600, 1000
    img = fit_cover(Image.open(src).convert("RGB"), W, H).convert("RGBA")
    # 左上暗角渐变（径向改为线性，从顶部往下）
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = ov.load()
    for yy in range(0, int(H * 0.52)):
        a = int(215 * (1 - yy / (H * 0.52)) ** 1.5)
        for xx in range(W):
            px[xx, yy] = (*BROWN, a)
    img = Image.alpha_composite(img, ov)
    d = ImageDraw.Draw(img)
    f_eye = ImageFont.truetype(F_LAT_SB, 22)
    f_h1 = ImageFont.truetype(F_CN_B, 76)
    f_sub = ImageFont.truetype(F_CN_L, 28)

    x, y = 76, 96
    spaced(d, (x, y), "FLEXISPOT · ADJUSTABLE BED BASE S5", f_eye, (*INK[:3], 200), tracking=6)
    y += 70
    d.text((x, y), headline, font=f_h1, fill=INK)
    y += 104
    d.text((x, y), sub, font=f_sub, fill=(*INK[:3], 195))
    img.convert("RGB").save(os.path.join(OUT, out), quality=92)
    print("[poster]", out)


poster_vertical(
    os.path.join(SRC, "03_vertical_top.png"), "poster_A_tonight.png",
    "今晚，早一点躺下", "把角度调到刚刚好",
)
poster_vertical(
    os.path.join(SRC, "04_detail_pillow.png"), "poster_B_rest.png",
    "调对角度，才算休息", "一键，进入睡前模式",
)
poster_landscape(
    os.path.join(SRC, "01_hero_warm.png"), "poster_C_home.png",
    "把一天的重量，交给这张床", "FlexiSpot 电动可调床架 S5 · Queen 2032×1524mm",
)
print("all done")
