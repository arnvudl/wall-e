// Scroll replay: the page scroll plays one loop of the cell, in slow motion on the grasp, with camera shots like a sports replay.
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { createPresentation, WebGLUnavailable } from '../scene/create.js';
import { replaySpeed, replayTime } from '../scene/director.js';
import { CYCLE } from '../scene/timeline.js';

gsap.registerPlugin(ScrollTrigger);
const PERF = new URLSearchParams(location.search).has('perf');          // ?perf=1 : records the render time of each frame in window.__replayPerf

export function mountReplay(section, getTheme) {
  const canvas = section.querySelector('canvas');
  const q = (s) => section.querySelector(s);
  const [shotEl, textEl, tcEl, speedEl, slowEl, barEl] = [q('[data-shot]'), q('[data-shot-text]'), q('[data-tc]'), q('[data-speed]'), q('[data-slow]'), q('.bar i')];
  let scene;
  try {
    scene = createPresentation(canvas, { theme: getTheme(), camera: 'cinematic', pixelRatio: window.devicePixelRatio, width: canvas.clientWidth || 800, height: canvas.clientHeight || 450 });
  } catch (error) {
    if (!(error instanceof WebGLUnavailable)) throw error;
    section.classList.add('no-webgl');
    return { setTheme() {}, dispose() {} };
  }
  let slowFrames = 0;
  let quality = 'high';
  // Adaptive quality: 8 slow frames in a row (CPU time of one render above 20 ms) -> drop shadows and extra pixels, once.
  const watch = (ms) => { slowFrames = ms > 20 ? slowFrames + 1 : 0; if (slowFrames >= 8 && quality === 'high') { quality = 'low'; scene.setQuality('low'); } };
  let progress = 0;
  let shown = -1;
  let raf = 0;
  let visible = false;
  let chapter = '';
  const draw = () => {
    raf = 0;
    if (!visible || Math.abs(progress - shown) < 1e-5) return;
    shown = progress;
    const t = replayTime(progress);
    const t0 = performance.now();
    const state = scene.render(t);
    watch(performance.now() - t0);
    if (PERF) { const gl = canvas.getContext('webgl2') ?? canvas.getContext('webgl'); gl?.finish(); (window.__replayPerf ??= []).push(Number((performance.now() - t0).toFixed(2))); window.__replayStats = scene.stats(); }
    const speed = replaySpeed(progress);
    barEl?.style.setProperty('--rp', progress.toFixed(4));          // only the bar restyles, not the whole section
    if (tcEl) tcEl.textContent = `${t.toFixed(1).padStart(4, '0')} s / ${CYCLE} s`;
    if (speedEl) speedEl.textContent = speed < 0.7 ? `ralenti ×${speed.toFixed(2).replace('.', ',')}` : speed > 1.4 ? `accéléré ×${speed.toFixed(1).replace('.', ',')}` : 'vitesse réelle';
    slowEl?.classList.toggle('on', speed < 0.7);
    if (state.chapter.id !== chapter) {
      chapter = state.chapter.id;
      if (shotEl) shotEl.textContent = state.chapter.title;
      if (textEl) textEl.textContent = state.chapter.text;
    }
  };
  const onScroll = () => { if (!raf) raf = requestAnimationFrame(draw); };
  // ScrollTrigger measures the section once (and on resize) instead of reading the layout at every scroll event.
  const trigger = ScrollTrigger.create({
    trigger: section, start: 'top top', end: 'bottom bottom-=64', invalidateOnRefresh: true,
    onUpdate: (self) => { progress = self.progress; onScroll(); },
    onToggle: (self) => { visible = self.isActive; if (visible) { progress = self.progress; onScroll(); } },
  });
  new IntersectionObserver((e) => { visible = e[0].isIntersecting; if (visible) { progress = trigger.progress; onScroll(); } }, { rootMargin: '10% 0px' }).observe(section);
  new ResizeObserver(() => { scene.resize(canvas.clientWidth, canvas.clientHeight); shown = -1; onScroll(); }).observe(canvas);
  progress = trigger.progress;
  visible = true; draw(); visible = false;
  return { setTheme(name) { scene.setTheme(name); shown = -1; onScroll(); }, dispose() { trigger.kill(); scene.dispose(); } };
}
