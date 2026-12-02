"""Home Screen Theme'ni The Old Bakery uslubiga sozlaydi (Odoo shell ichida).

Ranglar: jigarrang qobiq, karamel, un-oq. Fon: iliq gradient + bug'doy boshoqlari.
"""
import base64
import io
import math
import random

from PIL import Image, ImageDraw, ImageFilter


def wallpaper(w, h, top, bottom, glow, stalk):
    img = Image.new("RGB", (w, h))
    px = img.load()
    for y in range(h):
        t = y / h
        for x in range(0, w):
            dx, dy = (x - w * 0.72) / w, (y - h * 0.18) / h
            g = max(0.0, 1 - math.hypot(dx, dy) * 1.6)
            px[x, y] = tuple(int(top[i] * (1 - t) + bottom[i] * t + glow[i] * g * 0.55) for i in range(3))
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    random.seed(7)
    for _ in range(26):  # bug'doy boshoqlari
        x0, y0 = random.randint(0, w), random.randint(int(h * 0.55), h + 80)
        length, ang = random.randint(180, 360), math.radians(random.uniform(-25, 25) - 90)
        x1, y1 = x0 + math.cos(ang) * length, y0 + math.sin(ang) * length
        d.line([x0, y0, x1, y1], fill=stalk + (60,), width=3)
        for k in range(9):
            f = 0.55 + k * 0.05
            cx, cy = x0 + (x1 - x0) * f, y0 + (y1 - y0) * f
            for side in (-1, 1):
                a = ang + side * 0.55
                d.ellipse([cx + math.cos(a) * 10 - 7, cy + math.sin(a) * 10 - 4,
                           cx + math.cos(a) * 10 + 7, cy + math.sin(a) * 10 + 4], fill=stalk + (55,))
    layer = layer.filter(ImageFilter.GaussianBlur(1.2))
    img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=88)
    return base64.b64encode(buf.getvalue())


light = wallpaper(1920, 1080, (120, 62, 22), (58, 28, 10), (255, 190, 110), (255, 220, 160))
dark = wallpaper(1920, 1080, (40, 22, 10), (16, 9, 4), (150, 85, 30), (210, 160, 100))

settings = env["res.config.settings"].create({
    "color_brand_light": "#8b4513",
    "color_primary_light": "#a0522d",
    "color_success_light": "#16a34a",
    "color_info_light": "#0e7490",
    "color_warning_light": "#d97706",
    "color_danger_light": "#b91c1c",
    "color_navbar_bg_light": "#5c2e0e",
    "color_navbar_text_light": "#fff7ed",
    "color_home_app_text_light": "#fff7ed",
    "color_brand_dark": "#d4a373",
    "color_primary_dark": "#c9803f",
    "color_navbar_bg_dark": "#2b1608",
    "color_navbar_text_dark": "#f5e6d3",
    "color_home_app_text_dark": "#f5e6d3",
    "home_background_image": light,
    "home_background_image_dark": dark,
})
settings.execute()
env.cr.commit()
print("TAYYOR: mavzu ranglari va fon o'rnatildi")
