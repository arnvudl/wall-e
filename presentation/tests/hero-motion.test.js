// Gate 3: the motion of the SO-101 hero stays inside the real joint limits and is continuous. Pure maths, no browser.
import { describe, it, expect } from 'vitest';
import { readFileSync, existsSync } from 'node:fs';
const read = (f) => readFileSync(new URL(`../${f}`, import.meta.url), 'utf8');
import { LIMITS, forward } from '../src/scene/so101-real.js';
import { buildGesture, gesturePose, stateAt, stageAt, GRASP, mousePose, HERO_POSE, HEAD_POSE, PHASES, cameraAt, ZONES } from '../src/site/hero-motion.js';

const wps = buildGesture(0);
const inside = (q) => Object.entries(q).every(([n, v]) => LIMITS[n] && v >= LIMITS[n][0] && v <= LIMITS[n][1]);
const joints = (a, b) => Object.keys(a).reduce((m, n) => Math.max(m, Math.abs(a[n] - b[n])), 0);

describe('hero motion', () => {
  it('replays the real recording: the tool tip is at the star when the jaw closes and in the exchange zone when it opens (measured angles)', () => {
    const [grasp, release] = [gesturePose(wps, wps.grasp), gesturePose(wps, wps.release)];
    const [a, b] = [forward(grasp.q).tip, forward(release.q).tip];
    expect(Math.hypot(a[0] - ZONES.star[0], a[1] - ZONES.star[1])).toBeLessThan(0.04);          // the recorded tip is about 25 mm short of the middle of the piece (the plates are in front of it)
    expect(Math.hypot(b[0] - ZONES.exchange[0], b[1] - ZONES.exchange[1])).toBeLessThan(0.075);
    expect(wps.source.recording).toBe('20261208-101835'); expect(wps.source.piece.centre_mm).toEqual([137.2, -146.6]);
    expect(JSON.stringify(wps).length).toBeLessThan(20000);                                      // only the useful passage, not the whole recording
    expect(wps.grasp).toBeLessThan(wps.release);
  });
  it('stays inside the real joint limits, for every cursor position and every scroll position', () => {
    for (const mx of [-1, 0, 1]) for (const my of [-1, 0, 1]) expect(inside(mousePose(mx, my)), `cursor ${mx},${my}`).toBe(true);
    for (let p = 0; p <= 1.0001; p += 0.01) expect(inside(stateAt(p, [0.7, -0.4], wps).q), `p=${p.toFixed(2)}`).toBe(true);
    expect(inside(HERO_POSE) && inside(HEAD_POSE)).toBe(true);
  });
  it('moves continuously: no jump of more than 0.12 rad between two scroll steps of 0.5 %', () => {
    let prev = stateAt(0, [0.3, 0.2], wps).q;
    for (let p = 0.005; p <= 1.0001; p += 0.005) { const q = stateAt(p, [0.3, 0.2], wps).q; expect(joints(prev, q), `p=${p.toFixed(3)}`).toBeLessThan(0.12); prev = q; }
  });
  it('step 6: the SO-101 folds up and moves its tool away from the exchange square, in its limits', () => {
    const end = forward(stateAt(0.68, [0, 0], wps).q).tip; const folded = stateAt(0.77, [0, 0], wps).q; const tip = forward(folded).tip;
    expect(inside(folded)).toBe(true);
    expect(Math.hypot(tip[0] - end[0], tip[1] - end[1])).toBeGreaterThan(0.1);                            // the tool left the zone
    expect(Math.hypot(tip[0], tip[1])).toBeLessThan(Math.hypot(end[0], end[1]));                          // and the arm is folded closer to its base
  });
  it('follows the cursor at the start and ignores it once the gesture is under way', () => {
    expect(joints(stateAt(0, [-1, 0], wps).q, stateAt(0, [1, 0], wps).q)).toBeGreaterThan(1);
    expect(joints(stateAt(0.2, [-1, 0], wps).q, stateAt(0.2, [1, 0], wps).q)).toBeGreaterThan(1);        // still steering while the cell is built, scanned, chosen
    expect(joints(stateAt(0.5, [-1, 0], wps).q, stateAt(0.5, [1, 0], wps).q)).toBeLessThan(1e-9);
  });
  it('carries the star between the closing and the release, then the arm fades before the head comes apart', () => {
    expect(stateAt(0.2, [0, 0], wps).carry).toBe(false);
    const mid = GRASP[0] + (GRASP[1] - GRASP[0]) * 0.75;
    expect(stateAt(mid, [0, 0], wps).carry).toBe(true);
    expect(stateAt(0.1, [0, 0], wps).arm).toBe(1);
    expect(stateAt(PHASES.fade[1], [0, 0], wps).arm).toBe(0);
    expect(stateAt(0.9, [0, 0], wps).explode).toBeGreaterThan(0);
    expect(stateAt(0.5, [0, 0], wps).explode).toBe(0);
  });
  it('plays the named steps in order: build, pieces fall one by one, scan, choice, then the grasp, the measure, the exchange', () => {
    const at = (p) => stageAt(p);
    expect(at(0).mat).toBe(0); expect(at(0.2).mat).toBe(1);
    expect(at(0.1).marks).toBeGreaterThan(0); expect(at(0.1).pieces[0]).toBe(0);
    const [i0, i1, i2, i3] = [0.2, 0.215, 0.23, 0.245].map((p) => at(p).pieces);
    expect(i0[0]).toBeGreaterThan(i0[1]); expect(i1[1]).toBeGreaterThan(i1[2]); expect(i2[2]).toBeGreaterThan(i2[3]); expect(i3[3]).toBeGreaterThan(0);   // one after the other
    expect(at(0.27).beams).toBeGreaterThan(0.9); expect(at(0.33).beams).toBe(0);
    expect(at(0.29).boxes).toBeGreaterThan(0.5); expect(at(0.345).choose).toBe(1); expect(at(0.5).boxes).toBe(0);
    expect(at(0.4).measure).toBe(0); expect(at(0.74).measure).toBeGreaterThan(0.99);
    expect(at(0.6).exchange).toBe(0); expect(at(0.72).exchange).toBeGreaterThan(0.9);
    for (let p = 0; p <= 1; p += 0.01) for (const v of [at(p).mat, at(p).marks, at(p).bin, at(p).beams, at(p).boxes, at(p).choose, at(p).measure, at(p).exchange, ...at(p).cams, ...at(p).pieces]) { expect(v).toBeGreaterThanOrEqual(0); expect(v).toBeLessThanOrEqual(1); }
    expect(GRASP[1]).toBeLessThan(PHASES.gesture[1]);
  });
  it('the jaw follows the recording: closed on the star at the grasp, open again at the release, always inside the real range', () => {
    const [a, b] = [gesturePose(wps, wps.grasp + 0.03), gesturePose(wps, wps.release + 0.05)];
    expect(a.jaw).toBeGreaterThan(-0.05); expect(a.jaw).toBeLessThan(0.3);        // holding a 32 mm star
    expect(b.jaw).toBeGreaterThan(a.jaw + 0.15);                                  // released
    for (let u = 0; u <= 1; u += 0.01) { const j = gesturePose(wps, u).jaw; expect(j).toBeGreaterThanOrEqual(-0.1745); expect(j).toBeLessThanOrEqual(1.7454); }
  });
  it('the close-up pose points the tool sideways, nearly level', () => {
    const f = forward({ ...HEAD_POSE });
    expect(Math.abs(f.dir[2])).toBeLessThan(0.35);
  });
  it('camera keys are interpolated and stay finite', () => {
    const k = [{ p: 0, pos: [0, 0, 1], target: [0, 0, 0], fov: 30 }, { p: 1, pos: [1, 1, 1], target: [0, 1, 0], fov: 20 }];
    const c = cameraAt(k, 0.5); expect(c.fov).toBeCloseTo(25); expect(c.pos[0]).toBeCloseTo(0.5);
  });
});

