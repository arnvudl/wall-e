// Planar two-link arm + vertical gripper. Pure maths: no Three.js, no clock, no randomness.
// Convention (same as Three.js rotation.y): world direction of the arm plane = (cos pan, 0, -sin pan).

export const clamp = (x, lo, hi) => Math.min(hi, Math.max(lo, x));
export const ease = (x) => { const k = clamp(x, 0, 1); return k * k * (3 - 2 * k); };       // smoothstep
export const lerp = (a, b, k) => a + (b - a) * k;

/**
 * Where the joints must be so that the gripper tip reaches `tip` (elbow up, gripper pointing down).
 * @param {{base:[number,number], shoulderH:number, l1:number, l2:number, toolLen:number}} arm
 * @param {[number,number,number]} tip
 */
export function solveArm(arm, tip) {
  const dx = tip[0] - arm.base[0];
  const dz = tip[2] - arm.base[1];
  const pan = Math.atan2(-dz, dx);
  const wristY = tip[1] + arm.toolLen;
  const r = Math.hypot(dx, dz);
  const h = wristY - arm.shoulderH;
  const d0 = Math.hypot(r, h);
  const lo = Math.abs(arm.l1 - arm.l2) + 1e-3;
  const hi = arm.l1 + arm.l2 - 1e-3;
  const d = clamp(d0, lo, hi);
  const k = d0 > 1e-9 ? d / d0 : 1;                                            // pull the target onto the reachable circle
  const rr = r * k;
  const hh = h * k;
  const A = Math.acos(clamp((arm.l1 * arm.l1 + d * d - arm.l2 * arm.l2) / (2 * arm.l1 * d), -1, 1));
  const a1 = Math.atan2(hh, rr) + A;                                            // upper arm angle from horizontal
  const ex = arm.l1 * Math.cos(a1);
  const ey = arm.l1 * Math.sin(a1);
  const a2 = Math.atan2(hh - ey, rr - ex);                                      // forearm angle from horizontal
  return Object.freeze({ pan, a1, a2, reach: d, clamped: d !== d0, elbow: Object.freeze([ex, ey]), wrist: Object.freeze([rr, hh]) });
}

/** Forward kinematics, to check the solver: the tip in world coordinates. */
export function tipOf(arm, pose) {
  const r = arm.l1 * Math.cos(pose.a1) + arm.l2 * Math.cos(pose.a2);
  const y = arm.shoulderH + arm.l1 * Math.sin(pose.a1) + arm.l2 * Math.sin(pose.a2) - arm.toolLen;
  return [arm.base[0] + r * Math.cos(pose.pan), y, arm.base[1] - r * Math.sin(pose.pan)];
}

/** Position along a list of waypoints [{t, p:[x,y,z]}] (sorted by t): smooth between two, held outside. */
export function along(points, t) {
  if (t <= points[0].t) return points[0].p;
  const last = points[points.length - 1];
  if (t >= last.t) return last.p;
  let i = 0;
  while (points[i + 1].t < t) i += 1;
  const a = points[i];
  const b = points[i + 1];
  const k = ease((t - a.t) / (b.t - a.t));
  return [lerp(a.p[0], b.p[0], k), lerp(a.p[1], b.p[1], k), lerp(a.p[2], b.p[2], k)];
}

/** Scalar version of `along` for the gripper opening. */
export function alongValue(points, t) {
  if (t <= points[0].t) return points[0].v;
  const last = points[points.length - 1];
  if (t >= last.t) return last.v;
  let i = 0;
  while (points[i + 1].t < t) i += 1;
  const a = points[i];
  const b = points[i + 1];
  return lerp(a.v, b.v, ease((t - a.t) / (b.t - a.t)));
}
