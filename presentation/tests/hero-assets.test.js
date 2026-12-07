import { existsSync, readFileSync, statSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { ZONES, buildGesture, twinToArm } from '../src/site/hero-motion.js';

const src = readFileSync('src/site/hero3d.js', 'utf8');

describe('hero: real mat, real light, one gripper', () => {
  it('the squares of the mat come from the twin, and the arm reaches both', () => {
    expect(ZONES.star[0]).toBeCloseTo(0.2154, 3); expect(ZONES.star[1]).toBeCloseTo(-0.1341, 3);
    expect(ZONES.exchange[0]).toBeCloseTo(0.148, 3); expect(ZONES.exchange[1]).toBeCloseTo(0.2356, 3);
    expect(twinToArm([0.2702, 0.0353]).map((v) => Math.abs(v))).toEqual([0, 0].map((v) => expect.closeTo(v, 6)));   // the base of the arm is the origin
    for (const w of buildGesture(0)) expect(w.error, `u=${w.u}`).toBeLessThan(0.002);
  });
  it('the mat texture is the photo of the twin, not a drawn grid', () => {
    expect(existsSync('public/cell/tapis.png')).toBe(true);
    expect(src).toContain("cell/tapis.png");
    expect(src).not.toContain('matCanvasTexture');
  });
  it('the light is a CC0 HDRI with its notice, small enough, with a fallback', () => {
    expect(statSync('public/env/studio_small_09_1k.hdr').size).toBeLessThan(2_000_000);
    expect(readFileSync('public/env/NOTICE.txt', 'utf8')).toMatch(/CC0/);
    expect(src).toContain('HDRLoader'); expect(src).toContain('RoomEnvironment');
  });
  it('the stock fixed jaw is hidden so that only the V gripper of the team shows', () => {
    expect(src).toMatch(/STOCK_JAW = 'gripper_link_v1'/);
    expect(src).toMatch(/o\.name === STOCK_JAW/);
  });
});

describe('opening picture and team page', () => {
  it('the opening is the whole fresco cut out, 50/50: the map exists and the gap is its middle column', () => {
    const adam = readFileSync('src/site/adam.js', 'utf8');
    expect(existsSync('public/art/adam-map.png')).toBe(true);
    expect(adam).toContain('art/adam-map.png'); expect(adam).toContain('gapCol = cols / 2');
    expect(existsSync('public/art/hands-map.png')).toBe(false);
  });
  it('the team page no longer asks Tim to review, tells what each one brought, and the portraits turn to colour on hover', () => {
    const html = readFileSync('equipe.html', 'utf8'); const css = readFileSync('src/site/site.css', 'utf8');
    expect(html).not.toContain('À relire par Tim');
    expect((html.match(/<h3>Dans ce projet<\/h3>/g) ?? []).length).toBe(2);
    expect(css).toMatch(/\.who:hover \.portrait[^{]*\{\s*filter:\s*none/);
  });
  it('the cursor steers the tool tip (not a look-at): a cursor on the right reaches further than one on the left', async () => {
    const { mousePose } = await import('../src/site/hero-motion.js'); const { forward } = await import('../src/scene/so101-real.js');
    expect(forward(mousePose(1, 0)).tip[0]).toBeGreaterThan(forward(mousePose(-1, 0)).tip[0] + 0.08);
    expect(forward(mousePose(0, -1)).tip[2]).toBeGreaterThan(forward(mousePose(0, 1)).tip[2] + 0.1);
  });
});
