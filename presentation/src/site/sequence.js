// The head taking itself apart: a Blender image sequence painted on a canvas and played by the scroll.
// Light on purpose: WebP frames loaded in stages (every 8th, then 4th, 2nd, all), a poster until the first frame lands,
// a smaller set on phones, and a still image with reduced motion.
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';

export function mountSequence(root, { reduced = false } = {}) {
  const cv = root.querySelector('canvas');
  const ctx = cv.getContext('2d');
  const N = Number(root.dataset.frames) || 48;
  const small = matchMedia('(max-width: 700px)').matches;
  const base = root.dataset.base;
  const url = (i) => `${base}/${small ? 's' : 'f'}${String(i).padStart(2, '0')}.webp`;
  const frames = new Array(N);
  const parts = [...root.querySelectorAll('[data-part]')];
  const meter = root.querySelector('[data-meter]');
  const poster = root.querySelector('img');
  let shown = -1, want = 0;

  function paint() {
    // nearest loaded frame to the one asked for
    let k = Math.round(want * (N - 1)), best = -1;
    for (let d = 0; d < N; d++) { if (frames[k - d]) { best = k - d; break; } if (frames[k + d]) { best = k + d; break; } }
    if (best < 0 || best === shown) return;
    const im = frames[best];
    if (cv.width !== im.naturalWidth) { cv.width = im.naturalWidth; cv.height = im.naturalHeight; }
    ctx.clearRect(0, 0, cv.width, cv.height);
    ctx.drawImage(im, 0, 0);
    shown = best;
    root.classList.add('ready');
  }
  function light() {
    parts.forEach((p, i) => p.classList.toggle('on', want >= 0.12 + (i / parts.length) * 0.62));
    if (meter) meter.textContent = String(Math.round(want * 100)).padStart(2, '0');
  }
  function load(i) {
    if (frames[i]) return;
    const im = new Image(); im.decoding = 'async';
    im.onload = () => { frames[i] = im; paint(); };
    im.src = url(i);
  }
  const order = [];
  for (const step of [8, 4, 2, 1]) for (let i = 0; i < N; i += step) if (!order.includes(i)) order.push(i);
  order.push(N - 1);
  let cur = 0;
  (function pump() { // five at a time, so the page stays free
    for (let n = 0; n < 5 && cur < order.length; n++) load(order[cur++]);
    if (cur < order.length) setTimeout(pump, 60);
  })();

  if (reduced) {
    want = 1; light(); load(N - 1); frames.length && paint();
    return;
  }
  gsap.registerPlugin(ScrollTrigger);
  const state = { p: 0 };
  gsap.to(state, {
    p: 1, ease: 'none',
    scrollTrigger: { trigger: root.querySelector('.seq-track'), start: 'top top', end: 'bottom bottom', scrub: 0.4 },
    onUpdate: () => { want = state.p; paint(); light(); },
  });
  if (poster) poster.hidden = false;
}
