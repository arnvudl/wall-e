// The Blender film of the section #robot (src/site/hero3d.js plays it): 330 pictures calculated with Cycles (tools/render-cell.py FILM_DATA=..., tools/make-film.py), one per step of the scroll,
// from the opening (the arm at rest) to the head taken apart. They follow the very camera keys and arm poses of the Three.js scene (tools/film-data.json is exported from it).
// While the film plays Three.js draws nothing at all: the arm, the cell, Romo, the beams, the boxes, the head and its seven parts are all in the pictures (the labels are HTML).
// - Decoding is off the main thread: createImageBitmap, in a sliding window around the picture shown (ahead of the scroll first), the others are closed; every 8th picture also stays as a
//   small thumbnail, so that a fast jump always has something close to draw. Drawing a ready bitmap is a copy, no decoding on the main thread.
// - Progressive loading, coarse to fine (every 16th picture first). Before anything is decoded the canvas is dark; the first picture is the still of the opening.
// - One picture at a time: no blending between two pictures, it would double the arm while it moves fast.
// - Not ready in 10 s, reduced motion, data saver, a 2G connection or no createImageBitmap: no film at all, the full Three.js scene does it all (the old and complete rendering).
import FILM_POSITIONS from './film-positions.json';

// Where the pictures are in the scroll (tools/make-film-data.mjs): evenly spread in the AMOUNT OF MOTION on screen, so the camera swoops and the sweep of the arm get most of them.
export const positions = FILM_POSITIONS.slice();
export const STEPS = { frames: positions.length, width: 1920, height: 1080, ready: 10000, base: './cell/steps/s-', ext: 'avif',
  cache: { back: 10, ahead: 28, every: 6, inflight: 4, thumb: [960, 540] } };

/** Order of loading: first and last, then every 16th, 8th, 4th, 2nd, and the rest. */
export function loadOrder(n) {
  const seen = new Set(); const out = []; const add = (i) => { if (i >= 0 && i < n && !seen.has(i)) { seen.add(i); out.push(i); } };
  add(0); add(n - 1);
  for (const step of [16, 8, 4, 2, 1]) for (let i = 0; i < n; i += step) add(i);
  return out;
}

/** The loaded picture closest to the wanted one (the wanted one when it is there), -1 when none is. */
export function nearest(have, want) {
  if (have[want]) return want;
  for (let d = 1; d < have.length; d += 1) { if (have[want - d]) return want - d; if (have[want + d]) return want + d; }
  return -1;
}

/** Position in the film for the scroll p of the section (0 to 1): picture i and the share k of the next one. */
export function frameAt(p, n = STEPS.frames) {
  const ps = positions; let lo = 0; let hi = ps.length - 1; const x = Math.min(1, Math.max(0, p));
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (ps[m] <= x) lo = m; else hi = m - 1; }
  const i = Math.min(lo, n - 2); return { i, k: Math.min(1, Math.max(0, (x - ps[i]) / (ps[i + 1] - ps[i]))) };
}

/** The picture is as large as the stage allows, 16:9, centred (the sides of a wide window stay dark, the edges are feathered by the stylesheet). */
export function layout(w, h) {
  const fw = Math.min(w, (h * STEPS.width) / STEPS.height); const fh = (fw * STEPS.height) / STEPS.width;
  return { x: (w - fw) / 2, y: (h - fh) / 2, w: fw, h: fh };
}

/** Aims a Three.js camera at exactly the picture of the film: the film rectangle (16:9, centred) is the full view, the stage is the part of it that shows. */
export function applyFilmView(camera, rect, cw, ch) {
  camera.aspect = rect.w / rect.h; camera.setViewOffset(rect.w, rect.h, -rect.x, -rect.y, cw, ch);
}

/** Pixel position (CSS px of the stage) of a point of the scene, once the camera is aimed with applyFilmView. */
export function projectToStage(camera, point, cw, ch) {
  const v = point.clone().project(camera); return { x: (v.x * 0.5 + 0.5) * cw, y: (-v.y * 0.5 + 0.5) * ch };
}

/** Moves labels apart so that no two overlap: items {x, y} (the anchor), a label is `w` wide and `h` tall, drawn to the right of its anchor. Returns the y offsets to add, same order. */
export function spreadLabels(items, w = 190, h = 28) {
  const idx = items.map((_, i) => i).sort((a, b) => items[a].y - items[b].y); const dy = items.map(() => 0); const placed = [];
  for (const i of idx) {
    let y = items[i].y;
    for (let pass = 0; pass < 8; pass += 1) { let moved = false; for (const j of placed) if (Math.abs(items[j].x - items[i].x) < w && Math.abs(items[j].y + dy[j] - y) < h) { y = items[j].y + dy[j] + h; moved = true; } if (!moved) break; }
    dy[i] = y - items[i].y; placed.push(i);
  }
  return dy;
}

