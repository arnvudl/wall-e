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
    if (img.closest('[data-film]')) return;                                    // the film of the cell has its own scroll (film.js)
    gsap.fromTo(img, { yPercent: -4, scale: 1.1 }, {
      yPercent: 4, scale: 1.1, ease: 'none',
      scrollTrigger: { trigger: img.closest('.clip'), start: 'top bottom', end: 'bottom top', scrub: 0.6 },
    });
  });
}
