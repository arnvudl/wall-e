import('./hero-intro.js').then(({ heroIntro }) => heroIntro());
const adam = document.querySelector('[data-adam]');
if (adam) import('./adam.js').then(({ mountAdam }) => mountAdam(adam));
const html = document.documentElement;
const theme = () => 'dark';                                              // black only: no light version
html.dataset.theme = 'dark';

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
const here = location.pathname.split('/').pop() || 'index.html';
document.querySelectorAll('.nav a').forEach((a) => { if (a.getAttribute('href').replace('./', '') === here) a.setAttribute('aria-current', 'page'); });

// the real cell: hovering a pin or a list line lights up its counterpart
document.querySelectorAll('[data-tour]').forEach((tour) => {
  const set = (id) => { if (id) tour.dataset.active = id; else delete tour.dataset.active; tour.querySelectorAll('[data-pin]').forEach((e) => e.classList.toggle('on', e.dataset.pin === id)); };
  tour.addEventListener('pointerover', (ev) => { const e = ev.target.closest('[data-pin]'); if (e) set(e.dataset.pin); });
  tour.addEventListener('pointerleave', () => set(null));
  tour.addEventListener('focusin', (ev) => { const e = ev.target.closest('[data-pin]'); if (e) set(e.dataset.pin); });
  tour.addEventListener('focusout', () => set(null));
});

// words rise out of a mask on section titles (only plain-text titles, so nothing inside them is broken)
document.querySelectorAll('h2.rv').forEach((h) => {
  if (h.children.length || reduceMotion) return;
  const words = h.textContent.trim().split(/\s+/);
  h.textContent = '';
  words.forEach((word, i) => {
    const outer = document.createElement('span'); outer.className = 'w';
    const inner = document.createElement('span'); inner.textContent = word; inner.style.setProperty('--i', String(i));
    outer.append(inner); h.append(outer, ' ');
  });
});

// ruler rail: one tick scale on the left, one chapter per section marked data-rail
const railSections = [...document.querySelectorAll('[data-rail]')];
if (railSections.length > 2) {
  const rail = document.createElement('nav'); rail.className = 'rail'; rail.setAttribute('aria-label', 'Chapitres');
  const list = document.createElement('ol');
  const links = railSections.map((sec, i) => {
    if (!sec.id) sec.id = `ch-${i}`;
    const li = document.createElement('li'); const a = document.createElement('a'); a.href = `#${sec.id}`;
    const n = document.createElement('small'); n.textContent = String(i).padStart(2, '0');
    a.append(n, sec.dataset.rail); li.append(a); list.append(li); return a;
  });
  rail.append(list); document.body.append(rail);
  const mark = () => {
    const mid = innerHeight * 0.4; let cur = 0;
    railSections.forEach((sec, i) => { if (sec.getBoundingClientRect().top <= mid) cur = i; });
    links.forEach((a, i) => a.setAttribute('aria-current', String(i === cur)));
    rail.style.setProperty('--rp', String(links.length > 1 ? cur / (links.length - 1) : 0));
  };
  addEventListener('scroll', mark, { passive: true }); addEventListener('resize', mark); mark();
}

// A2 — camera mode on the real photo: boxes are drawn by hand over the picture to show what the cell keeps (shape and colour).
// It is an illustration, not the detector's output, and the text says so.
document.querySelectorAll('[data-tour]').forEach((tour) => {
  const fig = tour.querySelector('.tour-fig'); const btn = tour.querySelector('[data-mode]'); const out = tour.querySelector('[data-verdict]');
  if (!fig || !btn || !out) return;
  const idle = out.textContent;
  btn.addEventListener('click', () => {
    const on = btn.getAttribute('aria-pressed') !== 'true';
    btn.setAttribute('aria-pressed', String(on)); fig.classList.toggle('sees', on);
    out.innerHTML = on ? '<b>4 pièces repérées : 1 triangle rouge · 2 cercle orange · 3 étoile verte · 4 hexagone jaune.</b> Chacune est reconnue par sa forme et sa couleur. Illustration : les cadres sont placés à la main sur la photo, ce n’est pas la sortie réelle du détecteur.' : idle;
  });
});

// animated diagrams (shared engine) — loaded only on pages that have one
if (document.querySelector('[data-diagram]')) import('./diagram.js').then(({ mountDiagrams }) => mountDiagrams());

// calculation ⇄ photo: the slider wipes the drawn model over the real image
document.querySelectorAll('[data-wipe]').forEach((fig) => {
  const r = fig.querySelector('[data-wipe-range]'); const box = fig.querySelector('.wipe-box');
  const set = () => box.style.setProperty('--w', `${r.value}`);
  r.addEventListener('input', set); set();
});

// A4 — the exploded gripper loads (and starts its own WebGL context) only when it is about to be seen
document.querySelectorAll('[data-pince]').forEach((el) => {
  const io = new IntersectionObserver((e) => { if (!e[0].isIntersecting) return; io.disconnect(); import('./pince.js').then(({ mountPince }) => mountPince(el)); }, { rootMargin: '600px 0px' });
  io.observe(el);
});

// the camera view switches itself on once the photo is mostly on screen (the button still turns it off)
document.querySelectorAll('[data-tour] .tour-fig').forEach((fig) => {
  const btn = fig.querySelector('[data-mode]'); if (!btn || reduceMotion) return;
  const io = new IntersectionObserver((e) => { if (e[0].intersectionRatio < 0.6) return; io.disconnect(); setTimeout(() => { if (btn.getAttribute('aria-pressed') !== 'true') btn.click(); }, 600); }, { threshold: [0.6] });
  io.observe(fig);
});
