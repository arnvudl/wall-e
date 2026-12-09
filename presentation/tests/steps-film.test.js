// @vitest-environment node
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { describe, expect, it, vi } from 'vitest';
import * as THREE from 'three';
import { STEPS, applyFilmView, createStepsFilm, createBitmapCache, projectToStage, spreadLabels, frameAt, layout, loadOrder, nearest, positions, windowAround } from '../src/site/steps-film.js';

const hero = readFileSync('src/site/hero3d.js', 'utf8');
const dir = 'public/cell/steps';

describe('film of the section: the pictures', () => {
  it('has every picture, 16:9, and weighs at most 10 MB in all', () => {
    const files = Array.from({ length: STEPS.frames }, (_, i) => `${dir}/s-${String(i).padStart(3, '0')}.avif`);
    for (const f of files) expect(existsSync(f), f).toBe(true);
    const total = files.reduce((s, f) => s + statSync(f).size, 0);
    expect(total).toBeLessThanOrEqual(10_000_000); expect(total).toBeGreaterThan(1_000_000);
    expect(STEPS.width / STEPS.height).toBeCloseTo(16 / 9, 3);
    expect(readdirSync(dir).filter((f) => f.endsWith('.avif')).length).toBe(STEPS.frames);
    const b = readFileSync(files[0]); expect(b.subarray(4, 8).toString()).toBe('ftyp'); expect(b.subarray(8, 12).toString()).toBe('avif');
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
    expect(positions.length).toBe(STEPS.frames);
    expect(positions[0]).toBe(0); expect(positions[positions.length - 1]).toBeCloseTo(1, 9);
    for (let i = 1; i < positions.length; i += 1) { expect(positions[i]).toBeGreaterThan(positions[i - 1]); expect(positions[i] - positions[i - 1]).toBeLessThan(0.021); }   // the long gaps are held poses only
    // the pictures are spread by the amount of motion: the fast parts (camera swoops, sweep of the arm) get a picture every 0.15 % of the scroll or less
    const fast = positions.filter((p, i) => i && p - positions[i - 1] < 0.0015).length; expect(fast).toBeGreaterThan(100);
  });
  it('maps the scroll to the pictures', () => {
    expect(frameAt(0)).toEqual({ i: 0, k: 0 }); expect(frameAt(-1)).toEqual({ i: 0, k: 0 });
    const e = frameAt(1); expect(e.i).toBe(STEPS.frames - 2); expect(e.k).toBeCloseTo(1, 6);
    const m = frameAt(0.5); expect(positions[m.i]).toBeLessThanOrEqual(0.5); expect(positions[m.i + 1]).toBeGreaterThan(0.5);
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

describe('labels of the head: placed on the parts of the film', () => {
  const place = (cw, ch) => {
    const rect = layout(cw, ch); const cam = new THREE.PerspectiveCamera(30, 16 / 9, 0.05, 10); applyFilmView(cam, rect, cw, ch);
    cam.position.set(0, 0, 2); cam.lookAt(0, 0, 0); cam.updateProjectionMatrix(); cam.updateMatrixWorld(true);
    return { rect, cam };
  };
  for (const [cw, ch] of [[1425, 767], [1440, 900], [2560, 1080]]) {
    it(`a known point lands on its pixel of the film at ${cw}x${ch}`, () => {
      const { rect, cam } = place(cw, ch);
      const c = projectToStage(cam, new THREE.Vector3(0, 0, 0), cw, ch);                                  // the centre of the view is the centre of the film
      expect(Math.abs(c.x - (rect.x + rect.w / 2))).toBeLessThan(1); expect(Math.abs(c.y - (rect.y + rect.h / 2))).toBeLessThan(1);
      const half = Math.tan((30 / 2) * Math.PI / 180) * 2;                                                 // a point at a quarter of the height above the centre
      const q = projectToStage(cam, new THREE.Vector3(0.3, half * 0.25, 0), cw, ch);
      const want = { x: rect.x + rect.w / 2 + (0.3 / (half * 16 / 9)) * rect.w / 2, y: rect.y + rect.h / 2 - 0.25 * rect.h / 2 };
      expect(Math.abs(q.x - want.x)).toBeLessThan(2); expect(Math.abs(q.y - want.y)).toBeLessThan(2);
    });
  }
  it('the film is centred: the rectangle is 16:9 and the spare space is shared', () => {
    const r = layout(1425, 767); expect(r.w / r.h).toBeCloseTo(16 / 9, 3); expect(r.x).toBeCloseTo((1425 - r.w) / 2, 3); expect(r.x).toBeGreaterThan(20);
  });
  it('the film canvas keeps its left offset (no inset reset after left/top) and the loop syncs the film to the stage size', () => {
    const f = readFileSync('src/site/steps-film.js', 'utf8');
    expect(f).not.toMatch(/inset:\s*'auto'/); expect(f).toContain("right: 'auto'");
    expect(hero).toContain('function syncFilm'); expect(hero).toMatch(/if \(filmOn\(\)\) \{\s*syncFilm\(\);/);
  });
  it('no two labels overlap after the spread, and all seven show at p = 0.99', () => {
    const pts = [{ x: 410, y: 135 }, { x: 430, y: 150 }, { x: 420, y: 140 }, { x: 900, y: 140 }, { x: 405, y: 300 }, { x: 410, y: 310 }, { x: 415, y: 120 }];
    const dy = spreadLabels(pts, 190, 28);
    for (let i = 0; i < pts.length; i += 1) for (let j = i + 1; j < pts.length; j += 1) {
      const near = Math.abs(pts[i].x - pts[j].x) < 190; const gap = Math.abs(pts[i].y + dy[i] - (pts[j].y + dy[j]));
      if (near) expect(gap).toBeGreaterThanOrEqual(28 - 1e-6);
    }
    const smooth = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
    const labels = smooth(0.95, 0.995, 0.99);
    for (let i = 0; i < 7; i += 1) expect(smooth(i * 0.06, i * 0.06 + 0.5, labels)).toBeGreaterThan(0.5);
    expect(hero).toContain('const from = i * 0.06; const k = Math.min(1, smooth(from, from + 0.5, st.labels)');
  });
});

describe('film object: its state is live, not a copy taken at creation', () => {
  it('rect follows resize(), and active turns false once the film gave up', () => {
    const el = () => ({ style: {}, setAttribute() {}, getContext: () => ({ fillRect() {}, drawImage() {} }), remove() {}, insertBefore() {}, appendChild() {} });
    vi.stubGlobal('matchMedia', () => ({ matches: false })); vi.stubGlobal('document', { createElement: el });
    vi.stubGlobal('createImageBitmap', async () => ({ close() {} })); vi.stubGlobal('fetch', async () => { throw new Error('offline'); });
    vi.useFakeTimers();
    try {
      const stage = { insertBefore() {}, appendChild() {} }; const three = { style: {} };
      const film = createStepsFilm(stage, three);
      expect(film.active).toBe(true);
      film.resize(1425, 767); expect(film.rect.w).toBeCloseTo(767 * 16 / 9, 1); expect(film.rect.x).toBeGreaterThan(20);
      film.resize(1440, 900); expect(film.rect).toEqual(layout(1440, 900));
      vi.advanceTimersByTime(STEPS.ready + 100);
      expect(film.active).toBe(false); expect(three.style.visibility).toBe('');
    } finally { vi.useRealTimers(); vi.unstubAllGlobals(); }
  });
});
