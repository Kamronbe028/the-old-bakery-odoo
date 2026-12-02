"""Modul ikonkasini chizadi: iliq fon ustida non va jarayon strelkasi."""
import sys
from PIL import Image, ImageDraw

S = 512
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle([0, 0, S, S], radius=96, fill=(139, 69, 19))
d.rounded_rectangle([24, 24, S - 24, S - 24], radius=80, fill=(196, 112, 44))
# non
d.ellipse([96, 150, 416, 360], fill=(243, 201, 138), outline=(92, 46, 14), width=10)
for x in (180, 250, 320):
    d.line([x - 20, 200, x + 20, 300], fill=(160, 90, 30), width=14)
# jarayon: uchta nuqta va strelka
y = 420
d.line([130, y, 360, y], fill=(255, 246, 230), width=10)
d.polygon([(360, y - 22), (400, y), (360, y + 22)], fill=(255, 246, 230))
for x in (130, 245):
    d.ellipse([x - 18, y - 18, x + 18, y + 18], fill=(255, 246, 230))
img.resize((256, 256), Image.LANCZOS).save(sys.argv[1])
