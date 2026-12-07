import { describe, expect, it } from 'vitest';
import { cameraAt, replaySpeed, replayTime, SHOTS } from '../src/scene/director.js';
import { frame } from '../src/scene/state.js';
import { CYCLE, SO101 } from '../src/scene/timeline.js';

describe('replay director', () => {
  it('the scroll maps to scene time monotonically, from 0 to the whole cycle', () => {
    expect(replayTime(0)).toBe(0);
    expect(replayTime(1)).toBe(CYCLE);
    let prev = -1;
    for (let p = 0; p <= 1; p += 0.01) { const t = replayTime(p); expect(t).toBeGreaterThanOrEqual(prev); prev = t; }
    expect(replayTime(-3)).toBe(0);
    expect(replayTime(9)).toBe(CYCLE);
  });
  it('the grasp is played in slow motion and the rest is not', () => {
    let slow = 0; let total = 0;
    for (let p = 0; p < 1; p += 0.002) { total += 1; const t = replayTime(p); if (replaySpeed(p) < 0.7) { slow += 1; expect(t).toBeGreaterThanOrEqual(4.6); expect(t).toBeLessThan(6.2); } }
    expect(slow / total).toBeGreaterThan(0.2);
  });
  it('the camera shots are continuous and end where they start (the loop is seamless)', () => {
    expect(cameraAt(0).pos).toEqual(cameraAt(CYCLE).pos);
    let prev = cameraAt(0);
    for (let t = 0.02; t <= CYCLE; t += 0.02) {
      const c = cameraAt(t);
      expect(Math.hypot(...c.pos.map((x, i) => x - prev.pos[i]))).toBeLessThan(0.25);
      prev = c;
    }
    expect(SHOTS.every((s) => s.pos.every(Number.isFinite))).toBe(true);
  });
  it('frame(t, cinematic) differs from the wide shot only by the camera', () => {
    const a = frame(5.2); const b = frame(5.2, { camera: 'cinematic' });
    expect(b.pieces).toEqual(a.pieces); expect(b.so101).toEqual(a.so101);
    expect(b.camera.pos).not.toEqual(a.camera.pos);
  });
});

describe('the carried piece never cuts through the SO-101', () => {
  it.each([0, 1, 4, 9])('loop %i: the tip stays at least 1.5 units from the base while carrying', (c) => {
    for (let ph = 5.4; ph <= 8.2; ph += 0.05) {
      const p = frame(c * CYCLE + ph).so101.tip;
      expect(Math.hypot(p[0] - SO101.base[0], p[2] - SO101.base[1]), `phase ${ph.toFixed(2)}`).toBeGreaterThan(1.5);
    }
  });
});
