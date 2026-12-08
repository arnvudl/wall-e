// @vitest-environment node
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { describe, expect, it, vi } from 'vitest';
import { STEPS, createBitmapCache, frameAt, layout, loadOrder, nearest, positions, windowAround } from '../src/site/steps-film.js';

const hero = readFileSync('src/site/hero3d.js', 'utf8');
const dir = 'public/cell/steps';

describe('film of the section: the pictures', () => {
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

describe('film of the section: the playing', () => {
  it('loads first, last and every 16th picture first, each once', () => {
    const n = STEPS.frames; const o = loadOrder(n); expect(o.slice(0, 2)).toEqual([0, n - 1]); expect(new Set(o).size).toBe(n); expect(o.length).toBe(n);
    expect(o.slice(2, 2 + Math.ceil(n / 16) - 1).every((i) => i % 16 === 0)).toBe(true);
  });
  it('picks the nearest loaded picture', () => {
    const have = new Array(10).fill(null); have[2] = 1; have[7] = 1;
    expect(nearest(have, 2)).toBe(2); expect(nearest(have, 4)).toBe(2); expect(nearest(have, 6)).toBe(7); expect(nearest(new Array(5).fill(null), 1)).toBe(-1);
  });
  it('covers the whole section, from 0 to 1, with no hole', () => {
    expect(STEPS.segs.reduce((s, g) => s + g.n, 0)).toBe(STEPS.frames); expect(positions.length).toBe(STEPS.frames);
    expect(positions[0]).toBe(0); expect(positions[positions.length - 1]).toBeCloseTo(1, 9);
    for (let i = 1; i < positions.length; i += 1) { expect(positions[i]).toBeGreaterThan(positions[i - 1]); expect(positions[i] - positions[i - 1]).toBeLessThan(0.0065); }   // at most 0.65 % of the scroll between two pictures
    expect(positions[8]).toBeCloseTo(0.05, 9); expect(positions[187]).toBeCloseTo(0.8, 9);
  });
  it('maps the scroll to the pictures', () => {
    expect(frameAt(0)).toEqual({ i: 0, k: 0 }); expect(frameAt(-1)).toEqual({ i: 0, k: 0 });
    const e = frameAt(1); expect(e.i).toBe(STEPS.frames - 2); expect(e.k).toBeCloseTo(1, 6);
    expect(frameAt(0.05)).toEqual({ i: 8, k: 0 }); const m = frameAt(0.5); expect(positions[m.i]).toBeLessThanOrEqual(0.5); expect(positions[m.i + 1]).toBeGreaterThan(0.5);
    let last = -1; for (let p = 0; p <= 1; p += 0.001) { const f = frameAt(p); const x = f.i + f.k; expect(x).toBeGreaterThanOrEqual(last); last = x; }
  });
  it('fits the picture in the stage, centred', () => {
    const r = layout(1440, 900); expect(r.w).toBe(1440); expect(r.h).toBeCloseTo(810, 6); expect(r.y).toBeCloseTo(45, 6);
    const w = layout(2560, 1080); expect(w.h).toBe(1080); expect(w.w).toBeCloseTo(1920, 6); expect(w.x).toBeCloseTo(320, 6);
  });
});

describe('film of the section: the bitmap cache', () => {
  const make = (count = 100, extra = {}) => {
    const closed = []; const made = []; const blobs = new Array(count).fill(null).map((_, i) => ({ i }));
    const decode = vi.fn((blob, thumb) => { const bm = { i: blob.i, thumb, close: vi.fn(() => closed.push(`${blob.i}${thumb ? 't' : 'f'}`)) }; made.push(bm); return Promise.resolve(bm); });
    const cache = createBitmapCache({ count, blobOf: (i) => blobs[i], decode, ...extra });
    return { cache, closed, made, decode, blobs };
  };
  const settle = async () => { for (let k = 0; k < 40; k += 1) await Promise.resolve(); await new Promise((r) => setTimeout(r, 0)); };
  it('orders the window around the picture, the direction of the scroll first', () => {
    const w = windowAround(50, 1, 100, 4, 8); expect(w[0]).toBe(50); expect(w.slice(1, 5)).toEqual([51, 49, 52, 48]); expect(Math.max(...w)).toBe(58); expect(Math.min(...w)).toBe(46);
    const b = windowAround(50, -1, 100, 4, 8); expect(b.slice(1, 3)).toEqual([49, 51]); expect(Math.min(...b)).toBe(42); expect(Math.max(...b)).toBe(54);
    const e = windowAround(0, -1, 100, 4, 8); expect(e.every((i) => i >= 0 && i < 100)).toBe(true); expect(new Set(windowAround(99, 1, 100)).size).toBe(windowAround(99, 1, 100).length);
  });
  it('decodes the window in the direction of the scroll and closes what leaves it', async () => {
    const { cache, closed } = make(100, { back: 3, ahead: 6, every: 50 }); cache.want(10, 1); await settle();
    expect(cache.best(10)).toMatchObject({ index: 10, exact: true }); expect(cache.has(16)).toBe(true); expect(cache.has(7)).toBe(true); expect(cache.has(17)).toBe(false); expect(cache.has(6)).toBe(false);
    cache.want(40, 1); await settle(); expect(closed.filter((c) => c.endsWith('f')).length).toBeGreaterThanOrEqual(10);
    expect(cache.keys().every((i) => i >= 37 && i <= 46)).toBe(true); expect(cache.keys().length).toBe(10);
  });
  it('keeps only the window decoded at full size (memory stays bounded) and everything it closes is closed once', async () => {
    const { cache, closed, made } = make(240, { back: 8, ahead: 16, every: 8 });
    for (let p = 0; p < 240; p += 3) { cache.want(p, 1); await settle(); expect(cache.keys().length).toBeLessThanOrEqual(25); }
    cache.dispose(); expect(new Set(closed).size).toBe(closed.length); expect(closed.length).toBe(made.length);   // nothing is leaked: every bitmap made is closed
  });
  it('draws the nearest bitmap while the exact one is not ready, thumbnails included', async () => {
    const { cache } = make(100, { back: 2, ahead: 2, every: 10 }); cache.want(0, 1); await settle(); cache.want(55, 1);
    const b = cache.best(55); expect(b.exact).toBe(false); expect(Math.abs(b.index - 55)).toBeLessThanOrEqual(5); await settle(); expect(cache.best(55).exact).toBe(true);
    expect(cache.stats().thumbs).toBeGreaterThan(5);
  });
  it('waits for a picture that is not loaded yet, skips one that fails to decode, and a late bitmap of a picture left behind is closed', async () => {
    const blobs = new Array(30).fill(null); const decode = vi.fn((blob) => (blob.bad ? Promise.reject(new Error('x')) : Promise.resolve({ i: blob.i, close: vi.fn() })));
    const cache = createBitmapCache({ count: 30, blobOf: (i) => blobs[i], decode, back: 1, ahead: 1, every: 100 }); cache.want(5, 1); await settle(); expect(cache.best(5)).toBeNull();
    blobs[5] = { i: 5 }; blobs[6] = { i: 6, bad: true }; cache.poke(); await settle(); expect(cache.best(5)).toMatchObject({ index: 5, exact: true }); expect(cache.stats().failed).toBe(1); expect(cache.best(6)).toMatchObject({ index: 5, exact: false });
    let resolve = null; const slow = createBitmapCache({ count: 30, blobOf: (i) => ({ i }), decode: () => new Promise((r) => { resolve ??= r; }), back: 0, ahead: 0, every: 100 }); slow.want(3, 1);
    const late = { close: vi.fn() }; slow.want(20, 1); resolve(late); await settle(); expect(late.close).toHaveBeenCalled(); expect(slow.has(3)).toBe(false);
  });
});

describe('film of the section: hero3d', () => {
  const f = readFileSync('src/site/steps-film.js', 'utf8');
  it('uses the film, with the full Three.js scene as the fallback', () => {
    expect(hero).toContain("from './steps-film.js'"); expect(hero).toContain('createStepsFilm(stage, canvas)');
    expect(f).toContain('prefers-reduced-motion'); expect(f).toContain('saveData'); expect(f).toContain('2g'); expect(f).toContain('ready: 10000'); expect(f).toContain('createImageBitmap');
    expect(f).toContain('Rendu Blender Cycles'); expect(f).not.toContain('new Image'); expect(f).not.toContain('.decode()');   // no decoding on the main thread
  });
  it('draws no Three.js pixel while the film plays: no renderer.render, no overlay', () => {
    const body = hero.slice(hero.indexOf('function frame('), hero.indexOf('function aimCamera('));
    const film = body.slice(body.indexOf('if (filmOn())'), body.indexOf('const st = stateAt(p, [mx, my]'));
    expect(film).toContain('film.show(p)'); expect(film).toContain('return;'); expect(film).not.toContain('renderer.render'); expect(film).not.toContain('setPhysical');
    expect(body.match(/renderer\.render\(/g).length).toBe(1); expect(body.indexOf('renderer.render(') > body.indexOf('const st = stateAt(p, [mx, my]')).toBe(true);   // the only draw is after the early return of the film
    expect(hero).not.toContain('setPhysical'); expect(hero).not.toContain('colorWrite'); expect(hero).not.toContain('film.alpha');
    expect(f).toContain("threeCanvas.style.visibility = 'hidden'");
  });
  it('the opening no longer follows the mouse', () => {
    expect(hero).not.toContain('pointermove'); expect(hero).not.toContain('PUPPY'); expect(hero).not.toContain('mouseTo');
    const html = readFileSync('index.html', 'utf8'); expect(html).not.toMatch(/souris/i); expect(html).not.toContain('mouse-only');
    expect(readFileSync('src/site/site.css', 'utf8')).not.toContain('mouse-only');
  });
  it('keeps the Cycles tag at least 1.25 rem from the right edge', () => {
    const m = /\.film-tag \{[^}]*right: ([\d.]+)rem/.exec(readFileSync('src/site/site.css', 'utf8')); expect(Number(m[1])).toBeGreaterThanOrEqual(1.25);
  });
});
