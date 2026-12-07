# Cleans calibration/twin/mat_top_view.png for the Blender render: the photo has the arm base and its shadow baked in.
# The grid repeats every 5 cm (50 px), so the covered area is rebuilt from clean mat copied 150 px to the left (3 major cells).
# Reads the twin read-only; writes presentation/tools/assets/tapis-nettoye.png (cropped to the printed mat, 1 px = 1 mm).
# Run: python tools/clean-mat.py
import os
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(HERE, '..', '..', 'calibration', 'twin', 'mat_top_view.png'))
OUT = os.path.join(HERE, 'assets', 'tapis-nettoye.png')
os.makedirs(os.path.dirname(OUT), exist_ok=True)

im = Image.open(SRC).convert('RGB')
out = im.copy()

def patch(dest, src):
    w, h = dest[2] - dest[0], dest[3] - dest[1]
    tile = im.crop(src)
    mask = Image.new('L', (w, h), 0)
    mask.paste(255, (10, 10, w - 10, h - 10))
    mask = mask.filter(ImageFilter.GaussianBlur(5))
    out.paste(tile, dest[:2], mask)

patch((310, 58, 460, 190), (160, 58, 310, 190))     # top: arm base, cables, upper shadow
patch((322, 170, 456, 264), (172, 210, 306, 304))   # lower shadow (copied from inside the left tape square, 40 px lower = 4 cells)
out = out.crop((66, 66, 692, 523))                  # printed mat only: 626 x 457 px = 0.626 x 0.457 m
out.save(OUT)
print(OUT, out.size)
