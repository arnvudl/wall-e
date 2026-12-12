// The things a visitor can play with on the technique pages. Each block carries data-lab="<name>".
// Without this script the steps and pictures stay in the page, one under the other.
import data from './lab-data.json';
import { familyOfHue, translate, queueRun, curveVerdict, nearest, gestureWords } from './lab-logic.js';

// what each block shows right now, for the 3D views that follow it
export const latest = {};
const tell = (name, detail) => { latest[name] = detail; };
const fr = (v, d = 0) => v.toLocaleString('fr-BE', { minimumFractionDigits: d, maximumFractionDigits: d });
const $ = (el, s) => el.querySelector(s);
const $$ = (el, s) => [...el.querySelectorAll(s)];
const make = (tag, attrs = {}, text) => {
  const el = document.createElement(tag);
  Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, v));
  if (text !== undefined) el.textContent = text;
  return el;
};
const press = (buttons, active) => buttons.forEach((b) => b.setAttribute('aria-pressed', String(b === active)));

// One step at a time, with its name on a button, "previous / next" (the page plays it by itself, see autoplay.js)
function steps(root) {
  const items = $$(root, '.lab-step');
  // a numbered track, like a production line: one stop per filter, the line fills up to the current one
  const names = make('ol', { class: 'lab-track', 'aria-label': 'Étapes' });
  names.style.setProperty('--n', items.length);
  const chips = items.map((s, i) => {
    const b = make('button', { type: 'button', 'aria-label': `${i + 1}. ${s.dataset.name}` });
    b.append(make('span', { class: 'lab-dot' }, String(i + 1)), make('span', { class: 'lab-name' }, s.dataset.name));
    b.addEventListener('click', () => show(i));
    const li = make('li');
    li.append(b);
    names.append(li);
    return b;
  });
  const bar = make('div', { class: 'lab-rail' });
  const prev = make('button', { type: 'button', class: 'lab-arrow', 'aria-label': 'Étape précédente' }, '←');
  const next = make('button', { type: 'button', class: 'lab-arrow', 'data-next': '', 'aria-label': 'Étape suivante' }, '→');
  bar.append(prev, names, next);
  let at = 0;
  const show = (i) => {
    at = (i + items.length) % items.length;
    items.forEach((s, k) => { s.hidden = k !== at; });
    press(chips, chips[at]);
    chips.forEach((b, k) => b.parentElement.classList.toggle('done', k < at));
    names.style.setProperty('--at', at);
    tell('step', { at });
  };
  prev.addEventListener('click', () => show(at - 1));
  next.addEventListener('click', () => show(at + 1));
  root.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowRight') show(at + 1); else if (e.key === 'ArrowLeft') show(at - 1);
  });
  root.prepend(bar);
  $$(root, 'img').forEach((img) => { img.loading = 'eager'; });
  show(0);
}

// Buttons [data-show="x"] choose which [data-on="x"] is visible
function choose(root) {
  const buttons = $$(root, '[data-show]');
  const show = (button) => {
    $$(root, '[data-on]').forEach((el) => { el.hidden = el.dataset.on !== button.dataset.show; });
    press(buttons, button);
  };
  buttons.forEach((b) => b.addEventListener('click', () => show(b)));
  show(buttons[0]);
}

function hue(root) {
  const input = $(root, 'input'), out = $(root, 'output'), mark = $(root, '.lab-hue-mark');
  const words = { orange: 'orange, donc on attend un cercle', jaune: 'jaune, donc on attend un hexagone', vert: 'vert, donc on attend une étoile', rouge: 'rouge, donc on attend un triangle', inconnue: 'aucune de nos couleurs : refusée' };
  const update = () => {
    const h = Number(input.value);
    out.textContent = `Teinte ${h} : ${words[familyOfHue(h)]}`;
    mark.style.left = `${(h / 179) * 100}%`;
    mark.style.background = `hsl(${h * 2} 85% 55%)`;
  };
  input.addEventListener('input', update);
  $$(root, '[data-hue]').forEach((b) => b.addEventListener('click', () => { input.value = b.dataset.hue; update(); }));
  update();
}

