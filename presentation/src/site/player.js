// The page player: calls createPresentation(...).render(t) from one animation loop. Remotion will call it frame by frame instead.
import { gsap } from 'gsap';
import { createPresentation, WebGLUnavailable } from '../scene/create.js';
import { CHAPTERS, CYCLE } from '../scene/timeline.js';

// Close-up views for checking the models: projet.html?vue=so101 (not linked from the pages).
const VIEWS = { so101: { target: [0, 1.0, 1.2], pos: [6.5, 5.0, 9.5] }, romo: { target: [4.4, 1.2, 3.6], pos: [8.2, 4.6, 8.4] } };
const reduced = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

export function mountStage(root, getTheme) {
  const canvas = root.querySelector('canvas');
  const title = root.querySelector('[data-caption-title]');
  const text = root.querySelector('[data-caption-text]');
  const playBtn = root.querySelector('[data-play]');
  const chapterBtns = [...root.querySelectorAll('[data-chapter]')];

  let scene;
  try {
    scene = createPresentation(canvas, { theme: getTheme(), view: VIEWS[new URLSearchParams(location.search).get('vue')], pixelRatio: window.devicePixelRatio, width: canvas.clientWidth || 800, height: canvas.clientHeight || 450 });
  } catch (error) {
    if (!(error instanceof WebGLUnavailable)) throw error;
    root.classList.add('no-webgl');
    return { setTheme() {}, dispose() {} };
  }

  const wide = window.matchMedia('(min-width: 901px)');
  const applyShift = () => scene.setShift(wide.matches ? Number(root.dataset.shift || 0) : 0);
  applyShift();
  wide.addEventListener('change', applyShift);

  let t = reduced() ? 4.6 : 0;
  let playing = !reduced();
  let last = 0;
  let visible = true;
  let raf = 0;
  let chapterId = '';

  const show = (state) => {
    if (state.chapter.id !== chapterId) {
      chapterId = state.chapter.id;
      if (title) title.textContent = state.chapter.title;
      if (text) text.textContent = state.chapter.text;
      chapterBtns.forEach((b) => b.setAttribute('aria-current', b.dataset.chapter === chapterId ? 'true' : 'false'));
    }
  };
  const draw = () => show(scene.render(t));
  const tick = (now) => {
    raf = 0;
    if (playing && visible && !document.hidden) {
      if (last) t += Math.min(0.1, (now - last) / 1000);
      last = now;
      draw();
      raf = requestAnimationFrame(tick);
    }
  };
  const wake = () => { last = 0; if (!raf && playing && visible && !document.hidden) raf = requestAnimationFrame(tick); };
  const setPlaying = (on) => {
    playing = on;
    if (playBtn) { playBtn.textContent = on ? 'Pause' : 'Lecture'; playBtn.setAttribute('aria-pressed', String(!on)); }
    if (on) wake(); else draw();
  };

  playBtn?.addEventListener('click', () => setPlaying(!playing));
  chapterBtns.forEach((b) => b.addEventListener('click', () => {
    const c = CHAPTERS.find((x) => x.id === b.dataset.chapter);
    t = Math.floor(t / CYCLE) * CYCLE + c.from + 0.05;
    last = 0;
    draw();
    wake();
  }));
  new ResizeObserver(() => scene.resize(canvas.clientWidth, canvas.clientHeight)).observe(canvas);
  new IntersectionObserver((entries) => { visible = entries[0].isIntersecting; wake(); }).observe(root);
  document.addEventListener('visibilitychange', wake);
  setPlaying(playing);
  draw();
  // hero view switcher: the camera glides from where it is to the chosen view; "ensemble" gives it back to the director
  const viewBtns = [...(root.closest('section')||document).querySelectorAll('[data-view]')];
  if (viewBtns.length) {
    const cur = { pos: [0, 0, 0], target: [0, 0, 0] };
    let tween = null;
    viewBtns.forEach((b) => b.addEventListener('click', () => {
      const name = b.dataset.view; const goal = VIEWS[name];
      viewBtns.forEach((o) => o.setAttribute('aria-pressed', String(o === b)));
      if (tween) tween.kill();
      if (!goal) { scene.setView(null); draw(); return; }
      const from = scene.cameraNow(); cur.pos = [...from.pos]; cur.target = [...from.target];
      scene.setView(cur);
      const k = { u: 0 };
      tween = gsap.to(k, { u: 1, duration: reduced() ? 0 : 1.4, ease: 'power3.inOut', onUpdate: () => {
        cur.pos = from.pos.map((v, i) => v + (goal.pos[i] - v) * k.u); cur.target = from.target.map((v, i) => v + (goal.target[i] - v) * k.u); scene.setView(cur);
      } });
    }));
  }
  return { setTheme(name) { scene.setTheme(name); }, dispose() { cancelAnimationFrame(raf); scene.dispose(); } };
}
