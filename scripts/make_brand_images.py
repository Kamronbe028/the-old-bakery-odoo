"""The Old Bakery brend rasmlari: logotip, emblema va bosh sahifa banneri (Pillow bilan).

Ishlatish: python make_brand_images.py <chiqish_papkasi>
"""
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
FONTS = Path("C:/Windows/Fonts")
SERIF_B = str(FONTS / "georgiab.ttf")
SERIF_I = str(FONTS / "georgiai.ttf")
SANS = str(FONTS / "segoeui.ttf")

BROWN = (92, 46, 14)
CRUST = (139, 69, 19)
CARAMEL = (196, 112, 44)
GOLD = (243, 201, 138)
CREAM = (255, 247, 237)


def loaf(draw, cx, cy, w, h, angle=0, scores=3, base=(214, 150, 80), dark=(150, 86, 30)):
    """Yumaloq non: qobiq, yorug'lik va pichoq izlari."""
    layer = Image.new("RGBA", (int(w * 1.6), int(h * 1.8)), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    ox, oy = layer.width / 2, layer.height / 2
    d.ellipse([ox - w / 2, oy - h / 2 + 6, ox + w / 2, oy + h / 2 + 6], fill=(40, 20, 5, 90))  # soya
    for i in range(14):  # gradient qobiq
        t = i / 13
        col = tuple(int(dark[k] * (1 - t) + base[k] * t) for k in range(3)) + (255,)
        shrink = t * 0.18
        d.ellipse([ox - w / 2 * (1 - shrink), oy - h / 2 * (1 - shrink) - t * h * 0.06,
                   ox + w / 2 * (1 - shrink), oy + h / 2 * (1 - shrink) - t * h * 0.06], fill=col)
    for s in range(scores):  # pichoq izlari
        x = ox - w * 0.28 + s * (w * 0.56 / max(1, scores - 1))
        d.line([x - w * 0.06, oy - h * 0.28, x + w * 0.06, oy + h * 0.22], fill=GOLD + (255,), width=max(3, int(w * 0.035)))
    layer = layer.rotate(angle, resample=Image.BICUBIC, expand=False)
    return layer, (int(cx - layer.width / 2), int(cy - layer.height / 2))


def wheat(draw, x0, y0, length, ang_deg, color, width=3):
    ang = math.radians(ang_deg)
    x1, y1 = x0 + math.cos(ang) * length, y0 + math.sin(ang) * length
    draw.line([x0, y0, x1, y1], fill=color, width=width)
    for k in range(8):
        f = 0.5 + k * 0.065
        cx, cy = x0 + (x1 - x0) * f, y0 + (y1 - y0) * f
        for side in (-1, 1):
            a = ang + side * 0.6
            ex, ey = cx + math.cos(a) * width * 3.2, cy + math.sin(a) * width * 3.2
            draw.ellipse([ex - width * 2.4, ey - width * 1.3, ex + width * 2.4, ey + width * 1.3], fill=color)


def emblem(size):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = size / 2
    d.ellipse([0, 0, size - 1, size - 1], fill=BROWN + (255,))
    d.ellipse([size * 0.06, size * 0.06, size * 0.94, size * 0.94], outline=GOLD + (255,), width=max(2, size // 60))
    wheat(d, c - size * 0.05, size * 0.78, size * 0.5, -115, GOLD + (255,), width=max(2, size // 70))
    wheat(d, c + size * 0.05, size * 0.78, size * 0.5, -65, GOLD + (255,), width=max(2, size // 70))
    layer, pos = loaf(d, c, size * 0.56, size * 0.52, size * 0.34)
    img.alpha_composite(layer, pos)
    return img


# 1) Emblema (kvadrat) va 2) gorizontal logotip
emb = emblem(512)
emb.save(OUT / "emblem.png")
logo = Image.new("RGBA", (1800, 360), (0, 0, 0, 0))
logo.alpha_composite(emb.resize((320, 320), Image.LANCZOS), (10, 20))
d = ImageDraw.Draw(logo)
d.text((360, 60), "THE OLD BAKERY", font=ImageFont.truetype(SERIF_B, 120), fill=BROWN)
d.text((366, 210), "eski retseptlar  ·  issiq non  ·  Toshkent", font=ImageFont.truetype(SERIF_I, 54), fill=CRUST)
logo = logo.crop(logo.getbbox())
logo.save(OUT / "logo.png")

# 3) Bosh sahifa banneri (1920x900): iliq gradient, yog'och stol, nonlar
W, H = 1920, 900
hero = Image.new("RGB", (W, H))
px = hero.load()
for y in range(H):
    for x in range(0, W, 2):
        dx, dy = (x - W * 0.7) / W, (y - H * 0.35) / H
        g = max(0.0, 1 - math.hypot(dx, dy) * 1.5)
        t = y / H
        col = tuple(int(BROWN[i] * (0.65 + 0.35 * t) + (CARAMEL[i] - BROWN[i]) * g * 0.9) for i in range(3))
        px[x, y] = col
        if x + 1 < W:
            px[x + 1, y] = col
hero = hero.convert("RGBA")
d = ImageDraw.Draw(hero)
random.seed(3)
for _ in range(22):  # fon boshoqlari
    wheat(d, random.randint(0, W), random.randint(int(H * 0.5), H + 100), random.randint(220, 380),
          random.uniform(-110, -70), (255, 220, 160, 40), width=3)
# yog'och stol
table_y = int(H * 0.72)
d.rectangle([0, table_y, W, H], fill=(70, 36, 14, 255))
for i in range(12):
    yy = table_y + 14 + i * 18
    d.line([0, yy, W, yy + random.randint(-6, 6)], fill=(58, 29, 10, 255), width=2)
# nonlar
for cx, cy, w, h, ang, sc in [(1180, 600, 420, 250, -4, 3), (1520, 625, 330, 210, 6, 2), (900, 650, 300, 170, 3, 4)]:
    layer, pos = loaf(d, cx, cy, w, h, ang, sc)
    hero.alpha_composite(layer, pos)
# baton (cho'zinchoq non)
bag = Image.new("RGBA", (760, 220), (0, 0, 0, 0))
bd = ImageDraw.Draw(bag)
bd.rounded_rectangle([20, 70, 740, 190], radius=60, fill=(40, 20, 5, 80))
for i in range(10):
    t = i / 9
    col = tuple(int((150, 86, 30)[k] * (1 - t) + (222, 160, 90)[k] * t) for k in range(3)) + (255,)
    bd.rounded_rectangle([20 + t * 14, 50 + t * 10, 740 - t * 14, 170 - t * 14], radius=60, fill=col)
for s in range(5):
    x = 140 + s * 120
    bd.line([x, 85, x + 70, 120], fill=GOLD + (255,), width=8)
bag = bag.rotate(-8, resample=Image.BICUBIC, expand=True)
hero.alpha_composite(bag, (1050, 470))
hero = hero.filter(ImageFilter.SMOOTH)
hero.convert("RGB").save(OUT / "hero.jpg", quality=88)

# 4) Favicon
emb.resize((128, 128), Image.LANCZOS).save(OUT / "favicon.png")
print("OK", sorted(p.name for p in OUT.iterdir()))
