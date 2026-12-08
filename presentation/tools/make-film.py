# Encodes the raw Cycles pictures of the film (tools/_out/film/raw-NNN.png, from `FILM=1 FILM_PNG=1 MOVE=120 blender -b --python tools/render-cell.py`)
# as WebP files public/cell/film/f-NNN.webp, with the highest quality that keeps the whole film under the budget (default 7.6 MB, the limit is 8 MB).
# Run:  python -I tools/make-film.py [budget_bytes]
import glob, io, os, sys
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, '..'))
RAW = sorted(glob.glob(os.path.join(HERE, '_out', 'film', 'raw-*.png'))); OUT = os.path.join(ROOT, 'public', 'cell', 'film')
BUDGET = int(sys.argv[1]) if len(sys.argv) > 1 else 7_600_000
if not RAW: sys.exit('no raw pictures')
os.makedirs(OUT, exist_ok=True)
imgs = [Image.open(p).convert('RGB') for p in RAW]
def enc(im, q):
    b = io.BytesIO(); im.save(b, 'WEBP', quality=q, method=6); return b.getvalue()
sample = imgs[::6]
lo, hi, best = 30, 95, 30
while lo <= hi:
    q = (lo + hi) // 2
    est = sum(len(enc(im, q)) for im in sample) * len(imgs) / len(sample)
    if est <= BUDGET * 0.97: best, lo = q, q + 1
    else: hi = q - 1
total = 0
for i, im in enumerate(imgs):
    d = enc(im, best); total += len(d); open(os.path.join(OUT, 'f-%03d.webp' % i), 'wb').write(d)
print('frames', len(imgs), 'quality', best, 'total bytes', total)
