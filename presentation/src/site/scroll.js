// Scroll animations of the site: GSAP ScrollTrigger. Only called when the visitor has not asked for reduced motion
// (main.js shows everything at once in that case). Titles, texts and cards fade in and rise; the picture of the cell drifts slowly.
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';

export function mountScroll() {
  gsap.registerPlugin(ScrollTrigger);
  gsap.defaults({ ease: 'power2.out' });

  // the opening: eyebrow, title, text and buttons arrive one after the other
  const lead = document.querySelectorAll('.hero .copy > *');
  if (lead.length) gsap.from(lead, { autoAlpha: 0, y: 28, duration: 0.8, stagger: 0.12, delay: 0.1 });

  // every block marked .rv: it appears when it enters the screen, cards of a row one after the other
  ScrollTrigger.batch('.rv', {
    start: 'top 88%',
    once: true,
    onEnter: (batch) => gsap.fromTo(batch, { autoAlpha: 0, y: 32 }, {
      autoAlpha: 1, y: 0, duration: 0.7, stagger: 0.1, overwrite: true,
      onComplete: () => batch.forEach((el) => { el.classList.add('in'); gsap.set(el, { clearProps: 'opacity,visibility,transform' }); }),
    }),
  });

  // slight parallax on the image of the cell: the picture moves a little slower than the page
  document.querySelectorAll('.clip .render').forEach((img) => {
    gsap.fromTo(img, { yPercent: -4, scale: 1.1 }, {
      yPercent: 4, scale: 1.1, ease: 'none',
      scrollTrigger: { trigger: img.closest('.clip'), start: 'top bottom', end: 'bottom top', scrub: 0.6 },
    });
  });

  // the path of the piece: each picture is drawn open from the left, settles from a slight zoom, and keeps drifting while it is on screen
  const stops = [...document.querySelectorAll('.parcours .stop')];
  stops.forEach((stop) => {
    const img = stop.querySelector('figure img'); if (!img) return;
    gsap.fromTo(img, { clipPath: 'inset(0 100% 0 0)', scale: 1.08 }, {
      clipPath: 'inset(0 0% 0 0)', scale: 1, duration: 1.1, ease: 'power3.out', clearProps: 'clipPath',
      scrollTrigger: { trigger: stop, start: 'top 60%', once: true },
    });
    gsap.fromTo(img, { yPercent: 3 }, { yPercent: -3, ease: 'none', scrollTrigger: { trigger: stop, start: 'top bottom', end: 'bottom top', scrub: 0.6 } });
    const h = stop.querySelector('.stop-text h2');
    if (h) gsap.from(h, { x: -36, duration: 0.8, scrollTrigger: { trigger: stop, start: 'top 55%', once: true } });
  });

  // a small stepsNav on the side: six numbers, the current step lit
  const steps = stops.filter((el) => /^etape-\d$/.test(el.id));
  if (steps.length) {
    const stepsNav = document.createElement('nav'); stepsNav.className = 'steps-nav'; stepsNav.setAttribute('aria-label', 'Les six étapes');
    steps.forEach((el, i) => { const a = document.createElement('a'); a.href = '#' + el.id; a.textContent = String(i + 1); a.setAttribute('aria-label', 'Étape ' + (i + 1)); stepsNav.append(a); });
    document.body.append(stepsNav);
    const dots = [...stepsNav.children];
    steps.forEach((el, i) => ScrollTrigger.create({ trigger: el, start: 'top 55%', end: 'bottom 55%', onToggle: (st) => { if (st.isActive) dots.forEach((d, j) => d.classList.toggle('on', j === i)); } }));
    ScrollTrigger.create({ trigger: '.parcours', start: 'top 50%', end: 'bottom 50%', onToggle: (st) => stepsNav.classList.toggle('show', st.isActive) });
  }
}
