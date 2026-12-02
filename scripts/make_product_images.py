"""12 ta mahsulot uchun stilizatsiya rasmlari (Pillow). 800x800, iliq fon, yog'och taxta, mahsulot.

Ishlatish: python make_product_images.py <chiqish_papkasi>
"""
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
S = 800
GOLD = (243, 201, 138)
CREAM = (255, 247, 237)


def mix(a, b, t):
    return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))


def background(bg_top, bg_bottom):
    img = Image.new("RGB", (S, S))
    d = ImageDraw.Draw(img)
    for y in range(S):
        d.line([0, y, S, y], fill=mix(bg_top, bg_bottom, y / S))
    img = img.convert("RGBA")
    d = ImageDraw.Draw(img)
    # yog'och taxta (dumaloq)
    d.ellipse([90, 470, 710, 740], fill=(60, 30, 10, 70))
    d.ellipse([80, 440, 720, 720], fill=(150, 95, 52, 255))
    d.ellipse([96, 450, 704, 706], fill=(176, 118, 68, 255))
    random.seed(1)
    for i in range(9):
        yy = 470 + i * 26
        d.arc([110, yy - 60, 690, yy + 60], 200, 340, fill=(160, 104, 58, 255), width=2)
    return img


def dome(layer, box, dark, light, steps=16, lift=0.07):
    d = ImageDraw.Draw(layer)
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    for i in range(steps):
        t = i / (steps - 1)
        s = t * 0.22
        d.ellipse([x0 + w * s / 2, y0 + h * s / 2 - t * h * lift, x1 - w * s / 2, y1 - h * s / 2 - t * h * lift],
                  fill=mix(dark, light, t) + (255,))


def shadow(layer, box, alpha=110):
    sh = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse(box, fill=(40, 18, 4, alpha))
    layer.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))


def seeds(d, cx, cy, rx, ry, n, color, size=(5, 3), seed=0):
    random.seed(seed)
    for _ in range(n):
        a, r = random.uniform(0, 2 * math.pi), math.sqrt(random.random())
        x, y = cx + math.cos(a) * rx * r, cy + math.sin(a) * ry * r
        ang = random.uniform(0, math.pi)
        dx, dy = math.cos(ang) * size[0], math.sin(ang) * size[0]
        d.line([x - dx, y - dy, x + dx, y + dy], fill=color, width=size[1])


def flatbread(img, center_dark, center_light, rim_dark, rim_light, seed_color, n_seeds, seed_size, pattern=True):
    shadow(img, [150, 380, 650, 640])
    dome(img, (140, 300, 660, 600), rim_dark, rim_light)
    d = ImageDraw.Draw(img)
    # o'rtadagi botiq qism (chekich naqshi)
    d.ellipse([270, 370, 530, 520], fill=center_dark + (255,))
    d.ellipse([285, 378, 515, 510], fill=center_light + (255,))
    if pattern:
        for r in range(8):
            a = r * math.pi / 4
            for k in range(1, 5):
                x, y = 400 + math.cos(a) * k * 26, 444 + math.sin(a) * k * 15
                d.ellipse([x - 4, y - 3, x + 4, y + 3], fill=mix(center_dark, (90, 45, 15), 0.4) + (255,))
    seeds(d, 400, 444, 105, 58, n_seeds, seed_color, seed_size, seed=7)


def bun(img, cx, cy, r, dark, light, glaze=False, seed_color=None):
    shadow(img, [cx - r, cy + r * 0.35, cx + r, cy + r * 0.95])
    dome(img, (cx - r, cy - r * 0.8, cx + r, cy + r * 0.8), dark, light, lift=0.12)
    d = ImageDraw.Draw(img)
    if glaze:
        d.ellipse([cx - r * 0.45, cy - r * 0.62, cx - r * 0.05, cy - r * 0.35], fill=(255, 240, 210, 150))
    if seed_color:
        seeds(d, cx, cy - r * 0.18, r * 0.62, r * 0.45, 70, seed_color, (6, 3), seed=cx)


