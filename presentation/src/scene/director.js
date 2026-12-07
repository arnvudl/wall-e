// The "replay" director: camera shots and slow motion, as pure functions of the scene time. No Three.js, no clock.
import { ease, lerp } from './kinematics.js';
import { CYCLE } from './timeline.js';

const v = (t, pos, target, shot) => Object.freeze({ t, pos: Object.freeze(pos), target: Object.freeze(target), shot });

/** Camera keyframes inside one loop (seconds), eased from one to the next. */
export const SHOTS = Object.freeze([
  v(0.0, [6.2, 9.6, 14.6], [1.1, 0.2, 2.6], 'Plan large'),
  v(2.4, [5.4, 8.2, 13.0], [0.6, 0.2, 1.8], 'Plan large'),
  v(3.6, [2.6, 3.6, 4.8], [0.0, 0.3, 0.4], 'La caméra cherche'),
  v(4.6, [1.9, 2.3, 3.3], [0.0, 0.35, 0.2], 'Zoom sur la pince'),
  v(5.4, [1.5, 1.5, 2.4], [0.0, 0.25, 0.0], 'Zoom sur la pince'),
  v(6.4, [3.4, 3.2, 3.2], [0.6, 0.6, 0.8], 'Il la soulève'),
  v(7.8, [5.4, 4.4, 7.4], [1.4, 0.5, 2.6], 'Il la dépose'),
  v(9.6, [7.4, 5.4, 9.6], [2.6, 0.4, 3.4], 'Romo prend le relais'),
  v(11.4, [8.2, 3.6, 8.6], [3.6, 0.5, 4.6], 'Romo prend le relais'),
  v(CYCLE, [6.2, 9.6, 14.6], [1.1, 0.2, 2.6], 'Plan large'),
]);

/** Camera at phase `ph` (0..CYCLE) of the loop. */
export function cameraAt(ph) {
  const t = Math.min(CYCLE, Math.max(0, ph));
  let i = 0;
  while (i < SHOTS.length - 2 && SHOTS[i + 1].t < t) i += 1;
  const a = SHOTS[i];
  const b = SHOTS[i + 1];
  const k = ease((t - a.t) / (b.t - a.t));
  const mix = (p, q) => Object.freeze([lerp(p[0], q[0], k), lerp(p[1], q[1], k), lerp(p[2], q[2], k)]);
  return Object.freeze({ pos: mix(a.pos, b.pos), target: mix(a.target, b.target), shot: k < 0.5 ? a.shot : b.shot });
}

/**
 * Time warp for the scroll replay: each scene span gets a share of the scroll.
 * `weight` per scene second: big = slow motion (the grasp), small = fast forward.
 */
export const WARP = Object.freeze([
  Object.freeze({ from: 0, to: 3.0, weight: 0.55 }),
  Object.freeze({ from: 3.0, to: 4.6, weight: 1.6 }),
  Object.freeze({ from: 4.6, to: 6.2, weight: 4.2 }),     // the grasp, about x0.25
  Object.freeze({ from: 6.2, to: 9.6, weight: 1.0 }),
  Object.freeze({ from: 9.6, to: 12.4, weight: 1.6 }),
  Object.freeze({ from: 12.4, to: CYCLE, weight: 0.5 }),
]);
const TOTAL = WARP.reduce((s, w) => s + (w.to - w.from) * w.weight, 0);

/** Scroll progress p in [0,1] -> scene time in [0, CYCLE]. Monotonic. */
export function replayTime(p) {
  let left = Math.min(1, Math.max(0, p)) * TOTAL;
  for (const w of WARP) {
    const span = (w.to - w.from) * w.weight;
    if (left <= span) return w.from + left / w.weight;
    left -= span;
  }
  return CYCLE;
}

/** Playback speed at progress p, relative to real time (1 = real time, 0.25 = slow motion). */
export function replaySpeed(p) {
  const t = replayTime(p);
  const w = WARP.find((x) => t >= x.from && t < x.to) ?? WARP[WARP.length - 1];
  const base = (WARP.reduce((s, x) => s + (x.to - x.from) * x.weight, 0) / CYCLE);   // average weight: speed 1 at the average
  return base / w.weight;
}