/** The pictures kept decoded around picture i, in the order they are wanted: i, then alternately the ones ahead (in the direction of the scroll, more of them) and behind. */
export function windowAround(i, dir, n, back = STEPS.cache.back, ahead = STEPS.cache.ahead) {
  const fwd = dir >= 0 ? 1 : -1; const out = [i]; const ok = (j) => j >= 0 && j < n;
  for (let d = 1; d <= Math.max(ahead, back); d += 1) {
    if (d <= ahead && ok(i + fwd * d)) out.push(i + fwd * d);
    if (d <= back && ok(i - fwd * d)) out.push(i - fwd * d);
  }
  return out;
}

/**
 * Sliding cache of decoded pictures. blobOf(i): the file of picture i once it is loaded (else null). decode(blob, thumb): promise of a bitmap (full size, or a small one).
 * want(i, dir) says which picture is shown and which way the visitor scrolls: the window around it is decoded, every bitmap outside is close()d.
 * best(i): the bitmap to draw for picture i: its own when decoded, else the nearest one (full size or thumbnail).
 */
export function createBitmapCache({ count, blobOf, decode, onChange = () => {}, back = STEPS.cache.back, ahead = STEPS.cache.ahead, every = STEPS.cache.every, inflight = STEPS.cache.inflight }) {
  const full = new Map(); const thumbs = new Map(); const pending = new Set(); const failed = new Set();
  let cur = 0; let dir = 1; let busy = 0; let dead = false;
  const shut = (b) => { try { b.close?.(); } catch { /* already closed */ } };
  const keep = () => new Set(windowAround(cur, dir, count, back, ahead));
  const thumbIds = []; for (let i = 0; i < count; i += every) thumbIds.push(i); if (thumbIds[thumbIds.length - 1] !== count - 1) thumbIds.push(count - 1);
  function evict() { const k = keep(); for (const [i, b] of full) if (!k.has(i)) { shut(b); full.delete(i); } }
  function nextJob() {
    for (const i of windowAround(cur, dir, count, back, ahead)) if (!full.has(i) && !pending.has(`f${i}`) && !failed.has(`f${i}`) && blobOf(i)) return ['f', i];
    const order = thumbIds.slice().sort((a, b) => Math.abs(a - cur) - Math.abs(b - cur));
    for (const i of order) if (!thumbs.has(i) && !pending.has(`t${i}`) && !failed.has(`t${i}`) && blobOf(i)) return ['t', i];
    return null;
  }
  function pump() {
    while (!dead && busy < inflight) {
      const job = nextJob(); if (!job) return;
      const [kind, i] = job; const key = `${kind}${i}`; busy += 1; pending.add(key);
      const done = (bm) => {
        busy -= 1; pending.delete(key);
        if (!bm) failed.add(key);
        else if (dead) shut(bm);
        else if (kind === 'f') { if (keep().has(i)) full.set(i, bm); else shut(bm); }
        else thumbs.set(i, bm);
        if (bm && !dead) onChange();
        pump();
      };
      let q; try { q = decode(blobOf(i), kind === 't'); } catch { q = Promise.reject(new Error('decode')); }
      Promise.resolve(q).then(done, () => done(null));
    }
  }
  return {
    want(i, d) { cur = i; if (d) dir = d > 0 ? 1 : -1; evict(); pump(); },
    poke: pump,
    best(i) {
      const f = full.get(i); if (f) return { bitmap: f, index: i, exact: true, thumb: false };
      for (let d = 1; d < count; d += 1) for (const j of [i - d, i + d]) { const b = full.get(j) ?? thumbs.get(j); if (b) return { bitmap: b, index: j, exact: false, thumb: !full.has(j) }; }
      return null;
    },
    stats: () => ({ full: full.size, thumbs: thumbs.size, pending: busy, failed: failed.size }),
    has: (i) => full.has(i), keys: () => [...full.keys()],
    dispose() { dead = true; for (const b of full.values()) shut(b); for (const b of thumbs.values()) shut(b); full.clear(); thumbs.clear(); },
  };
}

/** Film grain laid over the picture: a small tile of fine luminance noise, blended in "overlay", that shifts in jumps (about 8 times a second) like the grain of real film. Live, not baked into the pictures: it
 *  stays sharp at every size, costs nothing to encode (noise is what compression eats) and does not freeze when the picture does. */
function makeGrain() {
  const S = 256; const c = document.createElement('canvas'); c.width = S; c.height = S; const x = c.getContext('2d'); const el = document.createElement('div'); el.className = 'film-grain'; el.setAttribute('aria-hidden', 'true');
  if (typeof x?.createImageData !== 'function') return el;
  const im = x.createImageData(S, S);
  let a = 0x9e3779b9; const rnd = () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  for (let i = 0; i < S * S; i += 1) { const v = Math.max(0, Math.min(255, 128 + ((rnd() + rnd() + rnd() - 1.5) * 90))); im.data[i * 4] = im.data[i * 4 + 1] = im.data[i * 4 + 2] = v; im.data[i * 4 + 3] = 255; }
  x.putImageData(im, 0, 0);
  el.style.backgroundImage = `url(${c.toDataURL('image/png')})`; return el;
}

