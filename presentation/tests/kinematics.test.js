import { describe, expect, it } from 'vitest';
import { along, solveArm, tipOf } from '../src/scene/kinematics.js';
import { ROMO, SO101 } from '../src/scene/timeline.js';

describe('solveArm', () => {
  it.each([[SO101, [0, 0.07, 0]], [SO101, [1.5, 0.34, 3.2]], [SO101, [-1.7, 0.9, 3.1]], [ROMO, [1.5, 0.07, 3.2]], [ROMO, [3.4, 0.3, 5.9]]])(
    'the tip lands on the target',
    (arm, tip) => {
      const pose = solveArm(arm, tip);
      expect(pose.clamped).toBe(false);
      const back = tipOf(arm, pose);
      tip.forEach((v, i) => expect(back[i]).toBeCloseTo(v, 6));
    },
  );

  it('keeps the elbow up', () => {
    const pose = solveArm(SO101, [0, 0.07, 0]);
    expect(pose.elbow[1]).toBeGreaterThan(SO101.shoulderH * 0 + 0.3);
  });

  it('clamps an unreachable target without NaN', () => {
    const pose = solveArm(SO101, [50, 0, 50]);
    expect(pose.clamped).toBe(true);
    for (const v of [pose.pan, pose.a1, pose.a2, pose.reach]) expect(Number.isFinite(v)).toBe(true);
  });

  it('survives a target right above the base', () => {
    const pose = solveArm(SO101, [SO101.base[0], 1.0, SO101.base[1]]);
    for (const v of [pose.pan, pose.a1, pose.a2]) expect(Number.isFinite(v)).toBe(true);
  });
});

describe('along', () => {
  const pts = [{ t: 1, p: [0, 0, 0] }, { t: 2, p: [10, 0, 0] }];
  it('holds before and after, passes through the middle', () => {
    expect(along(pts, 0)).toEqual([0, 0, 0]);
    expect(along(pts, 3)).toEqual([10, 0, 0]);
    expect(along(pts, 1.5)[0]).toBeCloseTo(5, 9);
  });
});
