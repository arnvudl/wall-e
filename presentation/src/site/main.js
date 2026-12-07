const KEY = 'so101-theme';
const html = document.documentElement;
const read = () => { try { return localStorage.getItem(KEY); } catch { return null; } };
const theme = () => (html.dataset.theme === 'light' ? 'light' : 'dark');

html.dataset.theme = read() === 'light' ? 'light' : 'dark';           // black unless the visitor chose otherwise

const stageEls = [...document.querySelectorAll('[data-stage]')];
const replayEls = [...document.querySelectorAll('[data-replay]')];
const stages = [];
if (stageEls.length) {                                                  // the team page has no scene: it never loads Three.js
  import('./player.js').then(({ mountStage }) => stageEls.forEach((el) => stages.push(mountStage(el, theme))));
}
// The replay is heavy (its own WebGL context and model): build it only when the visitor is about to reach it.
if (replayEls.length) {
  const near = new IntersectionObserver((entries) => entries.forEach((e) => {
    if (!e.isIntersecting) return;
    near.unobserve(e.target);
    import('./replay.js').then(({ mountReplay }) => stages.push(mountReplay(e.target, theme)));
  }), { rootMargin: '900px 0px' });
  replayEls.forEach((el) => near.observe(el));
}

// motion: reading progress, reveal on scroll, glow that follows the pointer, counters
const bar = document.createElement('div'); bar.className = 'progress'; bar.setAttribute('aria-hidden', 'true'); document.body.prepend(bar);
const onScroll = () => { const h = document.documentElement; bar.style.setProperty('--p', String(Math.min(1, h.scrollTop / Math.max(1, h.scrollHeight - h.clientHeight)))); };
addEventListener('scroll', onScroll, { passive: true }); onScroll();
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
const reveal = new IntersectionObserver((entries) => entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add('in'); reveal.unobserve(e.target); } }), { threshold: 0.12, rootMargin: '0px 0px -6% 0px' });
document.querySelectorAll('.rv').forEach((el) => (reduceMotion ? el.classList.add('in') : reveal.observe(el)));
document.addEventListener('pointermove', (ev) => { const c = ev.target.closest?.('.card'); if (c) { const r = c.getBoundingClientRect(); c.style.setProperty('--mx', `${ev.clientX - r.left}px`); c.style.setProperty('--my', `${ev.clientY - r.top}px`); } });
const counters = new IntersectionObserver((entries) => entries.forEach((e) => {
  if (!e.isIntersecting) return;
  counters.unobserve(e.target);
  const to = Number(e.target.dataset.count); const t0 = performance.now();
  const step = (now) => { const k = Math.min(1, (now - t0) / 1100); e.target.textContent = String(Math.round(to * (1 - (1 - k) ** 3))); if (k < 1) requestAnimationFrame(step); };
  if (reduceMotion) e.target.textContent = String(to); else requestAnimationFrame(step);
}), { threshold: 0.6 });
document.querySelectorAll('[data-count]').forEach((el) => counters.observe(el));
const toggle = document.querySelector('[data-theme-toggle]');
const label = () => { if (toggle) { toggle.textContent = theme() === 'dark' ? 'Version claire' : 'Version noire'; toggle.setAttribute('aria-pressed', String(theme() === 'light')); } };
label();
toggle?.addEventListener('click', () => {
  html.dataset.theme = theme() === 'dark' ? 'light' : 'dark';
  try { localStorage.setItem(KEY, theme()); } catch { /* private mode: the choice just is not kept */ }
  stages.forEach((s) => s.setTheme(theme()));
  label();
});

const here = location.pathname.split('/').pop() || 'index.html';
document.querySelectorAll('.nav a').forEach((a) => { if (a.getAttribute('href').replace('./', '') === here) a.setAttribute('aria-current', 'page'); });
