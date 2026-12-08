// The Blender film of the cell, played by the scroll (like an Apple product page): 120 pictures calculated with Blender Cycles
// (tools/render-cell.py FILM=1, tools/make-film.py), drawn one at a time on a canvas, tied to the scroll with GSAP ScrollTrigger.
// - The still picture (cellule-rendu.jpg) stays in the page: it is what is seen until the film is ready, and for good if the loading is slow,
//   if the visitor asked for reduced motion, or if the connection is slow or saves data.
// - Progressive loading: the pictures come coarse to fine (every 16th, then every 8th ...), so that any scroll position always has a picture
//   close by; the canvas keeps the last picture it drew, so nothing is ever white.
// - The picture shown follows the scroll with a slight inertia (a few frames), drawn only when the number changes.
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';

export const FILM = { frames: 120, width: 1920, height: 810, ready: 10000 };

// order of loading: 0, last, then every 16th, 8th, 4th, 2nd, and the rest
export function loadOrder(n) {
  const seen = new Set(); const out = []; const add = (i) => { if (i >= 0 && i < n && !seen.has(i)) { seen.add(i); out.push(i); } };
  add(0); add(n - 1);
  for (const step of [16, 8, 4, 2, 1]) for (let i = 0; i < n; i += step) add(i);
  return out;
}

// the loaded picture closest to the wanted one (the wanted one when it is there)
export function nearest(have, want) {
  if (have[want]) return want;
  for (let d = 1; d < have.length; d += 1) { if (have[want - d]) return want - d; if (have[want + d]) return want + d; }
  return -1;
}

export function mountFilm(root) {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return null;
  const conn = navigator.connection;
  if (conn && (conn.saveData || /(^|-)2g$/.test(conn.effectiveType || ''))) return null;
  const frame = root.querySelector('.frame'); const clip = root.querySelector('.clip');
  if (!frame || !clip) return null;
  const n = Number(root.dataset.frames) || FILM.frames; const base = root.dataset.src || './cell/film/f-';
  const canvas = document.createElement('canvas'); canvas.width = FILM.width; canvas.height = FILM.height; canvas.className = 'film-canvas'; canvas.setAttribute('aria-hidden', 'true');
  const g = canvas.getContext('2d', { alpha: false });
  const images = new Array(n).fill(null); let shown = -1; let live = false; let dead = false;
  const stat = { drawn: 0, ticks: 0 };
  const url = (i) => `${base}${String(i).padStart(3, '0')}.webp`;
  const draw = (i) => { const k = nearest(images, i); if (k < 0 || k === shown) return; shown = k; g.drawImage(images[k], 0, 0, FILM.width, FILM.height); stat.drawn += 1; };

  const order = loadOrder(n); const first = new Set(order.slice(0, 2 + Math.ceil(n / 16)));
  let next = 0; let firstDone = 0;
  const begin = () => new Promise((resolve) => {
    const worker = async () => {
      while (!dead && next < order.length) {
        const i = order[next]; next += 1;
        try {
          const im = new Image(); im.decoding = 'async'; im.src = url(i); await im.decode(); images[i] = im;
        } catch { /* a missing picture is skipped: its neighbours stand in */ }
        if (first.has(i)) { firstDone += 1; if (firstDone >= first.size) resolve(true); }
        if (live) draw(want);
      }
    };
    for (let w = 0; w < 4; w += 1) worker();
    setTimeout(() => resolve(false), FILM.ready);                                  // too slow: the still picture stays
  });

  let want = 0; let eased = 0; let target = 0;
  const tick = () => { stat.ticks += 1; eased += (target - eased) * 0.16; if (Math.abs(target - eased) < 0.0005) eased = target; want = Math.round(eased * (n - 1)); draw(want); };
  const start = () => {
    gsap.registerPlugin(ScrollTrigger);
    root.classList.add('film-live'); clip.append(canvas);
    const tag = document.createElement('span'); tag.className = 'film-tag'; tag.textContent = 'Rendu Blender Cycles'; clip.append(tag);
    ScrollTrigger.create({ trigger: root, start: 'top top', end: 'bottom bottom', onUpdate: (self) => { target = self.progress; } });
    gsap.ticker.add(tick); live = true; draw(0);
    window.__film = { stat, images, get shown() { return shown; }, get loaded() { return images.filter(Boolean).length; } };
    ScrollTrigger.refresh();
  };
  // loading starts when the section comes within two screens
  const io = new IntersectionObserver((entries) => { if (entries.some((e) => e.isIntersecting)) { io.disconnect(); begin().then((ok) => { if (ok && !dead) start(); else dead = true; }); } }, { rootMargin: '200% 0px' });
  io.observe(root);
  return { dispose() { dead = true; io.disconnect(); gsap.ticker.remove(tick); } };
}
