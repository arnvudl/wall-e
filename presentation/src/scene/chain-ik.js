// Forward kinematics and numerical inverse kinematics for a serial arm described like a URDF. Pure maths: no Three.js, no clock, no randomness.
// The solver starts from fixed seeds and keeps the best result, so the same target always gives the same angles.

const I4 = () => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];            // row-major 4x4
const mul = (a, b) => {
  const o = new Array(16).fill(0);
  for (let r = 0; r < 4; r += 1) for (let c = 0; c < 4; c += 1) for (let k = 0; k < 4; k += 1) o[r * 4 + c] += a[r * 4 + k] * b[k * 4 + c];
  return o;
};
/** Homogeneous matrix of a URDF origin: R = Rz(yaw) Ry(pitch) Rx(roll), then translation. */
export function origin([x, y, z], [r, p, yw]) {
  const [cr, sr, cp, sp, cy, sy] = [Math.cos(r), Math.sin(r), Math.cos(p), Math.sin(p), Math.cos(yw), Math.sin(yw)];
  return [cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr, x, sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr, y, -sp, cp * sr, cp * cr, z, 0, 0, 0, 1];
}
/** Rotation by `a` about the unit axis `u`. */
function rotAxis([ux, uy, uz], a) {
  const [c, s] = [Math.cos(a), Math.sin(a)]; const t = 1 - c;
  return [t * ux * ux + c, t * ux * uy - s * uz, t * ux * uz + s * uy, 0, t * ux * uy + s * uz, t * uy * uy + c, t * uy * uz - s * ux, 0, t * ux * uz - s * uy, t * uy * uz + s * ux, t * uz * uz + c, 0, 0, 0, 0, 1];
}
function solveLinear(A, b) {                                                   // small dense Gauss elimination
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
 * @param {{joints: Array<{name:string, xyz:number[], rpy:number[], axis?:number[], lower:number, upper:number}>,
 *          solved: string[], fixed?: string[], tipOffset?: number[], tipJoint?: {xyz:number[], rpy:number[]},
 *          wristAfter: string, panSign: number, panOriginX: number, seeds: number[][], dirWeight: number}} cfg
 *  joints: the serial chain in order. solved: joints the solver moves. wristAfter: the joint after which the "wrist" point is taken (tool direction = wrist -> tip).
 *  tipJoint / tipOffset: fixed transform and extra offset (in the last frame) giving the tip.
 */
export function makeChain(cfg) {
  const byName = Object.fromEntries(cfg.joints.map((j) => [j.name, j]));
  const stat = Object.fromEntries(cfg.joints.map((j) => [j.name, origin(j.xyz, j.rpy)]));
  const axis = (n) => byName[n].axis ?? [0, 0, 1];
  const limits = Object.freeze(Object.fromEntries(cfg.joints.map((j) => [j.name, Object.freeze([j.lower, j.upper])])));
  const tipStatic = cfg.tipJoint ? origin(cfg.tipJoint.xyz, cfg.tipJoint.rpy) : I4();
  const off = cfg.tipOffset ?? [0, 0, 0];
  const clampTo = (name, v) => Math.min(limits[name][1], Math.max(limits[name][0], v));

  function forward(q) {
    let T = I4(); let wrist = [0, 0, 0];
    for (const j of cfg.joints) {
      T = mul(mul(T, stat[j.name]), rotAxis(axis(j.name), q[j.name] ?? 0));
      if (j.name === cfg.wristAfter) wrist = [T[3], T[7], T[11]];
    }
    const F = mul(mul(T, tipStatic), origin(off, [0, 0, 0]));
    const tip = [F[3], F[7], F[11]];
    const d = [tip[0] - wrist[0], tip[1] - wrist[1], tip[2] - wrist[2]];
    const n = Math.hypot(d[0], d[1], d[2]) || 1;
    return { tip, wrist, dir: [d[0] / n, d[1] / n, d[2] / n] };
  }
  const residual = (q, target) => {
    const f = forward(q);
    return [f.tip[0] - target[0], f.tip[1] - target[1], f.tip[2] - target[2], cfg.dirWeight * f.dir[0], cfg.dirWeight * f.dir[1], cfg.dirWeight * (f.dir[2] + 1)];
  };
  function solveFrom(target, seed) {
    const pan = cfg.panSign * Math.atan2(target[1], target[0] - cfg.panOriginX);
    const q = Object.fromEntries(cfg.joints.map((j) => [j.name, 0]));
    q[cfg.solved[0]] = clampTo(cfg.solved[0], pan);
    cfg.solved.slice(1).forEach((name, i) => { q[name] = clampTo(name, seed[i]); });
    for (let it = 0; it < 60; it += 1) {
      const r0 = residual(q, target);
      const J = cfg.solved.map((name) => { const h = 1e-5; return residual({ ...q, [name]: q[name] + h }, target).map((v, i) => (v - r0[i]) / h); });
      const A = cfg.solved.map((_, a) => cfg.solved.map((__, b) => J[a].reduce((s, v, i) => s + v * J[b][i], 0) + (a === b ? 1e-4 : 0)));
      const g = cfg.solved.map((_, a) => -J[a].reduce((s, v, i) => s + v * r0[i], 0));
      const step = solveLinear(A, g);
      cfg.solved.forEach((name, i) => { q[name] = clampTo(name, q[name] + Math.max(-0.4, Math.min(0.4, step[i]))); });
      if (Math.hypot(...step) < 1e-8) break;
    }
    const f = forward(q);
    return { q: Object.freeze({ ...q }), error: Math.hypot(f.tip[0] - target[0], f.tip[1] - target[1], f.tip[2] - target[2]) };
  }
  /** Joint angles that put the tip on `target` (metres, arm frame) with the tool pointing down. error = remaining tip distance in metres. */
  function solve(target) {
    let best = null;
    for (const seed of cfg.seeds) {
      const r = solveFrom(target, seed);
      if (!best || r.error < best.error - 1e-9) best = r;
      if (best.error < 5e-4) break;
    }
    return best;
  }
  return Object.freeze({ forward, solve, limits, staticOrigin: (n) => stat[n] });
}

/** Scene offset (x, y up, z) from the arm base -> arm frame (x, y = -z, z = y), `s` scene units per metre. */
export const sceneToArm = (dx, dy, dz, s) => [dx / s, -dz / s, dy / s];