def long_loaf(img, dark, light, score_color, angle=-12, length=560, thick=170):
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x0, y0 = (S - length) / 2, 430 - thick / 2
    d.rounded_rectangle([x0, y0 + 30, x0 + length, y0 + thick + 30], radius=thick / 2, fill=(40, 18, 4, 90))
    for i in range(14):
        t = i / 13
        d.rounded_rectangle([x0 + t * 12, y0 + t * 8, x0 + length - t * 12, y0 + thick - t * 22],
                            radius=thick / 2, fill=mix(dark, light, t) + (255,))
    for s in range(5):
        x = x0 + 90 + s * (length - 180) / 4
        d.line([x - 34, y0 + 40, x + 34, y0 + 95], fill=score_color + (255,), width=12)
    layer = layer.filter(ImageFilter.GaussianBlur(0.6)).rotate(angle, resample=Image.BICUBIC, center=(400, 430))
    img.alpha_composite(layer)


def croissant(img, dark, light, choco=False):
    shadow(img, [170, 470, 630, 620])
    d = ImageDraw.Draw(img)
    segs = [(-3, 0.55), (-2, 0.72), (-1, 0.88), (0, 1.0), (1, 0.88), (2, 0.72), (3, 0.55)]
    for k, sc in segs:
        cx = 400 + k * 62
        cy = 430 - (3 - abs(k)) * 16 + abs(k) * 10
        w, h = 120 * sc, 150 * sc
        for i in range(10):
            t = i / 9
            d.ellipse([cx - w / 2 * (1 - t * 0.2), cy - h / 2 * (1 - t * 0.2) - t * 8,
                       cx + w / 2 * (1 - t * 0.2), cy + h / 2 * (1 - t * 0.2) - t * 8], fill=mix(dark, light, t) + (255,))
        d.arc([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], 200, 340, fill=mix(dark, (90, 45, 15), 0.3) + (255,), width=4)
    if choco:
        random.seed(5)
        pts = [(220 + i * 20, 400 + math.sin(i * 0.9) * 22) for i in range(19)]
        d.line(pts, fill=(70, 35, 20, 255), width=11, joint="curve")
        d.line([(p[0], p[1] + 30) for p in pts[2:-2]], fill=(70, 35, 20, 255), width=8, joint="curve")


def cake(img, layers, cream, top, decor):
    shadow(img, [170, 520, 630, 650])
    d = ImageDraw.Draw(img)
    # oldi tomoni (qatlamlar)
    x0, x1, ytop, ybot = 200, 600, 330, 560
    h = (ybot - ytop) / len(layers)
    for i, col in enumerate(layers):
        d.rectangle([x0, ytop + i * h, x1, ytop + (i + 1) * h], fill=col + (255,))
        if i < len(layers) - 1:
            d.rectangle([x0, ytop + (i + 1) * h - 6, x1, ytop + (i + 1) * h + 2], fill=cream + (255,))
    d.ellipse([x0, ybot - 40, x1, ybot + 40], fill=layers[-1] + (255,))
    d.ellipse([x0, ytop - 50, x1, ytop + 50], fill=top + (255,))
    decor(d)


def box_of_cookies(img, cookie_dark, cookie_light, choco=False):
    shadow(img, [170, 520, 630, 650])
    d = ImageDraw.Draw(img)
    d.polygon([(190, 330), (610, 330), (640, 560), (160, 560)], fill=(196, 112, 44, 255))
    d.polygon([(210, 345), (590, 345), (612, 540), (188, 540)], fill=(240, 222, 196, 255))
    random.seed(11)
    for row in range(2):
        for c in range(4):
            cx, cy = 260 + c * 95 + row * 20, 400 + row * 85
            for i in range(8):
                t = i / 7
                d.ellipse([cx - 42 + t * 4, cy - 36 + t * 3, cx + 42 - t * 4, cy + 36 - t * 6],
                          fill=mix(cookie_dark, cookie_light, t) + (255,))
            dots = (60, 30, 15) if choco else (196, 120, 60)
            for _ in range(5):
                x, y = cx + random.randint(-24, 24), cy + random.randint(-18, 14)
                d.ellipse([x - 5, y - 4, x + 5, y + 4], fill=dots + (255,))
    d.rectangle([160, 560, 640, 590], fill=(92, 46, 14, 255))