export function createStepsFilm(stage, threeCanvas) {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return null;
  const conn = navigator.connection;
  if (conn && (conn.saveData || /(^|-)2g$/.test(conn.effectiveType || ''))) return null;
  if (typeof createImageBitmap !== 'function') return null;
  const n = STEPS.frames;
  const canvas = document.createElement('canvas'); canvas.width = STEPS.width; canvas.height = STEPS.height; canvas.className = 'film-canvas'; canvas.setAttribute('aria-hidden', 'true');
  stage.insertBefore(canvas, threeCanvas);
  const tag = document.createElement('span'); tag.className = 'film-tag'; tag.textContent = 'Rendu Blender Cycles'; tag.setAttribute('aria-hidden', 'true'); tag.style.opacity = '0'; stage.appendChild(tag);
  const g = canvas.getContext('2d', { alpha: false }); g.imageSmoothingQuality = 'high';
  const grain = makeGrain(); stage.insertBefore(grain, threeCanvas);
  g.fillStyle = '#0b0b0d'; g.fillRect(0, 0, STEPS.width, STEPS.height);
  const blobs = new Array(n).fill(null); const tried = new Array(n).fill(false);
  let ready = false; let dead = false; let rect = layout(800, 450); let cur = 0; let dir = 1; let exact = false; let lastKey = ''; let timer = 0; let fetched = 0; let ok = 0;
  const stat = { drawn: 0 };
  const url = (i) => `${STEPS.base}${String(i).padStart(3, '0')}.${STEPS.ext}`;
  const [tw, th] = STEPS.cache.thumb;
  const api = { onChange: null };
  const cache = createBitmapCache({ count: n, blobOf: (i) => blobs[i], onChange: () => api.onChange?.(),
    decode: (blob, thumb) => (thumb ? createImageBitmap(blob, { resizeWidth: tw, resizeHeight: th, resizeQuality: 'medium' }) : createImageBitmap(blob)) });
  const order = loadOrder(n); const coarse = new Set(order.slice(0, 2 + Math.ceil(n / 16)));
  const nextToFetch = () => {                                                      // the coarse set first, then the pictures nearest to the one shown
    if (fetched < coarse.size) { for (const i of order) if (coarse.has(i) && !tried[i]) return i; }
    let best = -1; for (let i = 0; i < n; i += 1) if (!tried[i] && (best < 0 || Math.abs(i - cur) < Math.abs(best - cur))) best = i;
    return best;
  };
  const worker = async () => {
    for (;;) {
      if (dead) return; const i = nextToFetch(); if (i < 0) return; tried[i] = true;
      try { const r = await fetch(url(i)); if (r.ok) { blobs[i] = await r.blob(); ok += 1; cache.poke(); } } catch { /* a missing picture is skipped: its neighbours stand in */ }
      if (coarse.has(i)) fetched += 1;
      if (!ready && !dead && fetched >= coarse.size && ok >= coarse.size / 2) { ready = true; clearTimeout(timer); api.onChange?.(); }
    }
  };
  const die = () => { if (dead) return; dead = true; clearTimeout(timer); cache.dispose(); canvas.style.display = 'none'; grain.style.display = 'none'; tag.style.opacity = '0'; threeCanvas.style.visibility = ''; api.onChange?.(); };
  timer = setTimeout(() => { if (!ready) die(); }, STEPS.ready);                  // too slow: no film, the Three.js scene does it all
  cache.want(0, 1);
  for (let w = 0; w < 4; w += 1) worker();

  Object.defineProperties(api, Object.getOwnPropertyDescriptors({
    /** True while the film is the picture (loading included): Three.js draws nothing. False once it gave up (the full Three.js scene takes over). */
    get active() { return !dead; },
    get ready() { return ready && !dead; },
    get rect() { return rect; },
    /** True while the picture drawn is not yet the exact one of the scroll (the loop keeps going until the bitmap arrives). */
    get busy() { return !dead && !exact && !(tried[cur] && !blobs[cur]); },
    stat, cache,
    resize(w, h) { rect = layout(w, h); for (const el of [canvas, grain]) Object.assign(el.style, { right: 'auto', bottom: 'auto', left: `${rect.x}px`, top: `${rect.y}px`, width: `${rect.w}px`, height: `${rect.h}px` }); },
    /** Draws the picture of the scroll p (the nearest decoded one when its own is not there yet). */
    show(p) {
      if (dead) return;
      const { i, k } = frameAt(p, n); const idx = k >= 0.5 ? i + 1 : i;
      if (idx !== cur) dir = idx > cur ? 1 : -1; cur = idx;
      cache.want(idx, dir);
      if (threeCanvas.style.visibility !== 'hidden') threeCanvas.style.visibility = 'hidden';
      const b = cache.best(idx); exact = !!b?.exact; if (!b) return;
      tag.style.opacity = '1';
      const key = `${b.index}${b.thumb ? 't' : 'f'}`; if (key === lastKey) return; lastKey = key;
      g.drawImage(b.bitmap, 0, 0, STEPS.width, STEPS.height); stat.drawn += 1;
    },
    dispose() { dead = true; clearTimeout(timer); cache.dispose(); canvas.remove(); grain.remove(); tag.remove(); threeCanvas.style.visibility = ''; },
  }));
  return api;
}
