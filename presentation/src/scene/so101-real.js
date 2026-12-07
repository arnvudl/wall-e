// Real SO-101 kinematics from the URDF joint table (so101-chain.js). Pure maths: no Three.js, no clock, no randomness.
// Frame: URDF (metres), x forward, y left, z up. The solver starts from a fixed seed, so the same target gives the same angles.
import { SO101_CHAIN } from './so101-chain.js';

const byName = Object.fromEntries(SO101_CHAIN.map((j) => [j.name, j]));
export const LIMITS = Object.freeze(Object.fromEntries(SO101_CHAIN.filter((j) => j.type === 'revolute').map((j) => [j.name, Object.freeze([j.lower, j.upper])])));
export const ARM_JOINTS = Object.freeze(['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex']);   // wrist_roll stays at 0

const I4 = () => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];        // row-major 4x4
const mul = (a, b) => {
  const o = new Array(16).fill(0);
  for (let r = 0; r < 4; r += 1) for (let c = 0; c < 4; c += 1) for (let k = 0; k < 4; k += 1) o[r * 4 + c] += a[r * 4 + k] * b[k * 4 + c];
  return o;
};
function origin([x, y, z], [r, p, yw]) {                                    // R = Rz(yaw) Ry(pitch) Rx(roll)
  const [cr, sr, cp, sp, cy, sy] = [Math.cos(r), Math.sin(r), Math.cos(p), Math.sin(p), Math.cos(yw), Math.sin(yw)];
  return [cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr, x, sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr, y, -sp, cp * sr, cp * cr, z, 0, 0, 0, 1];
}
const rotZ = (a) => [Math.cos(a), -Math.sin(a), 0, 0, Math.sin(a), Math.cos(a), 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
const staticT = Object.fromEntries(SO101_CHAIN.map((j) => [j.name, origin(j.xyz, j.rpy)]));

/** Tip (the gripper frame) and the tool direction (from the wrist to the tip), for joint angles in radians. */
export function forward(q) {
  let T = I4();
  for (const name of [...ARM_JOINTS, 'wrist_roll']) T = mul(mul(T, staticT[name]), rotZ(q[name] ?? 0));
  const wrist = [T[3], T[7], T[11]];
  const F = mul(T, staticT.gripper_frame_joint);
  const tip = [F[3], F[7], F[11]];
  const d = [tip[0] - wrist[0], tip[1] - wrist[1], tip[2] - wrist[2]];
  const n = Math.hypot(d[0], d[1], d[2]) || 1;
  return { tip, wrist, dir: [d[0] / n, d[1] / n, d[2] / n] };
}

const clampTo = (name, v) => Math.min(LIMITS[name][1], Math.max(LIMITS[name][0], v));

function residual(q, target) {
  const f = forward(q);
  return [f.tip[0] - target[0], f.tip[1] - target[1], f.tip[2] - target[2], 0.002 * f.dir[0], 0.002 * f.dir[1], 0.03 * (f.dir[2] + 1)];
}

function solve(A, b) {                                                       // small dense Gauss elimination, 4x4
  const n = b.length; const M = A.map((r, i) => [...r, b[i]]);
  for (let i = 0; i < n; i += 1) {
    let p = i; for (let r = i + 1; r < n; r += 1) if (Math.abs(M[r][i]) > Math.abs(M[p][i])) p = r;
    [M[i], M[p]] = [M[p], M[i]];
    for (let r = i + 1; r < n; r += 1) { const k = M[r][i] / (M[i][i] || 1e-12); for (let c = i; c <= n; c += 1) M[r][c] -= k * M[i][c]; }
  }
  const x = new Array(n).fill(0);
  for (let i = n - 1; i >= 0; i -= 1) { let s = M[i][n]; for (let c = i + 1; c < n; c += 1) s -= M[i][c] * x[c]; x[i] = s / (M[i][i] || 1e-12); }
  return x;
}

/**
 * Joint angles that put the gripper tip on `target` (URDF frame, metres) with the tool pointing down.
 * Damped Gauss-Newton with a numerical Jacobian, joint limits respected.
 * @returns {{q: Object<string,number>, error: number}} error = remaining distance of the tip, metres
 */
const SEEDS = Object.freeze([[0.2, 0.9, 0.5], [-0.6, 0.6, 1.2], [0.5, -0.2, 1.0], [-0.2, 1.4, -0.4], [0.9, -0.9, 1.2]]);   // fixed starting guesses: the best result wins

export function solveReal(target) {
  let best = null;
  for (const seed of SEEDS) {
    const r = solveFrom(target, seed);
    if (!best || r.error < best.error - 1e-9) best = r;
    if (best.error < 5e-4) break;
  }
  return best;
}

function solveFrom(target, [lift, elbow, wflex]) {
  const pan = -Math.atan2(target[1], target[0] - staticT.shoulder_pan[3]);   // the URDF pan axis points down (rpy pi about x): positive angle turns clockwise
  const q = { shoulder_pan: clampTo('shoulder_pan', pan), shoulder_lift: lift, elbow_flex: elbow, wrist_flex: wflex, wrist_roll: 0 };
  for (let it = 0; it < 60; it += 1) {
    const r0 = residual(q, target);
    const J = ARM_JOINTS.map((name) => {
      const h = 1e-5; const q2 = { ...q, [name]: q[name] + h };
      return residual(q2, target).map((v, i) => (v - r0[i]) / h);
    });                                                                       // J[j][i]
    const A = ARM_JOINTS.map((_, a) => ARM_JOINTS.map((__, b) => J[a].reduce((s, v, i) => s + v * J[b][i], 0) + (a === b ? 1e-4 : 0)));
    const g = ARM_JOINTS.map((_, a) => -J[a].reduce((s, v, i) => s + v * r0[i], 0));
    const step = solve(A, g);
    ARM_JOINTS.forEach((name, i) => { q[name] = clampTo(name, q[name] + Math.max(-0.4, Math.min(0.4, step[i]))); });
    if (Math.hypot(...step) < 1e-8) break;
  }
  const f = forward(q);
  return { q: Object.freeze({ ...q }), error: Math.hypot(f.tip[0] - target[0], f.tip[1] - target[1], f.tip[2] - target[2]) };
}

/** Scene tip (relative to the arm root, scene units) -> URDF frame. Scene: x, y up, z; URDF: x, y = -z, z = y. `s` is scene units per metre. */
export const sceneToUrdf = (dx, dy, dz, s) => [dx / s, -dz / s, dy / s];
