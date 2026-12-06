import { describe, expect, it } from 'vitest';
import { DURATION, frame } from '../src/scene/state.js';
import { BELT_END, BELT_START, CELL, CHAPTERS, CYCLE, ROMO, SO101, TRASH, conformOf } from '../src/scene/timeline.js';
import { tipOf } from '../src/scene/kinematics.js';

const deepFrozen = (o) => {
  if (o === null || typeof o !== 'object') return true;
  return Object.isFrozen(o) && Object.values(o).every(deepFrozen);
};
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);

describe('frame(t)', () => {
  it('is deterministic', () => {
    expect(frame(17.3)).toEqual(frame(17.3));
  });

  it('gives the same state in any order (Remotion renders frames out of order)', () => {
    const ts = [3, 27.5, 0, 9.2, 41, 5.4, 13.99, 14, 28.01];
    const inOrder = Object.fromEntries(ts.map((t) => [t, frame(t)]));
    const shuffled = [...ts].reverse().sort((a, b) => ((a * 7) % 5) - ((b * 7) % 5));
    for (const t of shuffled) expect(frame(t)).toEqual(inOrder[t]);
  });

  it('is deeply frozen', () => {
    expect(deepFrozen(frame(6.1))).toBe(true);
    expect(() => { 'use strict'; frame(6.1).so101.pan = 1; }).toThrow();
  });

  it('clamps negative time and refuses a time that is not a finite number', () => {
    expect(frame(-5)).toEqual(frame(0));
    for (const bad of [NaN, Infinity, -Infinity, '3', undefined, null]) expect(() => frame(bad)).toThrow(RangeError);
  });

  it('is continuous (no jumps) between two close instants, including across loops', () => {
    for (let t = 0; t < 3 * CYCLE; t += 0.05) {
      const a = frame(t);
      const b = frame(t + 0.05);
      expect(dist(a.so101.tip, b.so101.tip)).toBeLessThan(0.25);
      expect(dist(a.romo.tip, b.romo.tip)).toBeLessThan(0.25);
      for (const p of a.pieces) {
        const q = b.pieces.find((x) => x.id === p.id);
        if (q && p.scale === q.scale) expect(dist(p.pos, q.pos)).toBeLessThan(0.3);
      }
    }
  });

  it('keeps every arm reachable: the arm tip equals the planned tip', () => {
    for (let t = 0; t < 2 * CYCLE; t += 0.1) {
      const f = frame(t);
      expect(f.so101.clamped).toBe(false);
      expect(f.romo.clamped).toBe(false);
      const back = tipOf(SO101, f.so101);
      f.so101.tip.forEach((v, i) => expect(back[i]).toBeCloseTo(v, 5));
      const r = tipOf(ROMO, f.romo);
      f.romo.tip.forEach((v, i) => expect(r[i]).toBeCloseTo(v, 5));
    }
  });

  it('the belt and the arm agree: the piece is under the gripper when it closes', () => {
    for (const c of [0, 1, 2, 7]) {
      const f = frame(c * CYCLE + 5.2);
      const piece = f.pieces.find((p) => p.id === c);
      expect(dist(piece.pos, [f.so101.tip[0], piece.pos[1], f.so101.tip[2]])).toBeLessThan(0.05);
    }
  });

  it('a conforming piece ends in the exchange cell, a bad one in the bin', () => {
    const good = [0, 1, 2, 3].find(conformOf);
    const bad = [0, 1, 2, 3, 4, 5].find((n) => !conformOf(n));
    const g = frame(good * CYCLE + 9.4).pieces.find((p) => p.id === good);
    expect(dist([g.pos[0], 0, g.pos[2]], [CELL[0], 0, CELL[2]])).toBeLessThan(0.01);
    const b = frame(bad * CYCLE + 8.6).pieces.find((p) => p.id === bad);
    expect(dist([b.pos[0], 0, b.pos[2]], [TRASH[0], 0, TRASH[2]])).toBeLessThan(0.01);
    expect(frame(bad * CYCLE + 9.5).pieces.find((p) => p.id === bad)).toBeUndefined();
  });

  it('Romo carries the piece after the exchange', () => {
    const n = 0;
    const f = frame(n * CYCLE + 9.6 + 3);
    const piece = f.pieces.find((p) => p.id === n);
    expect(dist(piece.pos, [f.romo.tip[0], piece.pos[1], f.romo.tip[2]])).toBeLessThan(0.05);
  });

  it('shows the pieces on the belt only', () => {
    for (let t = 0; t < CYCLE; t += 0.5) {
      for (const p of frame(t).pieces) if (p.pos[1] < 0.1 && p.pos[2] === 0) expect(p.pos[0]).toBeLessThanOrEqual(BELT_END);
    }
    expect(frame(1).pieces.every((p) => p.pos[0] >= BELT_START - 1)).toBe(true);
  });

  it('the belt stands still while the arm works', () => {
    expect(frame(CYCLE * 2 + 4).belt.travel).toBeCloseTo(frame(CYCLE * 2 + 9).belt.travel, 9);
    expect(frame(CYCLE * 2 + 12).belt.travel).toBeGreaterThan(frame(CYCLE * 2 + 11).belt.travel);
  });

  it('the scan closes in while it searches and locks on the piece', () => {
    const start = frame(3.1).scan;
    const end = frame(4.5).scan;
    expect(start.size).toBeGreaterThan(end.size);
    expect(end.locked).toBe(true);
    expect(end.label).toMatch(/CONFORME/);
    expect(frame(0.5).scan.opacity).toBe(0);
    expect(frame(3.0).scan.label).toBe('RECHERCHE…');
  });

  it('has a chapter at every instant of the loop', () => {
    for (let t = 0; t < DURATION; t += 0.1) expect(CHAPTERS).toContain(frame(t).chapter);
    for (let i = 1; i < CHAPTERS.length; i += 1) expect(CHAPTERS[i].from).toBe(CHAPTERS[i - 1].to);
    expect(CHAPTERS[0].from).toBe(0);
    expect(CHAPTERS.at(-1).to).toBe(DURATION);
  });

  it('works for a long time (hours) without drifting', () => {
    expect(frame(1286 * CYCLE + 4.5).scan.locked).toBe(true);
    expect(Number.isFinite(frame(3600 * 5).belt.travel)).toBe(true);
  });
});
