# Encodes the raw Cycles pictures of the film (tools/_out/steps/o-NNN.png opening, s-NNN.png the six steps, e-NNN.png the end, from `FILM_DATA=tools/film-data.json blender -b --python tools/render-cell.py -- .../s 64 1600 900`)
# as AVIF files public/cell/steps/s-NNN.avif (about as sharp as WebP at 60% of the weight), with the highest quality that keeps the whole film under the budget (default 9.6 MB, the limit is 10 MB).
# Run:  python -I tools/make-film.py [budget_bytes] [folder of the s-NNN.png]
import glob, io, os, sys
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, '..'))
SRC = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, '_out', 'steps5')
RAW = sorted(glob.glob(os.path.join(SRC, 's-*.png')))                       # s-000 ... in the order of the scroll (positions: src/site/film-positions.json)
OUT = os.path.join(ROOT, 'public', 'cell', 'steps')
BUDGET = int(sys.argv[1]) if len(sys.argv) > 1 else 9_600_000
if not RAW: sys.exit('no raw pictures')
os.makedirs(OUT, exist_ok=True)
for old in glob.glob(os.path.join(OUT, 's-*.webp')) + glob.glob(os.path.join(OUT, 's-*.avif')): os.remove(old)
imgs = [Image.open(p).convert('RGB') for p in RAW]
def enc(im, q):
    b = io.BytesIO(); im.save(b, 'AVIF', quality=q, speed=6, subsampling='4:4:4' if q >= 75 else '4:2:0'); return b.getvalue()
sample = imgs[::6]
lo, hi, best = 20, 90, 20
while lo <= hi:
    q = (lo + hi) // 2
    est = sum(len(enc(im, q)) for im in sample) * len(imgs) / len(sample)
    if est <= BUDGET * 0.97: best, lo = q, q + 1
    else: hi = q - 1
total = 0
for i, im in enumerate(imgs):
    d = enc(im, best); total += len(d); open(os.path.join(OUT, 's-%03d.avif' % i), 'wb').write(d)
print('frames', len(imgs), 'quality', best, 'total bytes', total)
