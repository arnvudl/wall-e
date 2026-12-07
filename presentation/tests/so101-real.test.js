import { readFileSync, statSync } from 'node:fs';
import { NodeIO } from '@gltf-transform/core';
import { describe, expect, it } from 'vitest';
import { SO101_CHAIN } from '../src/scene/so101-chain.js';
import { forward, LIMITS, solveReal, sceneToUrdf } from '../src/scene/so101-real.js';
import { frame } from '../src/scene/state.js';
import { SO101 } from '../src/scene/timeline.js';

const S = 9;                        // same as SO101_SCALE in real-so101.js (kept apart: that file imports Three.js)
const FLOOR = -0.0185;              // lowest point of the base in the URDF frame, checked in the browser

describe('real SO-101 model', () => {
  it('the GLB has one node per joint and link of the URDF, and stays light', async () => {
    const path = 'public/so101.glb';
    expect(statSync(path).size).toBeLessThan(2 * 1024 * 1024);
    const doc = await new NodeIO().readBinary(readFileSync(path));
    const names = new Set(doc.getRoot().listNodes().map((n) => n.getName()));
    for (const j of SO101_CHAIN) expect(names.has(`joint_${j.name}`), j.name).toBe(true);
    for (const j of SO101_CHAIN.filter((x) => x.type === 'revolute')) expect(names.has(`rot_${j.name}`), j.name).toBe(true);
    expect(names.has('so101_urdf')).toBe(true);
  });

  it('keeps the Apache-2.0 licence and the note next to the derived model', () => {
    expect(readFileSync('public/SO-ARM100-LICENSE.txt', 'utf8')).toMatch(/Apache License/);
    expect(readFileSync('public/so101-NOTICE.txt', 'utf8')).toMatch(/SO-ARM100/);
  });

  it('forward kinematics at the zero pose: tip in front of the base, tool along +x', () => {
    const f = forward({});
    expect(f.tip[0]).toBeGreaterThan(0.3);
    expect(Math.abs(f.tip[1])).toBeLessThan(0.01);
    expect(f.dir[0]).toBeGreaterThan(0.9);
  });

  it('a known target is reached with the tool pointing down, inside the joint limits', () => {
    const r = solveReal([0.2, 0, 0.01]);
    expect(r.error).toBeLessThan(1e-3);
    expect(forward(r.q).dir[2]).toBeLessThan(-0.99);
    for (const [name, v] of Object.entries(r.q)) if (LIMITS[name]) { expect(v).toBeGreaterThanOrEqual(LIMITS[name][0] - 1e-9); expect(v).toBeLessThanOrEqual(LIMITS[name][1] + 1e-9); }
  });

  it('is deterministic: same target, same angles', () => {
    expect(solveReal([0.15, 0.1, 0.05]).q).toEqual(solveReal([0.15, 0.1, 0.05]).q);
  });

  it('follows the whole cycle: millimetres at grasp and release, under 2 cm in the air', () => {
    let worst = 0; let low = 0;
    for (let t = 0; t < 70; t += 0.05) {                       // five loops: includes the one that goes to the bin
      const s = frame(t).so101;
      const u = sceneToUrdf(s.tip[0] - SO101.base[0], s.tip[1], s.tip[2] - SO101.base[1], S); u[2] += FLOOR;
      const { error } = solveReal(u);
      worst = Math.max(worst, error);
      if (s.tip[1] < 0.4) low = Math.max(low, error);
    }
    expect(low).toBeLessThan(0.001);
    expect(worst).toBeLessThan(0.02);
  });
});
