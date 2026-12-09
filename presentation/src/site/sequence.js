// The head taking itself apart: a Blender image sequence painted on a canvas and played by the scroll.
// Light on purpose: WebP frames loaded in stages (every 8th, then 4th, 2nd, all) only when the visitor gets near,
// the first frame as a poster, a smaller set on phones, and a still image with reduced motion.
// Thin leader lines join each label to its part (positions computed in Blender, one set per frame).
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
  const view = root.querySelector('.seq-view');
  const svg = root.querySelector('.seq-lines');
  const meter = root.querySelector('[data-meter]');
  const NS = 'http://www.w3.org/2000/svg';
  let anchors = null, shown = -1, want = reduced ? 1 : 0;
  const marks = parts.map(() => {
    const l = document.createElementNS(NS, 'line'), c = document.createElementNS(NS, 'circle'); c.setAttribute('r', '3.5'); svg.append(l, c); return { l, c };
  });

  function paint() {
    const k = Math.round(want * (N - 1)); let best = -1;
    for (let d = 0; d < N; d++) { if (frames[k - d]) { best = k - d; break; } if (frames[k + d]) { best = k + d; break; } }
    if (best >= 0 && best !== shown) {
      const im = frames[best];
      if (cv.width !== im.naturalWidth) { cv.width = im.naturalWidth; cv.height = im.naturalHeight; }
      ctx.clearRect(0, 0, cv.width, cv.height); ctx.drawImage(im, 0, 0); shown = best; root.classList.add('ready');
    }
  }
  function lines() {
    if (!anchors || getComputedStyle(svg).display === 'none') return;
    const v = view.getBoundingClientRect(), c = cv.getBoundingClientRect();
    const s = Math.min(c.width / cv.width, c.height / cv.height), dw = cv.width * s, dh = cv.height * s;
    const ox = c.left - v.left + (c.width - dw) / 2, oy = c.top - v.top + (c.height - dh) / 2;
    const f = want * (N - 1), i0 = Math.floor(f), i1 = Math.min(N - 1, i0 + 1), t = f - i0;
    parts.forEach((li, i) => {
      const a0 = anchors[i0][li.dataset.part], a1 = anchors[i1][li.dataset.part], m = marks[i];
      const x = ox + (a0[0] + (a1[0] - a0[0]) * t) * dw, y = oy + (a0[1] + (a1[1] - a0[1]) * t) * dh;
      const r = li.getBoundingClientRect();
      m.l.setAttribute('x1', x); m.l.setAttribute('y1', y); m.l.setAttribute('x2', r.left - v.left - 10); m.l.setAttribute('y2', r.top - v.top + r.height / 2);
      m.c.setAttribute('cx', x); m.c.setAttribute('cy', y);
    });
  }
  function light() {
    parts.forEach((p, i) => { const on = want >= 0.12 + (i / parts.length) * 0.6; p.classList.toggle('on', on); marks[i].l.classList.toggle('on', on); marks[i].c.classList.toggle('on', on); });
    if (meter) meter.textContent = String(Math.round(want * 100)).padStart(2, '0');
  }
  function load(i) {
    if (frames[i]) return;
    const im = new Image(); im.decoding = 'async';
    im.onload = () => { frames[i] = im; paint(); lines(); };
    im.src = url(i);
  }
  function start() { // staged: every 8th frame first, then 4th, 2nd, all; five at a time so the page stays free
    const order = [];
    for (const step of [8, 4, 2, 1]) for (let i = 0; i < N; i += step) if (!order.includes(i)) order.push(i);
    if (!order.includes(N - 1)) order.push(N - 1);
    let cur = 0;
    (function pump() { for (let n = 0; n < 5 && cur < order.length; n++) load(order[cur++]); if (cur < order.length) setTimeout(pump, 60); })();
    fetch(`${base}/a.json`).then((r) => r.json()).then((j) => { anchors = j; lines(); }).catch(() => {});
  }
  const near = new IntersectionObserver((e) => { if (e.some((x) => x.isIntersecting)) { near.disconnect(); start(); } }, { rootMargin: '1500px 0px' });
  near.observe(root);

  if (reduced) { light(); load(N - 1); return; }
  const state = { p: 0 };
  // the stage stays pinned for about a screen and a third while the playhead goes from the assembled head to the exploded one
  ScrollTrigger.create({ trigger: root, start: 'top top', end: '+=130%', pin: root.querySelector('.seq-sticky'), pinSpacing: true, scrub: 0.4,
    onUpdate: (self) => { state.p = self.progress; } });
  gsap.ticker.add(() => { // eased playhead: follows the scroll with a little inertia
    const d = state.p - want; if (Math.abs(d) < 0.0005 && want === state.p) return;
    want += d * 0.18; if (Math.abs(state.p - want) < 0.0005) want = state.p;
    paint(); light(); lines();
  });
  addEventListener('resize', lines);
  const poster = root.querySelector('img'); if (poster) poster.hidden = false;
}