def medovik_decor(d):
    for x in range(230, 580, 34):
        d.ellipse([x, 300, x + 22, 318], fill=(232, 190, 120, 255))
    d.ellipse([370, 280, 430, 312], fill=(212, 150, 60, 255))


def napoleon_decor(d):
    random.seed(2)
    for _ in range(260):
        x, y = random.randint(215, 585), random.randint(292, 368)
        if ((x - 400) / 200) ** 2 + ((y - 330) / 50) ** 2 <= 1:
            d.ellipse([x - 3, y - 2, x + 3, y + 2], fill=(235, 200, 140, 255))


PRODUCTS = {
    "Patir non": lambda img: flatbread(img, (196, 120, 50), (222, 160, 90), (150, 80, 25), (214, 140, 60),
                                       (250, 240, 215), 120, (5, 3)),
    "Obi non": lambda img: flatbread(img, (205, 140, 70), (230, 175, 110), (165, 95, 40), (222, 158, 85),
                                     (35, 25, 20), 150, (3, 3)),
    "Baton (oq)": lambda img: long_loaf(img, (170, 100, 40), (226, 166, 96), GOLD),
    "Qora non (javdar)": lambda img: (shadow(img, [190, 470, 610, 620]),
                                      dome(img, (180, 300, 620, 580), (60, 35, 22), (110, 70, 45)),
                                      seeds(ImageDraw.Draw(img), 400, 420, 150, 70, 90, (150, 120, 90), (4, 2), 3)),
    "Kunjutli bulochka": lambda img: [bun(img, 290, 450, 120, (170, 100, 40), (226, 160, 90), seed_color=(250, 240, 210)),
                                      bun(img, 500, 440, 130, (170, 100, 40), (226, 160, 90), seed_color=(250, 240, 210))],
    "Sutli bulochka": lambda img: [bun(img, 290, 450, 120, (190, 110, 45), (238, 180, 110), glaze=True),
                                   bun(img, 500, 440, 130, (190, 110, 45), (238, 180, 110), glaze=True)],
    "Kruassan (sariyog'li)": lambda img: croissant(img, (175, 100, 35), (238, 176, 96)),
    "Shokoladli kruassan": lambda img: croissant(img, (165, 92, 32), (232, 168, 90), choco=True),
    "Medovik torti": lambda img: cake(img, [(180, 110, 50), (200, 130, 65), (180, 110, 50), (200, 130, 65), (180, 110, 50)],
                                      (250, 235, 205), (225, 170, 100), medovik_decor),
    "Napoleon torti": lambda img: cake(img, [(225, 185, 120), (240, 215, 170), (225, 185, 120), (240, 215, 170)],
                                       (255, 248, 230), (245, 228, 190), napoleon_decor),
    "Sariyog'li pechenye (300 g)": lambda img: box_of_cookies(img, (205, 145, 75), (240, 200, 135)),
    "Shokoladli pechenye (300 g)": lambda img: box_of_cookies(img, (90, 50, 30), (140, 85, 55), choco=True),
}

BGS = [((253, 240, 222), (240, 214, 180)), ((246, 236, 224), (226, 205, 178))]
for i, (name, draw_fn) in enumerate(PRODUCTS.items()):
    img = background(*BGS[i % 2])
    draw_fn(img)
    img = img.filter(ImageFilter.SMOOTH_MORE)
    safe = "".join(ch if ch.isalnum() else "_" for ch in name).strip("_").lower()
    img.convert("RGB").save(OUT / f"{safe}.jpg", quality=90)
print("OK", len(PRODUCTS))
