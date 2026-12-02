"""Rahbar paneli ikonkasi: jigarrang fon, oq ustunli grafik va trend chizig'i."""
import sys
from PIL import Image, ImageDraw

S = 512
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle([0, 0, S, S], radius=96, fill=(92, 46, 14))
d.rounded_rectangle([24, 24, S - 24, S - 24], radius=80, fill=(139, 69, 19))
base = 400
for i, h in enumerate([120, 190, 150, 250]):
    x = 110 + i * 78
    d.rounded_rectangle([x, base - h, x + 52, base], radius=12, fill=(255, 247, 237))
pts = [(136, 250), (214, 190), (292, 215), (370, 120)]
d.line(pts, fill=(243, 201, 138), width=14, joint="curve")
for x, y in pts:
    d.ellipse([x - 14, y - 14, x + 14, y + 14], fill=(243, 201, 138))
d.line([90, base + 10, 422, base + 10], fill=(255, 247, 237), width=8)
img.resize((256, 256), Image.LANCZOS).save(sys.argv[1])