// A real pick and drop, picture by picture
function replay(root) {
  const input = $(root, 'input'), imgs = $$(root, 'img'), bars = $$(root, '.lab-motors li');
  const columns = bars.map((_, i) => data.replay.map((r) => r[i]));
  const { ticks, moments, grasp, release } = data.gesture;
  let shown = 0;
  const update = () => {
    const frame = Number(input.value), tick = ticks[frame], n = nearest(moments, tick) + 1;
    tell('replay', { frame });
    $(root, 'output').textContent = `${gestureWords(tick, grasp, release)} · photo ${n} sur ${moments.length}`;
    if (n === shown) return;
    shown = n;
    imgs.forEach((img) => { img.src = `./steps/geste-${img.dataset.view}-${n}.jpg`; });
    bars.forEach((li, i) => {
      const v = data.replay[n - 1][i], low = Math.min(...columns[i]), high = Math.max(...columns[i]);
      $(li, 'i').style.setProperty('--v', `${8 + 92 * ((v - low) / (high - low || 1))}%`);
      $(li, 'b').textContent = fr(v);
    });
  };
  input.addEventListener('input', update);
  data.replay.forEach((_, i) => ['dessus', 'paysage', 'pc'].forEach((v) => { new Image().src = `./steps/geste-${v}-${i + 1}.jpg`; }));
  update();
}

const path = (points, x, y) => points.map(([a, b]) => `${x(a).toFixed(1)},${y(b).toFixed(1)}`).join(' ');

// Training curves: drag the step, read both losses
function curve(root) {
  const [first] = data.train.runs;
  const loss = new Map(first.loss), test = new Map(first.eval);
  const x = (step) => 40 + (step / 7200) * 640, y = (v) => 240 - (Math.min(v, 0.6) / 0.6) * 220;
  const svg = $(root, 'svg');
  $(svg, '.learn').setAttribute('points', path(first.loss, x, y));
  $(svg, '.test').setAttribute('points', path(first.eval, x, y));
  const input = $(root, 'input'), cursor = $(svg, '.cursor'), dots = $$(svg, 'circle');
  const words = { apprend: 'Il apprend encore : les deux courbes descendent ou hésitent.', meilleur: 'Le meilleur moment : c’est ici que le modèle se débrouille le mieux sur des gestes jamais vus.', coeur: 'Il apprend par cœur : il récite de mieux en mieux, mais se débrouille moins bien sur du neuf.' };
  const update = () => {
    const step = Number(input.value);
    cursor.setAttribute('x1', x(step));
    cursor.setAttribute('x2', x(step));
    [loss, test].forEach((m, i) => { dots[i].setAttribute('cx', x(step)); dots[i].setAttribute('cy', y(m.get(step))); });
    $(root, '[data-out="step"]').textContent = fr(step);
    $(root, '[data-out="learn"]').textContent = fr(loss.get(step), 3);
    $(root, '[data-out="test"]').textContent = fr(test.get(step), 3);
    $(root, 'output').textContent = words[curveVerdict(first.eval, step)];
  };
  input.addEventListener('input', update);
  update();
}

// The seven saved models side by side, smallest bar = best
function models(root) {
  const buttons = $$(root, '[data-metric]'), list = $(root, 'ol');
  const short = (n) => n.replace('smolvla_formes_v2_cible', '').replace(/^_/, '').replace('reg', 'recette 2').replace('_step', ' · étape ').replace(/^step/, 'recette 1 · étape ') || 'recette 1 · fin';
  const show = (button) => {
    const key = button.dataset.metric, top = Math.max(...data.train.models.map((m) => m[key])), best = Math.min(...data.train.models.map((m) => m[key]));
    list.replaceChildren(...data.train.models.map((m) => {
      const li = make('li', m[key] === best ? { class: 'best' } : {});
      const bar = make('i');
      bar.style.setProperty('--v', `${(m[key] / top) * 100}%`);
      const label = m.name.endsWith('_reg') ? 'recette 2 · fin' : short(m.name);
      li.append(make('span', {}, m.name.endsWith('reg_step2000') ? `${label} (choisi)` : label), bar, make('b', {}, key === 'loss' ? fr(m[key], 3) : `${fr(m[key], 1)}°`));
      return li;
    }));
    press(buttons, button);
  };
  buttons.forEach((b) => b.addEventListener('click', () => show(b)));
  show(buttons[0]);
}

// From noise to a movement, in ten small steps
function flow(root) {
  const { action, noise } = data.flow;
  const all = [...action, ...noise], low = Math.min(...all), high = Math.max(...all);
  const x = (i) => 20 + i * (680 / 49), y = (v) => 220 - ((v - low) / (high - low)) * 200;
  const input = $(root, 'input'), line = $(root, '.now');
  $(root, '.goal').setAttribute('points', path(action.map((v, i) => [i, v]), x, y));
  const update = () => {
    const t = Number(input.value) / 10;
    tell('flow', { t });
    line.setAttribute('points', path(action.map((v, i) => [i, (1 - t) * noise[i] + t * v]), x, y));
    $(root, 'output').textContent = t === 0 ? 'Étape 0 : du hasard pur.' : t === 1 ? 'Étape 10 : un mouvement lisse.' : `Étape ${input.value} sur 10`;
  };
  input.addEventListener('input', update);
  update();
}

