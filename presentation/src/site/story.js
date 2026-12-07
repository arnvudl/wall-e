// "Notre histoire": a thin S line that draws itself as the visitor scrolls (GSAP ScrollTrigger). The six problems sit along it, left then right.
// A step appears a little before the tip reaches it, its answer ("Notre réponse") when the tip arrives. With reduced motion the whole S is drawn and everything is shown.
// Without this script the steps are a plain grid.
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { nodesFor, snakePath, lengthAtY } from './story-path.js';

gsap.registerPlugin(ScrollTrigger);
const NS = 'http://www.w3.org/2000/svg';
const el = (name, cls) => { const e = document.createElementNS(NS, name); if (cls) e.setAttribute('class', cls); return e; };

export function mountStory(list, { reduced = false } = {}) {
  const steps = [...list.querySelectorAll('article')];
  list.classList.add('live');
  const svg = el('svg'); svg.setAttribute('aria-hidden', 'true');
  const track = el('path', 'track'); const route = el('path', 'route');
  const dots = steps.map(() => el('circle', 'dot')); dots.forEach((d) => d.setAttribute('r', '6'));
  svg.append(track, route, ...dots); list.prepend(svg);
  let total = 0; let nodes = []; let nodeLen = []; let H = 0;
  const state = { len: 0 };

  function layout() {
    const W = list.clientWidth; H = list.clientHeight;
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    // y of each title: offsets are layout positions, not affected by the slide-in transform
    nodes = nodesFor(W, steps.map((s) => { const h = s.querySelector('h3'); return s.offsetTop + h.offsetTop + h.offsetHeight / 2; }));
    const d = snakePath(nodes); track.setAttribute('d', d); route.setAttribute('d', d);
    total = route.getTotalLength(); route.style.strokeDasharray = String(total);
    nodeLen = nodes.map(([, y]) => lengthAtY((l) => route.getPointAtLength(l), total, y));
    nodes.forEach(([x, y], i) => { dots[i].setAttribute('cx', String(x)); dots[i].setAttribute('cy', String(y)); });
  }
  function render() {
    route.style.strokeDashoffset = String(total - state.len);
    steps.forEach((s, i) => {
      const seen = reduced || state.len >= nodeLen[i] - innerHeight * 0.22; const done = reduced || state.len >= nodeLen[i] - 6;
      s.classList.toggle('seen', seen); s.classList.toggle('done', done); dots[i].classList.toggle('on', done);
    });
  }
  // the tip of the line stays on a horizontal line at 60 % of the screen height: it is where the visitor is looking
  const target = () => { const y = innerHeight * 0.6 - list.getBoundingClientRect().top; return y <= 0 ? 0 : y >= nodes[nodes.length - 1][1] ? total : lengthAtY((l) => route.getPointAtLength(l), total, y); };

  layout();
  const onResize = () => { layout(); state.len = reduced ? total : target(); render(); };
  addEventListener('resize', onResize);
  if (reduced) { state.len = total; render(); return { dispose() { removeEventListener('resize', onResize); } }; }

  let frozen = false;
  const to = gsap.quickTo(state, 'len', { duration: 0.35, ease: 'power2.out', onUpdate: render });
  const trigger = ScrollTrigger.create({ trigger: list, start: 'top bottom', end: 'bottom top', onUpdate: () => { if (!frozen) to(target()); }, onRefresh: () => { layout(); if (!frozen) { state.len = target(); render(); } } });
  state.len = target(); render();
  window.__story = { full() { frozen = true; gsap.killTweensOf(state); state.len = total; render(); } };               // for captures: the whole S at once
  // for captures: ?story=0.5 puts the tip at that share of the S (nothing else changes)
  const q = new URLSearchParams(location.search).get('story');
  if (q !== null) { const y = Number(q) * H; document.documentElement.style.scrollBehavior = 'auto'; scrollTo(0, scrollY + list.getBoundingClientRect().top + y - innerHeight * 0.6); state.len = target(); render(); }
  return { dispose() { trigger.kill(); removeEventListener('resize', onResize); list.classList.remove('live'); svg.remove(); } };
}
