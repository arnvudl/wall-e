// Gate 1 (ADR-007): the stylesheet is written once, on the variables of tokens.css, and stays readable.
import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
const read = (f) => readFileSync(new URL(`../${f}`, import.meta.url), 'utf8');
const css = read('src/site/site.css');
const tokens = read('src/site/tokens.css');

const token = (name) => new RegExp(String.raw`--${name}:\s*(#[0-9a-fA-F]{6})`).exec(tokens)[1];
const lum = (hex) => {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
};
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };

describe('style', () => {
  it('site.css writes no colour of its own and no !important', () => {
    expect(css).not.toMatch(/#[0-9a-fA-F]{3,8}/);
    expect(css).not.toContain('!important');
  });
  it('text colours reach 4.5:1 on both surfaces', () => {
    for (const t of ['text', 'text-2', 'text-3', 'signal']) for (const s of ['ink-0', 'ink-1']) expect(ratio(token(t), token(s)), `${t} on ${s}`).toBeGreaterThanOrEqual(4.5);
  });
  it('the menu floats: fixed, detached from the top, narrower than the page, no side rail', () => {
    const top = /\.top\s*\{[^}]*\}/.exec(css)[0];
    expect(top).toContain('position: fixed');
    expect(top).toMatch(/top:\s*var\(--s-4\)/);
    expect(top).toMatch(/width:\s*min\(/);
    expect(css).not.toContain('.rail');
  });
  it('red stays reserved: no rule of the stylesheet uses it (only the chosen or rejected piece will, in the Blender schema)', () => {
    expect(css).not.toContain('var(--signal)');
  });
  it('salmon is an official second colour and reads on both surfaces', () => {
    for (const s of ['ink-0', 'ink-1']) expect(ratio(token('salmon'), token(s)), `salmon on ${s}`).toBeGreaterThanOrEqual(4.5);
  });
  it('targets computer screens only (16:9, 21:9): no phone breakpoint', () => {
    for (const [, px] of css.matchAll(/max-width:\s*(\d+)px/g)) expect(Number(px), 'breakpoint').toBeGreaterThanOrEqual(1000);
  });
  it('animations stay between 150 and 250 ms', () => {
    expect(tokens).toMatch(/--dur-1:\s*150ms/);
    expect(tokens).toMatch(/--dur-2:\s*250ms/);
  });
});

describe('scroll animations', () => {
  const main = read('src/site/main.js');
  const scroll = read('src/site/scroll.js');
  it('use GSAP ScrollTrigger and are skipped with prefers-reduced-motion', () => {
    expect(scroll).toContain("gsap/ScrollTrigger");
    expect(main).toMatch(/prefers-reduced-motion: reduce[\s\S]*scroll\.js/);
    expect(css).toMatch(/prefers-reduced-motion: reduce[\s\S]*\.rv \{ opacity: 1/);
  });
  it('the home page has no text repeated three times: "Nous sommes deux étudiants"', () => {
    const n = ['index.html', 'projet.html', 'equipe.html'].reduce((k, f) => k + (read(f).match(/Nous sommes deux étudiants/g) ?? []).length, 0);
    expect(n).toBeLessThanOrEqual(1);
  });
  it('the page width and the text size follow the screen', () => {
    expect(tokens).toMatch(/--page:\s*clamp\(/);
    expect(css).toMatch(/html \{ font-size: clamp\(/);
  });
});
