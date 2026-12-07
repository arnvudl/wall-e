"""Builds public/art/adam-map.png, the dot map of the home page opening: a photo of "La Création d'Adam" (Michelangelo, public domain)
cut out from its sky and ground, as a brightness grid. Adam (left) and God with his angels (right) are split at the gap between the two
fingertips, which sits at the middle column, so the picture stays 50/50. Prints GAP_COL and GAP_ROW for adam.js."""
import os, colorsys
import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
src = Image.open(os.path.join(HERE, 'assets', 'creation-adam.jpg')).convert('RGB')
W0, H0 = src.size
FINGER = (567, 318)                     # gap between the two fingertips in the source (px), read on the photo
CROP_TOP, CROP_BOTTOM = 30, 525         # rows of the source kept: heads and torsos, cut at the waist
COLS = 280                              # even: the gap column is the middle one
half = min(FINGER[0], W0 - FINGER[0])   # keep the same width on both sides of the gap
crop = src.crop((FINGER[0] - half, CROP_TOP, FINGER[0] + half, CROP_BOTTOM))
cw, ch = crop.size
ROWS = round(COLS * ch / cw)
small = crop.resize((COLS, ROWS), Image.LANCZOS)
a = np.asarray(small, dtype=float) / 255
hsv = np.array([[colorsys.rgb_to_hsv(*px) for px in row] for row in a])
h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
lum = a @ np.array([0.2126, 0.7152, 0.0722])
sky = ((h > 0.2) & (h < 0.72) & (s > 0.05)) | ((s < 0.05) & (v > 0.8))          # blue-grey sky, green and blue ground (white hair and the pale robe are kept)
# only the sky that reaches the border of the picture is sky: the dark blue-grey shadows inside the cloaks and the group of God are figure, not holes
from collections import deque
edge_sky = np.zeros_like(sky); q = deque((r, c) for r in range(ROWS) for c in range(COLS) if sky[r, c] and (r in (0, ROWS - 1) or c in (0, COLS - 1)))
for r, c in q: edge_sky[r, c] = True
while q:
    r, c = q.popleft()
    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        r2, c2 = r + dr, c + dc
        if 0 <= r2 < ROWS and 0 <= c2 < COLS and sky[r2, c2] and not edge_sky[r2, c2]: edge_sky[r2, c2] = True; q.append((r2, c2))
fg = (~edge_sky).astype(float)
rr, cc = np.mgrid[0:ROWS, 0:COLS]
fg[(rr >= 80) & (rr < 112) & (cc > 0.38 * COLS) & (cc < 0.5 * COLS)] = 0          # glow of the sky under Adam's hand
fg[(rr < 30) & (cc < 0.62 * COLS)] = 0
fg[(rr < 58) & (cc > 0.2 * COLS) & (cc < 0.62 * COLS)] = 0          # specks of the sky above
fg[(rr > 0.7 * ROWS) & (cc > 0.37 * COLS) & (cc < 0.52 * COLS)] = 0          # patch of ground under the knee
fg = np.asarray(Image.fromarray((fg * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(3)), dtype=float) / 255
val = np.clip((lum - 0.12) / 0.8, 0, 1) ** 0.8 * 0.85 + 0.15
out = (fg * val * 255).astype(np.uint8)
Image.fromarray(out).save(os.path.join(HERE, '..', 'public', 'art', 'adam-map.png'), optimize=True)
gap_col = COLS / 2
gap_row = (FINGER[1] - CROP_TOP) * ROWS / ch
print('map', COLS, 'x', ROWS, 'GAP_COL', gap_col, 'GAP_ROW', round(gap_row, 1), 'covered', round(float((out > 12).mean()), 2))
