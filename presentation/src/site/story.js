// "Notre histoire": one problem at a time. Each step lights up when it reaches the middle of the screen, its answer arrives a moment later.
// Without this script (or with reduced motion) everything is simply visible.
export function mountStory(list) {
  const steps = [...list.querySelectorAll('article')];
  list.classList.add('live');
  const io = new IntersectionObserver((entries) => entries.forEach((e) => {
    e.target.classList.toggle('on', e.isIntersecting);
    if (e.isIntersecting) e.target.classList.add('seen');
  }), { rootMargin: '-38% 0px -38% 0px' });
  steps.forEach((s) => io.observe(s));
  return { dispose() { io.disconnect(); list.classList.remove('live'); } };
}