describe('hero 3D wiring (Gate 3)', () => {
  const hero = read('src/site/hero3d.js'); const main = read('src/site/main.js'); const index = read('index.html');
  it('is loaded only on the home page, and only when the visitor is about to reach it', () => {
    // the film (hero3d.js) stays in the repo, but the home page now shows still images on white (ADR-006): no [data-robot] anywhere
    expect(index).not.toContain('data-robot');
    for (const f of ['projet.html', 'technique.html', 'equipe.html']) expect(read(f), f).not.toContain('data-robot');
    expect(main).toMatch(/querySelector\('\[data-robot\]'\)/);
    expect(main).toMatch(/IntersectionObserver[\s\S]*import\('\.\/hero3d\.js'\)/);
    expect(main).not.toMatch(/^import .*hero3d/m);
  });
  it('shows one still frame with reduced motion, and a picture without WebGL', () => {
    expect(main).toMatch(/prefers-reduced-motion: reduce[\s\S]*mountHero\(robot, \{ reduced \}\)/);
    expect(hero).toMatch(/if \(reduced\)[\s\S]*section\.classList\.add\('static'\)/);
    expect(main).toContain("classList.add('no-webgl')");
    expect(index).toContain('id="parcours"');
  });
  it('lowers its quality by itself when frames are slow, and draws nothing at rest', () => {
    expect(hero).toMatch(/LEVELS = \[/);
    expect(hero).toMatch(/frames\.slice\(-30\)\.every\(\(f\) => f > 24\)/);
    expect(hero).toMatch(/if \(still < 3\) raf = requestAnimationFrame\(tick\)/);
  });
  it('uses the real models and a studio light built in code (nothing downloaded)', () => {
    expect(hero).toContain("so101.glb"); expect(hero).toContain("pince-v90.glb");
    expect(hero).toContain('RoomEnvironment'); expect(hero).toContain('ACESFilmicToneMapping');
    expect(hero).not.toMatch(/https?:\/\//);
  });
  it('says on the page that the grasp angles are the recorded ones, no longer provisional', () => { expect(index).toContain('Geste réel'); expect(index).not.toContain('Geste provisoire'); });
});

describe('home page path of stills (ADR-006)', () => {
  const index = read('index.html');
  it('shows the exploded view first, then the six steps with their texts, as images on white', () => {
    const a = index.indexOf('parcours/eclate.webp');
    expect(a).toBeGreaterThan(0);
    let last = a;
    for (const n of ['s1', 's2', 's3', 's4', 's5', 's6']) { const i = index.indexOf(`parcours/${n}.webp`); expect(i, n).toBeGreaterThan(last); last = i; }
    for (const n of [1, 2, 3, 4, 5, 6]) expect(index).toContain(`Étape ${n} sur 6`);
    expect(index).not.toContain('class="robot"');
  });
  it('has its images in public/parcours', () => {
    for (const n of ['eclate', 's1', 's2', 's3', 's4', 's5', 's6']) expect(existsSync(`public/parcours/${n}.webp`), n).toBe(true);
  });
});
