// @vitest-environment node
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { STEPS, alphaAt, frameAt, layout, loadOrder, nearest } from '../src/site/steps-film.js';

const hero = readFileSync('src/site/hero3d.js', 'utf8');
const dir = 'public/cell/steps';

describe('film of the six steps: the pictures', () => {
  it('has every picture, 16:9, and weighs at most 10 MB in all', () => {
    const files = Array.from({ length: STEPS.frames }, (_, i) => `${dir}/s-${String(i).padStart(3, '0')}.webp`);
    for (const f of files) expect(existsSync(f), f).toBe(true);
    const total = files.reduce((s, f) => s + statSync(f).size, 0);
    expect(total).toBeLessThanOrEqual(10_000_000); expect(total).toBeGreaterThan(1_000_000);
    expect(STEPS.width / STEPS.height).toBeCloseTo(16 / 9, 3);
    expect(readdirSync(dir).filter((f) => f.endsWith('.webp')).length).toBe(STEPS.frames);
    const b = readFileSync(files[0]); expect(b.subarray(0, 4).toString()).toBe('RIFF'); expect(b.subarray(8, 12).toString()).toBe('WEBP');
  });
  it('the film of "Notre cellule" is gone', () => {
    expect(existsSync('public/cell/film')).toBe(false);
    expect(readFileSync('index.html', 'utf8')).not.toContain('data-film');
  });
});

describe('film of the six steps: the playing', () => {
  it('loads first, last and every 16th picture first, each once', () => {
    const o = loadOrder(180); expect(o.slice(0, 2)).toEqual([0, 179]); expect(new Set(o).size).toBe(180); expect(o.length).toBe(180);
    expect(o.slice(2, 12).every((i) => i % 16 === 0)).toBe(true);
  });
  it('picks the nearest loaded picture', () => {
    const have = new Array(10).fill(null); have[2] = 1; have[7] = 1;
    expect(nearest(have, 2)).toBe(2); expect(nearest(have, 4)).toBe(2); expect(nearest(have, 6)).toBe(7); expect(nearest(new Array(5).fill(null), 1)).toBe(-1);
  });
  it('maps the scroll to the pictures', () => {
    expect(frameAt(STEPS.from)).toEqual({ i: 0, k: 0 }); expect(frameAt(0)).toEqual({ i: 0, k: 0 });
    const e = frameAt(STEPS.to); expect(e.i).toBe(STEPS.frames - 2); expect(e.k).toBeCloseTo(1, 6);
    const m = frameAt((STEPS.from + STEPS.to) / 2); expect(m.i + m.k).toBeCloseTo((STEPS.frames - 1) / 2, 6);
  });
  it('fades in after the cursor opening and out before the head is taken apart', () => {
    expect(alphaAt(0.02)).toBe(0); expect(alphaAt(0.4)).toBe(1); expect(alphaAt(0.9)).toBe(0);
    expect(alphaAt(0.057)).toBeGreaterThan(0); expect(alphaAt(0.057)).toBeLessThan(1); expect(alphaAt(0.78)).toBeGreaterThan(0); expect(alphaAt(0.78)).toBeLessThan(1);
  });
  it('fits the picture in the stage, centred', () => {
    const r = layout(1440, 900); expect(r.w).toBe(1440); expect(r.h).toBeCloseTo(810, 6); expect(r.y).toBeCloseTo(45, 6);
    const w = layout(2560, 1080); expect(w.h).toBe(1080); expect(w.w).toBeCloseTo(1920, 6); expect(w.x).toBeCloseTo(320, 6);
  });
});

describe('film of the six steps: hero3d', () => {
  it('uses the film, with the full Three.js scene as the fallback', () => {
    expect(hero).toContain("from './steps-film.js'"); expect(hero).toContain('createStepsFilm(stage, canvas)');
    const f = readFileSync('src/site/steps-film.js', 'utf8');
    expect(f).toContain('prefers-reduced-motion'); expect(f).toContain('saveData'); expect(f).toContain('2g'); expect(f).toContain('ready: 10000');
    expect(f).toContain('Rendu Blender Cycles');
  });
  it('keeps the Cycles tag at least 1.25 rem from the right edge', () => {
    const m = /\.film-tag \{[^}]*right: ([\d.]+)rem/.exec(readFileSync('src/site/site.css', 'utf8')); expect(Number(m[1])).toBeGreaterThanOrEqual(1.25);
  });
});
