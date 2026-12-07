import { readFileSync, statSync } from 'node:fs';
import { NodeIO } from '@gltf-transform/core';
import { describe, expect, it } from 'vitest';
import { ROMO_CHAIN } from '../src/scene/romo-chain.js';
import { ROMO_LIMITS, romoForward, sceneToRomo, solveRomo } from '../src/scene/romo-real.js';
import { frame } from '../src/scene/state.js';
import { ROMO } from '../src/scene/timeline.js';

describe('Stäubli arm (approximate TX2-40)', () => {
  it('the GLB has a joint and a rotating node per axis, and stays light', async () => {
    expect(statSync('public/romo.glb').size).toBeLessThan(2 * 1024 * 1024);
    const doc = await new NodeIO().readBinary(readFileSync('public/romo.glb'));
    const names = new Set(doc.getRoot().listNodes().map((n) => n.getName()));
    for (const j of ROMO_CHAIN) { expect(names.has(`joint_${j.name}`), j.name).toBe(true); expect(names.has(`rot_${j.name}`), j.name).toBe(true); }
  });
  it('is documented as an approximation and keeps the licence', () => {
    expect(readFileSync('public/romo-NOTICE.txt', 'utf8')).toMatch(/APPROXIMATION/);
    expect(readFileSync('public/ROS-Industrial-staubli-LICENSE.txt', 'utf8')).toMatch(/Apache License/);
  });
  it('uses the TX2-40 data-sheet limits (axis 5: +133.5 / -120 degrees)', () => {
    expect(ROMO_LIMITS.joint_5[1]).toBeCloseTo((133.5 * Math.PI) / 180, 6);
    expect(ROMO_LIMITS.joint_5[0]).toBeCloseTo((-120 * Math.PI) / 180, 6);
    expect(ROMO_LIMITS.joint_2[1]).toBeCloseTo((125 * Math.PI) / 180, 6);
  });
  it('the arm stands straight up at the zero pose', () => {
    const f = romoForward({});
    expect(Math.hypot(f.tip[0], f.tip[1])).toBeLessThan(0.02);
    expect(f.tip[2]).toBeGreaterThan(0.4);
  });
  it('follows Romo\'s whole path: exact at grasp and release, under 2 cm in the air', () => {
    let worst = 0; let low = 0;
    for (let t = 0; t < 42; t += 0.05) {
      const s = frame(t).romo;
      const { error } = solveRomo(sceneToRomo(s.tip[0] - ROMO.base[0], s.tip[1], s.tip[2] - ROMO.base[1], 10));
      worst = Math.max(worst, error);
      if (s.tip[1] < 0.4) low = Math.max(low, error);
    }
    expect(low).toBeLessThan(0.001);
    expect(worst).toBeLessThan(0.02);
  });
});
