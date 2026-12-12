// Scroll animations of the site: GSAP ScrollTrigger. Only called when the visitor has not asked for reduced motion
// (main.js shows everything at once in that case). Titles, texts and cards fade in and rise; the picture of the cell drifts slowly.
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { ScrollSmoother } from 'gsap/ScrollSmoother';
import { mountSequence } from './sequence.js';

export function mountScroll() {
  gsap.registerPlugin(ScrollTrigger, ScrollSmoother);

  // smoothed scrolling is off: it made the page trail the wheel by a second (and worse on battery). Native scroll everywhere.
  let smoother = null;
  if (false && matchMedia('(pointer: fine)').matches) {
    const main = document.getElementById('contenu'), foot = document.querySelector('footer');
    const wrap = document.createElement('div'), content = document.createElement('div'); wrap.id = 'smooth-wrapper'; content.id = 'smooth-content';
    main.before(wrap); wrap.append(content); content.append(main); if (foot) content.append(foot);
    smoother = ScrollSmoother.create({ wrapper: wrap, content, smooth: 1, effects: false });
    document.addEventListener('click', (e) => {
      const a = e.target.closest && e.target.closest('a[href^="#"]'); if (!a) return;
      const t = document.querySelector(a.getAttribute('href')); if (!t) return;
      e.preventDefault(); smoother.scrollTo(t, true, 'top 10%');
    });
  }
  gsap.defaults({ ease: 'power2.out' });

  // the opening: eyebrow, title, text and buttons arrive one after the other
  const lead = document.querySelectorAll('.hero .copy > *');
  if (lead.length) gsap.from(lead, { autoAlpha: 0, y: 28, duration: 0.8, stagger: 0.12, delay: 0.1 });

  // every block marked .rv: it appears when it enters the screen, cards of a row one after the other
  ScrollTrigger.batch('.rv', {
    start: 'top 88%',
    once: true,
    onEnter: (batch) => gsap.fromTo(batch, { autoAlpha: 0, y: 32 }, {
      autoAlpha: 1, y: 0, duration: 0.7, stagger: 0.1, overwrite: true,
      onComplete: () => batch.forEach((el) => { el.classList.add('in'); gsap.set(el, { clearProps: 'opacity,visibility,transform' }); }),
    }),
  });

  // slight parallax on the image of the cell: the picture moves a little slower than the page
  document.querySelectorAll('.clip .render').forEach((img) => {
    gsap.fromTo(img, { yPercent: -4, scale: 1.1 }, {
      yPercent: 4, scale: 1.1, ease: 'none',
      scrollTrigger: { trigger: img.closest('.clip'), start: 'top bottom', end: 'bottom top', scrub: 0.6 },
    });
  });

  // the path of the piece: each picture is drawn open from the left, settles from a slight zoom, and keeps drifting while it is on screen
  const stops = [...document.querySelectorAll('.parcours .stop')];
  stops.forEach((stop) => {
    const img = stop.querySelector('figure img'); if (!img) return;
    gsap.fromTo(img, { clipPath: 'inset(0 100% 0 0)', scale: 1.08 }, {
      clipPath: 'inset(0 0% 0 0)', scale: 1, duration: 1.1, ease: 'power3.out', clearProps: 'clipPath',
      scrollTrigger: { trigger: stop, start: 'top 60%', once: true },
    });
    // Serve: the picture rolls in from the side as the page moves; ChainGPT: the ghost number slides the other way
    gsap.fromTo(img, { xPercent: -14 }, { xPercent: 0, ease: 'none', scrollTrigger: { trigger: stop, start: 'top 90%', end: 'top 25%', scrub: 0.6 } });
    gsap.fromTo(stop, { '--gx': '12vw' }, { '--gx': '-8vw', ease: 'none', scrollTrigger: { trigger: stop, start: 'top bottom', end: 'bottom top', scrub: 0.6 } });
    const h = stop.querySelector('.stop-text h2');
    if (h) gsap.from(h, { x: -36, duration: 0.8, scrollTrigger: { trigger: stop, start: 'top 55%', once: true } });
  });

  // a small stepsNav on the side: six numbers, the current step lit
  const steps = stops.filter((el) => /^etape-\d$/.test(el.id));
  if (steps.length) {
    const stepsNav = document.createElement('nav'); stepsNav.className = 'steps-nav'; stepsNav.setAttribute('aria-label', 'Les six étapes');
    steps.forEach((el, i) => { el.dataset.n = String(i + 1).padStart(2, '0'); const a = document.createElement('a'); a.href = '#' + el.id; a.textContent = String(i + 1); a.setAttribute('aria-label', 'Étape ' + (i + 1)); a.dataset.name = (el.querySelector('h2') || {}).textContent || ''; stepsNav.append(a); });
    document.body.append(stepsNav);
    // shown over the steps, hidden while the pince sequence is on screen
    let inParcours = false, inPince = false; const sync = () => { stepsNav.classList.toggle('show', inParcours && !inPince); };
    stepsNav._setParcours = (v) => { inParcours = v; sync(); };
    stepsNav._setPince = (v) => { inPince = v; sync(); };
  }

  // Serve: the big titles fill word by word, driven by the scroll (the words stay real text for readers)
  // not on the technique modules (main.vis): their titles run over two lines and the second line stayed dim
  document.querySelectorAll('.parcours .stop-text h2, .seq-title, main:not(.vis) .block h2:not(.still)').forEach((h) => {
    const words = h.textContent.trim().split(/\s+/); h.setAttribute('aria-label', h.textContent.trim());
    h.textContent = ''; words.forEach((w) => { const sp = document.createElement('span'); sp.className = 'wd'; sp.setAttribute('aria-hidden', 'true'); sp.textContent = w + ' '; h.append(sp); });
    gsap.fromTo(h.querySelectorAll('.wd'), { opacity: 0.12 }, { opacity: 1, stagger: 0.25, ease: 'none',
      scrollTrigger: { trigger: h, start: 'top 85%', end: 'top 45%', scrub: 0.4 } });
  });

  // ChainGPT and Serve: on a wide screen each step stays pinned for a moment while the picture settles (sticky scene, scrubbed)
  // pins are created in page order (the sequence sits between steps 3 and 4), so ScrollTrigger measures each one after the previous
  const wide = matchMedia('(min-width: 1100px) and (min-height: 600px)').matches;
  document.querySelectorAll('.parcours .stop, .parcours .seq').forEach((el) => {
    if (el.classList.contains('seq')) { mountSequence(el); return; }
    const img = el.querySelector('figure img'); if (!img || !wide) return;
    // no pin: the page never stops under the visitor's wheel, the picture just settles as the step crosses the screen
    const tl = gsap.timeline({ scrollTrigger: { trigger: el, start: 'top 85%', end: 'top 15%', scrub: 0.5 } });
    tl.fromTo(img, { scale: 0.94 }, { scale: 1.03, ease: 'none' }, 0)
      .fromTo(el.querySelector('.stop-text'), { y: 30, opacity: 0.4 }, { y: 0, opacity: 1, ease: 'none' }, 0);
  });
  // the side numbers follow the steps; made after the pins so each step is measured with its pin spacer
  const dots = [...document.querySelectorAll('.steps-nav a')];
  const pinceEl = document.getElementById('pince'), sn = document.querySelector('.steps-nav');
  // measured live from the section itself, so pin spacers can never skew it
  const parcoursEl = document.querySelector('.parcours');
  if (sn && parcoursEl) ScrollTrigger.create({ start: 0, end: 'max', onUpdate: () => { const r = parcoursEl.getBoundingClientRect(), h = window.innerHeight * 0.5; sn._setParcours(r.top < h && r.bottom > h); } });
  if (pinceEl && sn) ScrollTrigger.create({ trigger: pinceEl.closest('.pin-spacer') || pinceEl, start: 'top 80%', end: 'bottom 20%', onToggle: (st) => sn._setPince(st.isActive) });
  steps.forEach((el, i) => ScrollTrigger.create({ trigger: el.closest('.pin-spacer') || el, start: 'top 55%', end: 'bottom 55%', onToggle: (st) => { if (st.isActive) dots.forEach((d, j) => d.classList.toggle('on', j === i)); } }));

  // decision picture: like a GIF, the three rules light up in turn on their own; pointing at a rule (or focusing it) freezes the picture on that rule
  const decide = document.getElementById('decide-fig'), rules = [...document.querySelectorAll('#decider .rule li')];
  if (decide && rules.length === 3) {
    const list = document.querySelector('#decider .rule'); decide.classList.add('live'); list.classList.add('live');
    let cur = 0, held = false, visible = false, timer = 0;
    const light = (n) => { cur = n; decide.dataset.lit = n || ''; rules.forEach((li, i) => li.classList.toggle('on', i + 1 === n)); };
    const stop = () => { clearInterval(timer); timer = 0; };
    const run = () => { if (timer || held || !visible) return; timer = setInterval(() => light(cur % 3 + 1), 3200); };
    rules.forEach((li, i) => {
      li.tabIndex = 0;
      const hold = () => { held = true; stop(); light(i + 1); };
      const free = () => { held = false; run(); };
      li.addEventListener('mouseenter', hold); li.addEventListener('focus', hold);
      li.addEventListener('mouseleave', free); li.addEventListener('blur', free);
    });
    ScrollTrigger.create({ trigger: '#decider', start: 'top 80%', end: 'bottom 20%',
      onToggle: (st) => { visible = st.isActive; if (visible) { if (!cur) light(1); run(); } else stop(); } });
  }

  // Projet page: a salmon trace draws itself along the eight processes, each dot lights up, and the picture beside them changes
  const trace = document.querySelector('.trace-list');
  if (trace) {
    const procs = [...trace.querySelectorAll('.proc')], art = document.querySelector('.trace-art'), pics = art ? [...art.querySelectorAll('img')] : [];
    gsap.fromTo(trace.querySelector('.trace-line i'), { scaleY: 0 }, { scaleY: 1, ease: 'none', scrollTrigger: { trigger: trace, start: 'top 55%', end: 'bottom 55%', scrub: 0.4 } });
    procs.forEach((p, i) => ScrollTrigger.create({ trigger: p, start: 'top 55%', end: 'bottom 55%',
      onEnter: () => p.classList.add('on'), onLeaveBack: () => p.classList.remove('on'),
      onToggle: (st) => { if (st.isActive) pics.forEach((im, j) => im.classList.toggle('on', j === i)); } }));
    const side = document.querySelector('.trace-side');
    if (side && wide) ScrollTrigger.create({ trigger: side, start: 'top 14%', endTrigger: trace, end: 'bottom 72%', pin: true, pinSpacing: false });
  }
  // Projet page: the six architecture boxes light up one after the other and the salmon arrows draw between them; the five security lines arrive one by one
  const flow = document.querySelector('.flow');
  if (flow) {
    const parts = [...flow.children]; flow.classList.add('live');
    const upto = (n) => parts.forEach((el, i) => el.classList.toggle('on', i <= n));
    ScrollTrigger.create({ trigger: flow, start: 'top 85%', end: 'bottom 35%', onUpdate: (st) => upto(Math.floor(st.progress * (parts.length + 1)) - 1), onLeaveBack: () => upto(-1) });
  }
  const secu = document.querySelector('.stagger');
  if (secu) {
    secu.classList.add('live');
    [...secu.children].forEach((li, i) => ScrollTrigger.create({ trigger: secu, start: `top ${84 - i * 7}%`, onEnter: () => li.classList.add('in'), onLeaveBack: () => li.classList.remove('in') }));
  }
  addEventListener('load', () => ScrollTrigger.refresh());
}
