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
if (document.querySelector('[data-diagram]')) import('./diagram.js').then(({ mountDiagrams }) => mountDiagrams());

// reveal on scroll (250 ms), skipped with reduced motion
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
const reveal = new IntersectionObserver((entries) => entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add('in'); reveal.unobserve(e.target); } }), { threshold: 0.12 });
document.querySelectorAll('.rv').forEach((el) => (reduceMotion ? el.classList.add('in') : reveal.observe(el)));

// current page in the menu
const here = location.pathname.split('/').pop() || 'index.html';
document.querySelectorAll('.nav a').forEach((a) => { if (a.getAttribute('href').replace('./', '') === here) a.setAttribute('aria-current', 'page'); });

// narrow screens: crop the decision schema to the mat (labels stay readable); the step list below tells the rest
const small = matchMedia('(max-width: 560px)');
const crop = () => document.querySelectorAll('.schema svg').forEach((svg) => {
  svg.dataset.full ??= svg.getAttribute('viewBox');
  svg.setAttribute('viewBox', small.matches ? '30 60 580 290' : svg.dataset.full);
});
small.addEventListener('change', crop); crop();