// Where the piece is -> the four angles, with the robot's own polynomial
function translator(root) {
  const { zone_m: [x0, x1, y0, y1] } = data.translator;
  const board = $(root, '.lab-board'), piece = $(root, '.lab-piece'), [ix, iy] = $$(root, 'input'), rows = $$(root, '.lab-motors li');
  const corners = [[x0, y0], [x0, y1], [x1, y0], [x1, y1], [(x0 + x1) / 2, (y0 + y1) / 2]].map((p) => translate(data.translator, ...p));
  const update = () => {
    const a = Number(ix.value) / 100, b = Number(iy.value) / 100;
    const x = x0 + a * (x1 - x0), y = y0 + b * (y1 - y0);
    piece.style.left = `${a * 100}%`;
    piece.style.top = `${(1 - b) * 100}%`;
    const angles = translate(data.translator, x, y);
    tell('translator', { x, y, angles });
    angles.forEach((v, i) => {
      const column = corners.map((c) => c[i]), low = Math.min(...column) - 5, high = Math.max(...column) + 5;
      $(rows[i], 'i').style.setProperty('--v', `${Math.max(4, Math.min(100, ((v - low) / (high - low)) * 100))}%`);
      $(rows[i], 'b').textContent = `${fr(v)}°`;
    });
  };
  const point = (e) => {
    const r = board.getBoundingClientRect();
    ix.value = Math.round(100 * Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)));
    iy.value = Math.round(100 * Math.min(1, Math.max(0, 1 - (e.clientY - r.top) / r.height)));
    update();
  };
  board.addEventListener('pointerdown', (e) => { board.setPointerCapture(e.pointerId); point(e); });
  board.addEventListener('pointermove', (e) => { if (e.buttons) point(e); });
  [ix, iy].forEach((i) => i.addEventListener('input', update));
  update();
}

// Does the arm have to wait for the model?
function queue(root) {
  const input = $(root, 'input'), x = (ms) => 20 + (ms / 3200) * 680;
  const rect = (name, from, to) => { const r = $(root, name); r.setAttribute('x', x(from)); r.setAttribute('width', Math.max(0, x(to) - x(from))); };
  const update = () => {
    const delay = Number(input.value), run = queueRun(delay), end = run.askAt + delay;
    const played = 50000 / 30;
    tell('queue', { delay });
    rect('.run', 0, played);
    rect('.calc', run.askAt, end);
    rect('.wait', played, played + run.wait);
    rect('.next', Math.max(end, run.askAt), Math.min(3200, Math.max(end, run.askAt) + played));
    $(root, '[data-out="delay"]').textContent = `${fr(delay)} ms`;
    $(root, 'output').textContent = run.wait
      ? `Le bras s’arrête ${fr(run.wait)} ms : il n’a plus d’ordres.`
      : 'Le bras ne s’arrête jamais : la réponse arrive avant la fin du paquet.';
  };
  input.addEventListener('input', update);
  update();
}

// Two real tries read side by side with the robot's rule
function grip(root) {
  const input = $(root, 'input'), cursors = $$(root, '.cursor'), outs = $$(root, 'figure output');
  const curves = $$(root, 'figure').map((f) => $$(f, 'polyline').map((p) => p.getAttribute('points').trim().split(/\s+/).map((s) => s.split(',').map(Number))));
  const value = (py) => ((190 - py) / 110) * 20;                      // 0 at y=190, 20 at y=80
  const update = () => {
    const i = Number(input.value);
    curves.forEach(([order, open], k) => {
      const [px, py] = open[Math.min(i, open.length - 1)];
      cursors[k].setAttribute('x1', px);
      cursors[k].setAttribute('x2', px);
      outs[k].textContent = `demandé ${fr(value(order[Math.min(i, order.length - 1)][1]))} · mesuré ${fr(value(py))}`;
    });
    $(root, '[data-out="time"]').textContent = `${fr(i / 30, 1)} s`;
  };
  input.addEventListener('input', update);
  update();
}

const LABS = { steps, choose, hue, replay, curve, models, flow, translator, queue, grip };

export function mountLabs(root = document) {
  $$(root, '[data-lab]').forEach((el) => { el.classList.add('on'); LABS[el.dataset.lab]?.(el); });
}
