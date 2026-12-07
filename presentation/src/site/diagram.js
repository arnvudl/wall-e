// One shared engine for every animated diagram of the site (the decision, the camera-to-table link, the 13 technical figures).
// A figure carries data-diagram; inside it, any element with data-at="<seconds>" is played by one looping GSAP timeline:
//   data-fx="pop" (appear, small to full)  "fade"  "draw" (a path with pathLength="1" draws itself)  "move" (data-to="dx,dy")
//   data-dur="<seconds>" (default 0.5). A <li data-at> in the same figure is lit when its time comes (the step list).
// Rules: one loop is at most 6 s (a test checks it), it pauses off screen and with its button, and with reduced motion
// nothing plays: the figure stays in its finished state.
import { gsap } from 'gsap';

export const MAX_LOOP = 6;
gsap.ticker.lagSmoothing(0);                                   // a slow frame (heavy 3D on the page) must not stretch a figure's loop

function build(fig) {
  const tl = gsap.timeline({ repeat: -1, repeatDelay: 1.2, defaults: { ease: 'power2.out' }, paused: true });
  const steps = [...fig.querySelectorAll('li[data-at]')];
  const mark = (li) => steps.forEach((s) => s.classList.toggle('on', s === li));
  tl.call(() => mark(null), null, 0);
  fig.querySelectorAll('[data-at]').forEach((el) => {
    const at = Number(el.dataset.at); const dur = Number(el.dataset.dur ?? 0.5); const fx = el.dataset.fx ?? 'fade';
    if (el.tagName === 'LI') { tl.call(() => mark(el), null, at); return; }
    if (fx === 'draw') tl.fromTo(el, { strokeDasharray: 1, strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: dur, ease: 'none' }, at);
    else if (fx === 'move') { const [dx, dy] = el.dataset.to.split(',').map(Number); tl.fromTo(el, { x: 0, y: 0 }, { x: dx, y: dy, duration: dur, ease: 'power2.inOut' }, at); }
    else if (fx === 'pop') tl.fromTo(el, { opacity: 0, scale: 0.55, transformOrigin: '50% 50%', svgOrigin: undefined }, { opacity: 1, scale: 1, duration: dur }, at);
    else tl.fromTo(el, { opacity: 0 }, { opacity: 1, duration: dur }, at);
  });
  return tl;
}

export function mountDiagrams(root = document) {
  const figs = [...root.querySelectorAll('[data-diagram]')];
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return [];
  return figs.map((fig) => {
    const tl = build(fig);
    let user = true; let seen = false;                                        // user wants it to play / figure is on screen
    const apply = () => (user && seen ? tl.play() : tl.pause());
    const btn = document.createElement('button'); btn.type = 'button'; btn.className = 'dg-ctl'; btn.textContent = 'Pause'; btn.setAttribute('aria-pressed', 'false');
    btn.addEventListener('click', () => { user = !user; btn.textContent = user ? 'Pause' : 'Lecture'; btn.setAttribute('aria-pressed', String(!user)); apply(); });
    fig.append(btn);
    new IntersectionObserver((e) => { seen = e[0].isIntersecting; apply(); }, { threshold: 0.3 }).observe(fig);
    return tl;
  });
}
