// At the exam nobody touches the page: every demonstration runs by itself.
import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { sweep, wander, nearest, gestureWords, stalled } from '../src/site/lab-logic.js';

const read = (f) => readFileSync(f, 'utf8');
const data = JSON.parse(read('src/site/lab-data.json'));

describe('the clock of the animations', () => {
  const slider = { min: 0, max: 10, step: 1, period: 10000, hold: 2000 };
  it('goes from one end to the other, stays, then starts again', () => {
    expect([0, 5000, 10000, 11999, 12000].map((t) => sweep(t, slider))).toEqual([0, 5, 10, 10, 0]);
  });
  it('snaps to the step of the slider', () => expect(sweep(2500, { min: 100, max: 7200, step: 100, period: 10000, hold: 0 })).toBe(1900));
  it('the piece of the translator stays inside the zone', () => {
    for (let t = 0; t < 40000; t += 700) wander(t).forEach((v) => { expect(v).toBeGreaterThanOrEqual(0); expect(v).toBeLessThanOrEqual(100); });
  });
  it('finds the picture closest to a moment of the recording', () => expect(nearest([10, 20, 30], 24)).toBe(1));
  it('names what the arm is doing', () => {
    expect([5, 12, 25].map((t) => gestureWords(t, 10, 20))).toEqual(['Il s’approche', 'Il tient la pièce', 'Il l’a posée']);
  });
  it('the arm stops only during the wait', () => {
    expect(stalled(1700, 1000)).toBe(false);                      // no wait
    expect(stalled(1700, 1500)).toBe(true);                       // after the 1667 ms of orders
    expect(stalled(100, 1500)).toBe(false);
  });
});

describe('the 3D replays the real gesture', () => {
  const g = data.gesture;
  it('one pose per recorded moment, from approach to release', () => {
    expect(g.frames.length).toBe(g.ticks.length);
    expect(g.frames.every((f) => f.length === 6)).toBe(true);
    expect(g.ticks[0]).toBeLessThan(g.grasp);
    expect(g.grasp).toBeLessThan(g.release);
    expect(g.release).toBeLessThan(g.ticks.at(-1));
    expect(g.moments).toHaveLength(data.replay.length);
  });
  it('page C shows the real photo flat, without the tilted 3D stack', () => {
    expect(read('technique-c.html')).not.toContain('data-3d="stack"');
  });
  it('page D has no 3D replay: Arnaud found it useless there (12/12)', () => {
    expect(read('technique-d.html')).not.toContain('data-3d=');
  });
  it('page D does not play its conversations alone: the reader clicks (12/12)', () => {
    expect(read('technique-d.html')).toContain('data-lab="choose" data-still');
    expect(read('src/site/autoplay.js')).toMatch(/hasAttribute\('data-still'\)/);
  });
  it('module titles are not filled word by word: long titles kept a dim second line (12/12)', () => {
    expect(read('src/site/scroll.js')).toContain("main:not(.vis) .block h2:not(.still)");
  });
  it.each([['l', 'gesture'], ['g', 'gesture'], ['h', 'gesture'], ['i', 'gesture']])('page %s has its 3D view (%s)', (k, mode) => {
    expect(read(`technique-${k}.html`)).toContain(`data-3d="${mode}"`);
  });
});
