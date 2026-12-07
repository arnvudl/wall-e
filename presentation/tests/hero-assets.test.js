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
