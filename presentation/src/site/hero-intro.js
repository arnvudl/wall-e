// A1 — the hero appears: the cell comes out of the dark, the four marks light up one by one, then the title rises.
// Plain GSAP timeline; with reduced motion nothing moves and the page is shown at once.
import { gsap } from 'gsap';

export function heroIntro(root = document.querySelector('.hero')) {
  if (!root || matchMedia('(prefers-reduced-motion: reduce)').matches) return null;
  gsap.ticker.lagSmoothing(0);                                  // a slow frame must not stretch the intro: it keeps its duration
  const stage = root.querySelector('.stage');
  const marks = root.querySelectorAll('.marks i');
  const copy = root.querySelectorAll('.rise');
  const tl = gsap.timeline({ defaults: { ease: 'power2.out' }, onComplete: () => gsap.set([stage, ...marks, ...copy], { clearProps: 'all' }) });
  tl.from(stage, { opacity: 0, filter: 'brightness(0)', scale: 1.05, duration: 1.7 }, 0)
    .from(marks, { opacity: 0, y: 8, duration: 0.5, stagger: 0.18 }, 0.9)
    .from(copy, { opacity: 0, y: 28, duration: 0.8, stagger: 0.12 }, 1.3);
  return tl;
}
