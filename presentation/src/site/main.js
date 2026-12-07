// Site entry. Each module loads only on the pages that need it.
document.documentElement.dataset.theme = 'dark';                         // black only: no light version
const theme = () => 'dark';

const adam = document.querySelector('[data-adam]');
if (adam) import('./adam.js').then(({ mountAdam }) => mountAdam(adam));

const stageEls = [...document.querySelectorAll('[data-stage]')];
const replayEls = [...document.querySelectorAll('[data-replay]')];
if (stageEls.length) import('./player.js').then(({ mountStage }) => stageEls.forEach((el) => mountStage(el, theme)));
// The replay is heavy (own WebGL context and model): build it only when the visitor is about to reach it.
if (replayEls.length) {
  const near = new IntersectionObserver((entries) => entries.forEach((e) => {
    if (!e.isIntersecting) return;
    near.unobserve(e.target);
    import('./replay.js').then(({ mountReplay }) => mountReplay(e.target, theme));
  }), { rootMargin: '900px 0px' });
  replayEls.forEach((el) => near.observe(el));
}
// The 3D hero (SO-101) is heavy: its code and its models load only on the home page, when the visitor is about to reach it.
const robot = document.querySelector('[data-robot]');
if (robot) {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const build = () => import('./hero3d.js').then(({ mountHero }) => mountHero(robot, { reduced })).catch((error) => { console.error(error); robot.classList.add('no-webgl'); });
  const near = new IntersectionObserver((entries) => { if (!entries.some((e) => e.isIntersecting)) return; near.disconnect(); build(); }, { rootMargin: '1400px 0px' });
  near.observe(robot);
}
if (document.querySelector('[data-diagram]')) import('./diagram.js').then(({ mountDiagrams }) => mountDiagrams());

// scroll animations (GSAP ScrollTrigger), loaded once; with reduced motion nothing moves and everything is visible at once
if (matchMedia('(prefers-reduced-motion: reduce)').matches) document.querySelectorAll('.rv').forEach((el) => el.classList.add('in'));
else import('./scroll.js').then(({ mountScroll }) => mountScroll());

// current page in the menu
const here = location.pathname.split('/').pop() || 'index.html';
document.querySelectorAll('.nav a').forEach((a) => { if (a.getAttribute('href').replace('./', '') === here) a.setAttribute('aria-current', 'page'); });
