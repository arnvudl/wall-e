// A1 — the hero appears: the dot hands fade in, the frame and the relay mark light up, then the title rises.
// Plain GSAP timeline; with reduced motion nothing moves and the page is shown at once.
import { gsap } from 'gsap';

export function heroIntro(root = document.querySelector('.hero.adam')) {
  if (!root || matchMedia('(prefers-reduced-motion: reduce)').matches) return null;
  gsap.ticker.lagSmoothing(0);                                  // a slow frame must not stretch the intro: it keeps its duration
  const art = root.querySelector('.adam-art');
  const frame = root.querySelectorAll('.hud i, .reticle');
  const copy = root.querySelectorAll('.rise');
  const all = [art, ...frame, ...copy].filter(Boolean);
  const tl = gsap.timeline({ defaults: { ease: 'power2.out' }, onComplete: () => gsap.set(all, { clearProps: 'all' }) });
  tl.from(art, { opacity: 0, duration: 1.6 }, 0)
    .from(frame, { opacity: 0, duration: 0.6, stagger: 0.12 }, 0.8)
    .from(copy, { opacity: 0, y: 24, duration: 0.8, stagger: 0.12 }, 0.6);
  return tl;
}
