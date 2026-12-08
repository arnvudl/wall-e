// The Blender film of the six steps (src/site/hero3d.js plays it): 180 pictures calculated with Cycles (tools/render-cell.py FILM_DATA=..., tools/make-film.py),
// drawn on a canvas under the Three.js canvas, one picture per step of the scroll. The pictures follow the very camera keys and arm poses of the Three.js scene
// (tools/film-data.json is exported from it), so that what Three.js still draws on top (the beams of the cameras, the scan, the boxes round the pieces,
// the measure, the exchange square) stays glued to the picture.
// - Progressive loading, coarse to fine (every 16th picture first): any scroll position has a picture close by, and the canvas keeps the last picture it drew, so nothing is white.
// - One picture per step of the scroll (about 30 px each): no blending between two pictures, it would double the arm while it moves fast.
// - Not ready in 10 s, reduced motion, data saver or a 2G connection: no film at all, the full Three.js scene stays (the old and complete rendering).
export const STEPS = { frames: 180, width: 1600, height: 900, from: 0.05, to: 0.8, ready: 10000, ramp: [0.05, 0.065, 0.765, 0.795], base: './cell/steps/s-' };

const smooth = (a, b, x) => { const k = Math.min(1, Math.max(0, (x - a) / (b - a))); return k * k * (3 - 2 * k); };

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

/** Position in the film for the scroll p of the section: picture i and the share k of the next one. */
export function frameAt(p, n = STEPS.frames) {
  const t = Math.min(1, Math.max(0, (p - STEPS.from) / (STEPS.to - STEPS.from))) * (n - 1); const i = Math.min(n - 2, Math.floor(t));
  return { i, k: t - i };
}

/** How much of the film is shown at scroll p (0 to 1): it fades in after the cursor opening, and out when the head is taken apart. */
export function alphaAt(p) { const r = STEPS.ramp; return smooth(r[0], r[1], p) * (1 - smooth(r[2], r[3], p)); }

/** The picture is as large as the stage allows, 16:9, centred (the sides of a wide window stay dark, the edges are feathered by the stylesheet). */
export function layout(w, h) {
  const fw = Math.min(w, (h * STEPS.width) / STEPS.height); const fh = (fw * STEPS.height) / STEPS.width;
  return { x: (w - fw) / 2, y: (h - fh) / 2, w: fw, h: fh };
}

export function createStepsFilm(stage, threeCanvas) {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return null;
  const conn = navigator.connection;
  if (conn && (conn.saveData || /(^|-)2g$/.test(conn.effectiveType || ''))) return null;
  const n = STEPS.frames;
  const canvas = document.createElement('canvas'); canvas.width = STEPS.width; canvas.height = STEPS.height; canvas.className = 'film-canvas'; canvas.setAttribute('aria-hidden', 'true');
  canvas.style.display = 'none'; stage.insertBefore(canvas, threeCanvas);
  const tag = document.createElement('span'); tag.className = 'film-tag'; tag.textContent = 'Rendu Blender Cycles'; tag.setAttribute('aria-hidden', 'true'); tag.style.opacity = '0'; stage.appendChild(tag);
  const g = canvas.getContext('2d', { alpha: false });
  const images = new Array(n).fill(null); let ready = false; let dead = false; let mix = 0; let lastT = 0; let lastKey = ''; let rect = layout(800, 450);
  const stat = { drawn: 0 };
  const url = (i) => `${STEPS.base}${String(i).padStart(3, '0')}.webp`;
  const order = loadOrder(n); const first = new Set(order.slice(0, 2 + Math.ceil(n / 16)));
  let next = 0; let firstDone = 0; let timer = 0;
  const worker = async () => {
    while (!dead && next < order.length) {
      const i = order[next]; next += 1;
      try { const im = new Image(); im.decoding = 'async'; im.src = url(i); await im.decode(); images[i] = im; } catch { /* a missing picture is skipped: its neighbours stand in */ }
      if (first.has(i)) { firstDone += 1; if (firstDone >= first.size && !dead) { ready = true; clearTimeout(timer); } }
    }
  };
  timer = setTimeout(() => { if (!ready) dead = true; }, STEPS.ready);                  // too slow: no film, the Three.js scene does it all
  for (let w = 0; w < 4; w += 1) worker();

  const api = {
    get ready() { return ready && !dead; },
    get rect() { return rect; },
    /** True while the film is still fading in after it became ready (the loop must keep drawing, even when the visitor does not scroll). */
    get busy() { return ready && !dead && mix < 1; },
    stat, images,
    resize(w, h) { rect = layout(w, h); Object.assign(canvas.style, { left: `${rect.x}px`, top: `${rect.y}px`, width: `${rect.w}px`, height: `${rect.h}px`, inset: 'auto' }); canvas.style.left = `${rect.x}px`; canvas.style.top = `${rect.y}px`; },
    /** Share of the film shown at p, eased in time when the pictures have just become ready (no sudden jump when the visitor is already far). */
    alpha(p) {
      const now = performance.now(); const dt = lastT ? Math.min(0.1, (now - lastT) / 1000) : 0; lastT = now;
      mix = ready && !dead ? Math.min(1, mix + dt / 0.6) : 0;
      return alphaAt(p) * mix;
    },
    /** Draws the picture of the scroll p, shows the canvas with the opacity a, above (a < 1) or under (a = 1) the Three.js canvas. */
    show(p, a) {
      tag.style.opacity = a >= 0.999 ? '1' : '0'; canvas.style.display = a > 0.001 ? 'block' : 'none'; canvas.style.opacity = a >= 0.999 ? '1' : a.toFixed(3); canvas.style.zIndex = a >= 0.999 ? '0' : '1';
      if (a <= 0.001) return;
      const { i, k } = frameAt(p, n); const a0 = nearest(images, Math.round(i + k)); if (a0 < 0) return;   // one picture at a time: blending two of them would double the arm while it moves fast
      const key = `${a0}`; if (key === lastKey) return; lastKey = key;
      g.globalAlpha = 1; g.drawImage(images[a0], 0, 0, STEPS.width, STEPS.height);
      stat.drawn += 1;
    },
    dispose() { dead = true; clearTimeout(timer); canvas.remove(); tag.remove(); },
  };
  return api;
}
