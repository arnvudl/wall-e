// At the exam nobody touches the page: each demonstration starts when it comes on screen and loops.
// A click inside a block hands it to the visitor; the space bar or the corner button stops and restarts everything.
import { sweep, wander } from './lab-logic.js';

const SLIDERS = {                                   // ms from one end to the other, then ms held at the end
  hue: [9000, 1200], replay: [8800, 1800], curve: [9000, 3000], flow: [5000, 2500], queue: [9000, 2000], grip: [8000, 2000],
};
const CLICKS = { steps: 2600, choose: 4200, models: 4000 };
const REVEAL = 2800;

function driver(el) {
  const kind = el.dataset.lab;
  const fire = (input, value) => {
    if (Number(input.value) === value) return;
    input.value = value;
    input.dispatchEvent(new Event('input'));
  };
  if (SLIDERS[kind]) {
    const input = el.querySelector('input'), [period, hold] = SLIDERS[kind];
    const range = { min: Number(input.min), max: Number(input.max), step: Number(input.step) || 1, period, hold };
    return (ms) => fire(input, sweep(ms, range));
  }
  if (kind === 'translator') {
    const [x, y] = el.querySelectorAll('input');
    return (ms) => wander(ms).forEach((v, i) => fire(i ? y : x, v));
  }
  if (CLICKS[kind]) {
    let done = 0;
    return (ms) => {
      const turn = Math.floor(ms / CLICKS[kind]);
      if (turn === done) return;
      done = turn;
      if (!turn) return;
      if (kind === 'steps') { el.querySelector('[data-next]').click(); return; }
      const buttons = [...el.querySelectorAll(kind === 'models' ? '[data-metric]' : '[data-show]')];
      buttons[(buttons.findIndex((b) => b.getAttribute('aria-pressed') === 'true') + 1) % buttons.length].click();
    };
  }
  if (el.classList.contains('lab-reveal')) {
    const cards = [...el.querySelectorAll('details')];
    return (ms) => cards.slice(0, Math.floor(ms / (REVEAL / 2) + 1) / 2).forEach((d) => { d.open = true; });
  }
  return null;
}

export function mountAutoplay(root = document) {
  const html = document.documentElement;
  const blocks = [...root.querySelectorAll('[data-lab], .lab-reveal')]
    .map((el) => ({ el, run: driver(el), ms: 0, seen: false, held: false }))
    .filter((b) => b.run && !b.el.hasAttribute('data-still'));   // data-still: the reader clicks through it alone
  if (!blocks.length) return;

  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'lab-play';
  button.title = 'Barre d’espace';
  const set = (on) => {
    html.dataset.motion = on ? 'on' : 'off';
    button.textContent = on ? '❚❚ Pause' : '▶ Animer la page';
    if (on) blocks.forEach((b) => { b.held = false; });
  };
  const toggle = () => set(html.dataset.motion === 'off');
  button.addEventListener('click', toggle);
  document.body.append(button);
  set(!matchMedia('(prefers-reduced-motion: reduce)').matches);
  addEventListener('keydown', (e) => {
    if (e.code !== 'Space' || e.repeat || e.target.closest?.('input, button, summary, a, textarea, select')) return;
    e.preventDefault();
    toggle();
  });

  const watch = new IntersectionObserver((entries) => entries.forEach((e) => {
    const block = blocks.find((b) => b.el === e.target);
    block.seen = e.intersectionRatio >= 0.4 || e.intersectionRect.height >= innerHeight * 0.5;
    if (!e.isIntersecting) { block.ms = 0; block.held = false; }       // it starts again from the beginning next time
  }), { threshold: [0, 0.2, 0.4, 0.6] });
  blocks.forEach((block) => {
    watch.observe(block.el);
    const hold = () => { block.held = true; };
    block.el.addEventListener('pointerdown', hold);
    block.el.addEventListener('keydown', (e) => { if (e.code !== 'Space' && e.code !== 'Tab') hold(); });
  });

  let last = performance.now();
  setInterval(() => {
    const now = performance.now(), dt = Math.min(200, now - last);
    last = now;
    if (html.dataset.motion === 'off' || document.hidden) return;
    blocks.forEach((b) => {
      if (!b.seen || b.held) return;
      b.ms += dt;
      b.run(b.ms);
    });
  }, 66);
}
