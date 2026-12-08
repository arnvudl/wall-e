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
// "Notre histoire": the S timeline (drawn at once with reduced motion)
const story = document.querySelector('.story');
if (story) {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  import('./story.js').then(({ mountStory }) => mountStory(story, { reduced }));
}
if (document.querySelector('[data-diagram]')) import('./diagram.js').then(({ mountDiagrams }) => mountDiagrams());

// the Blender film of the cell, played by the scroll (src/site/film.js); the still picture stays as the fallback
const filmEl = document.querySelector('[data-film]');
if (filmEl) import('./film.js').then(({ mountFilm }) => mountFilm(filmEl)).catch((error) => console.error(error));

// scroll animations (GSAP ScrollTrigger), loaded once; with reduced motion nothing moves and everything is visible at once
if (matchMedia('(prefers-reduced-motion: reduce)').matches) document.querySelectorAll('.rv').forEach((el) => el.classList.add('in'));
else import('./scroll.js').then(({ mountScroll }) => mountScroll());

// current page in the menu
const here = location.pathname.split('/').pop() || 'index.html';
document.querySelectorAll('.nav a').forEach((a) => { if (a.getAttribute('href').replace('./', '') === here) a.setAttribute('aria-current', 'page'); });

// the floating menu steps aside when the visitor reads on, and comes back as soon as they scroll up
const bar = document.querySelector('.top');
if (bar) {
  let y = scrollY;
  addEventListener('scroll', () => {
    const d = scrollY - y; y = scrollY;
    if (scrollY < 120 || d < -4) bar.classList.remove('away'); else if (d > 4 && !bar.contains(document.activeElement)) bar.classList.add('away');
  }, { passive: true });
  bar.addEventListener('focusin', () => bar.classList.remove('away'));
}
