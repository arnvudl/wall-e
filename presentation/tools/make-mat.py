"""Draws the crisp texture of the printed cutting mat of the twin (public/cell/tapis.png), from calibration/twin/scene.json.
Two layers, so the page can build the cell like Lego: tapis.png (green, grid, dark edge) and tapis-marques.png (transparent: protractors,
tapes, the four ArUco). Grid, tapes and white margins come from the measured scene; the four ArUco bit patterns are read from the cleaned photo
(tools/assets/tapis-nettoye.png, 1 px = 1 mm) and redrawn as vectors; the two printed protractors are drawn approximately."""
import json, math, os
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
TWIN = os.path.join(HERE, '..', '..', 'calibration', 'twin')
spec = json.load(open(os.path.join(TWIN, 'scene.json'), encoding='utf8'))
photo = np.asarray(Image.open(os.path.join(HERE, 'assets', 'tapis-nettoye.png')).convert('L'), dtype=float)
PX0, PY1 = -0.049, 0.049                                  # twin position of the photo's top-left pixel (1 px = 1 mm)
S = 4000                                                  # texture pixels per metre
(X0, X1), (Y0, Y1) = spec['mat']['x'], spec['mat']['y']
W, H = round((X1 - X0) * S), round((Y1 - Y0) * S)
tx = lambda x: (x - X0) * S
ty = lambda y: (Y1 - y) * S
rgb = lambda c: tuple(int(v) for v in c)

img = Image.new('RGB', (W, H), (26, 78, 62))
d = ImageDraw.Draw(img, 'RGBA')
gx, gy = spec['mat']['grid_origin']; step = spec['mat']['grid_minor']; every = spec['mat']['major_every']
def lines(origin, lo, hi, tf, vertical):
    k0 = math.floor((lo - origin) / step); k1 = math.ceil((hi - origin) / step)
    for k in range(k0, k1 + 1):
        p = origin + k * step
        if not lo <= p <= hi: continue
        major = k % every == 0
        w = max(1, round((spec['mat']['grid_major_width'] if major else spec['mat']['grid_minor_width']) * S * (1.25 if major else 1.2)))
        col = (150, 158, 100, 215) if major else (88, 142, 114, 120)
        a = tf(p)
        d.line([(a, 0), (a, H)] if vertical else [(0, a), (W, a)], fill=col, width=w)
lines(gx, X0, X1, tx, True); lines(gy, Y0, Y1, ty, False)
base = img
ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); img = ov; d = ImageDraw.Draw(ov)           # everything below goes on the transparent layer

def protractor(cx, cy, r_out, r_in, a0, a1):                # centre and radii in texture pixels, angles in degrees (screen, clockwise from +x)
    box = lambda r: [cx - r, cy - r, cx + r, cy + r]
    col = (176, 182, 118, 235)
    d.arc(box(r_out), a0, a1, fill=col, width=4); d.arc(box(r_in), a0, a1, fill=col, width=3)
    for i in range(0, 91, 2):
        a = math.radians(a0 + (a1 - a0) * i / 90); L = 16 if i % 10 == 0 else 8
        d.line([(cx + r_out * math.cos(a), cy + r_out * math.sin(a)), (cx + (r_out - L) * math.cos(a), cy + (r_out - L) * math.sin(a))], fill=col, width=2)
    for a in range(a0, a1 + 1, 15):
        r = math.radians(a); d.line([(cx, cy), (cx + r_in * math.cos(r), cy + r_in * math.sin(r))], fill=(176, 182, 118, 170), width=2)
# photo px (x right, y down) -> texture px
ph = lambda px, py: (tx(PX0 + px / 1000), ty(PY1 - py / 1000))
c1 = ph(290, 292); protractor(*c1, 158 * S / 1000, 134 * S / 1000, 90, 180)       # lower left, round the central bar
c2 = ph(382, 164); protractor(*c2, 170 * S / 1000, 146 * S / 1000, -90, 0)        # upper right

for t in spec['tapes']:                                     # white tape, flat in the texture
    d.rectangle([tx(t['x'][0]), ty(t['y'][1]), tx(t['x'][1]), ty(t['y'][0])], fill=rgb(t['color']) + (244,))

def marker_bits(m):
    bits = np.zeros((6, 6), bool); c, s = math.cos(m['yaw']), math.sin(m['yaw']); cell = m['size'] / 6
    for j in range(6):
        for i in range(6):
            u, v = (i - 2.5) * cell, (2.5 - j) * cell
            x, y = m['x'] + c * u - s * v, m['y'] + s * u + c * v
            px, py = int(round((x - PX0) * 1000)), int(round((PY1 - y) * 1000))
            bits[j, i] = photo[py - 1:py + 2, px - 1:px + 2].mean() > 120          # True = white
    return bits
for m in spec['markers']:
    bits = marker_bits(m); cell = m['size'] * S / 6; size = m['size'] * S
    border_ok = (~bits[0]).all() and (~bits[5]).all() and (~bits[:, 0]).all() and (~bits[:, 5]).all()
    print('marker', m['id'], 'border black:', border_ok)
    layer = Image.new('RGBA', (round(size * 1.5), round(size * 1.5)), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
    o = (layer.width - size) / 2
    ld.rectangle([o - cell * 1.1, o - cell * 1.1, o + size + cell * 1.1, o + size + cell * 1.1], fill=(246, 245, 243, 255))   # white margin of the paper
    for j in range(6):
        for i in range(6):
            ld.rectangle([o + i * cell, o + j * cell, o + (i + 1) * cell - 1, o + (j + 1) * cell - 1], fill=(240, 240, 238, 255) if bits[j, i] else (14, 14, 16, 255))
    rot = layer.rotate(math.degrees(m['yaw']), resample=Image.BICUBIC, expand=False)     # twin y is up, image y is down: counter-clockwise on screen
    img.paste(rot, (round(tx(m['x']) - layer.width / 2), round(ty(m['y']) - layer.height / 2)), rot)

edge = 14                                                    # darker edge of the mat
ImageDraw.Draw(base).rectangle([0, 0, W - 1, H - 1], outline=(14, 46, 38, 255), width=edge)
for name, im in (('tapis.png', base), ('tapis-marques.png', ov)):
    out = os.path.join(HERE, '..', 'public', 'cell', name)
    im.save(out, optimize=True); print(im.size, os.path.getsize(out) // 1024, 'KB ->', out)
