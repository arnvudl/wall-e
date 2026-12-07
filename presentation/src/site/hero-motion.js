// Motion of the SO-101 hero (Gate 3). Pure maths: no Three.js, no clock, no randomness, so it can be tested.
// Frame: URDF of the arm (metres, x forward, y left, z up, origin = base link). "h" is a height above the table.
// PROVISIONAL: the grasp angles are computed (inverse kinematics on waypoints), not recorded. They are replaced by the real trial.
import { LIMITS, solveReal } from '../scene/so101-real.js';

export const DIM = 0.8;
export const clamp = (x, lo, hi) => Math.min(hi, Math.max(lo, x));
export const smooth = (a, b, x) => { const k = clamp((x - a) / (b - a), 0, 1); return k * k * (3 - 2 * k); };
export const lerp = (a, b, k) => a + (b - a) * k;

/** The scroll of the section, 0 to 1. Steps 1 to 3 (build the cell, see the pieces, choose one) happen while the cursor still steers the arm. */
// follow: the cursor steers the arm. gesture: the grasp (GRASP), then the arm holds still while the exchange is shown. fade: the arm goes. explode: only the head is left,
// taken apart, in the half dark first, lit again at the end.
export const PHASES = Object.freeze({ follow: [0, 0.38], gesture: [0.38, 0.76], fade: [0.76, 0.85], explode: [0.85, 1] });
export const GRASP = Object.freeze([0.38, 0.68]);
export const phaseOf = (p) => (p < PHASES.follow[1] ? 'follow' : p < PHASES.gesture[1] ? 'gesture' : p < PHASES.fade[1] ? 'fade' : 'explode');

/** What the cell is doing at scroll p, each value from 0 to 1: the build (Lego style), the pieces falling one by one, the cameras' scan, the choice, the measure, the exchange. */
export function stageAt(p) {
  return {
    mat: smooth(0.05, 0.09, p), marks: smooth(0.085, 0.12, p), bin: smooth(0.11, 0.15, p),
    cams: [smooth(0.12, 0.15, p), smooth(0.135, 0.165, p), smooth(0.15, 0.18, p)],
    pieces: [0, 1, 2, 3].map((i) => smooth(0.19 + 0.015 * i, 0.23 + 0.015 * i, p)),
    beams: smooth(0.24, 0.255, p) * (1 - smooth(0.295, 0.31, p)), sweep: smooth(0.25, 0.29, p),
    boxes: smooth(0.275, 0.3, p) * (1 - smooth(0.4, 0.45, p)), choose: smooth(0.31, 0.34, p),
    measure: smooth(0.68, 0.71, p) * (1 - smooth(0.77, 0.8, p)), exchange: smooth(0.7, 0.72, p) * (1 - smooth(0.75, 0.77, p)),
  };
}

const JOINTS = ['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll'];
/** Pose of the opening: the arm raised in a curve, looking at the visitor. */
export const HERO_POSE = Object.freeze({ shoulder_pan: 0, shoulder_lift: -0.75, elbow_flex: 0.95, wrist_flex: 0.55, wrist_roll: 0 });
/** Pose of the close-up: the tool points sideways, in the plane facing the camera, so the head can be taken apart. */
export const HEAD_POSE = Object.freeze({ shoulder_pan: 0.0, shoulder_lift: -0.1, elbow_flex: 0.75, wrist_flex: -0.75, wrist_roll: 0 });

// Twin frame (calibration/twin: origin = ArUco 0, x right, y up on the top view) -> arm frame (x forward, y left), from arm_base.json.
export const TWIN_BASE = Object.freeze({ x: 0.2702, y: 0.0353, yaw: (-96.52 * Math.PI) / 180 });
export const twinToArm = ([x, y]) => {
  const [dx, dy] = [x - TWIN_BASE.x, y - TWIN_BASE.y]; const [c, s] = [Math.cos(-TWIN_BASE.yaw), Math.sin(-TWIN_BASE.yaw)];
  return [c * dx - s * dy, s * dx + c * dy];
};
// Centres of the two squares taped on the real mat (calibration/twin/scene.json, zones.pick and zones.exchange), in the arm frame (metres).
export const ZONES = Object.freeze({ star: twinToArm([0.1125, -0.1635]), exchange: twinToArm([0.4875, -0.1385]) });
export const STAR_H = 0.0134;                                                       // height of a printed piece (scene.json)

const limit = (name, v) => clamp(v, LIMITS[name][0] + 0.05, LIMITS[name][1] - 0.05);
export const clampPose = (q) => Object.fromEntries(JOINTS.map((n) => [n, limit(n, q[n] ?? 0)]));
const mixPose = (a, b, k) => Object.fromEntries(JOINTS.map((n) => [n, lerp(a[n], b[n], k)]));

/**
 * Pose that follows the cursor, as if the visitor steered the arm: the tool tip goes where the cursor is, in the plane of the arm
 * (screen right = forward, screen up = higher). mx, my in [-1, 1] (right and down positive). Inverse kinematics on the real chain.
 */
export function mousePose(mx, my, floorZ = 0) {
  const x = clamp(mx, -1, 1); const y = clamp(my, -1, 1);
  const reach = lerp(0.13, 0.3, (x + 1) / 2); const h = lerp(0.3, 0.03, (y + 1) / 2);
  const r = solveReal([reach, 0, floorZ + h]);
  return clampPose(r.q);
}

/** Waypoints of the grasp: the tool tip goes over the star, down, up with it, over the exchange zone, down. u from 0 to 1. */
export function buildGesture(floorZ = 0) {
  const at = ([x, y], h) => solveReal([x, y, floorZ + h]);
  const pt = (zone, h, u, grip, carry) => { const r = at(zone, h); return { u, q: clampPose(r.q), error: r.error, grip, carry }; };
  const [s, e] = [ZONES.star, ZONES.exchange];
  return Object.freeze([
    { u: 0, q: HERO_POSE, error: 0, grip: 0.8, carry: false },
    pt(s, 0.1, 0.17, 1, false),
    pt(s, STAR_H * 1.1, 0.32, 1, false),
    pt(s, STAR_H * 1.1, 0.39, 0, true),                 // the jaw closes: the star leaves with the tool
    pt(s, 0.1, 0.49, 0, true),
    pt(e, 0.1, 0.865, 0, true),
    pt(e, STAR_H * 1.1, 0.95, 0, true),
    pt(e, STAR_H * 1.1, 1, 1, false),                   // released in the exchange zone
  ]);
}

/** Joint angles (and gripper opening, 0 closed to 1 open) at the moment u of the gesture. */
export function gesturePose(waypoints, u) {
  const t = clamp(u, 0, 1);
  let i = 0; while (i < waypoints.length - 2 && t > waypoints[i + 1].u) i += 1;
  const [a, b] = [waypoints[i], waypoints[i + 1]];
  const k = smooth(0, 1, (t - a.u) / (b.u - a.u));
  return { q: mixPose(a.q, b.q, k), grip: lerp(a.grip, b.grip, k), carry: t >= waypoints[3].u && t < waypoints[7].u };
}

/**
 * Pose and visibility for a scroll position p and a cursor (mx, my).
 * follow: the cursor drives the arm. gesture: the computed grasp. fade: the arm goes to the close-up pose while it fades out.
 * explode: the head only, taken apart. Everything is continuous in p.
 */
export function stateAt(p, mouse, waypoints, floorZ = 0) {
  const [m, g] = [mousePose(mouse[0], mouse[1], floorZ), (u) => gesturePose(waypoints, u)];
  const gestureU = clamp((p - GRASP[0]) / (GRASP[1] - GRASP[0]), 0, 1);
  const g0 = g(gestureU);
  // the cursor lets go little by little as the visitor scrolls, and the arm takes its place in the gesture
  const own = smooth(0.3, GRASP[0], p);
  let q = mixPose(m, g0.q, own);
  if (p > PHASES.gesture[1]) q = mixPose(g(1).q, HEAD_POSE, smooth(PHASES.fade[0], PHASES.fade[1], p));
  return {
    q,
    grip: g0.grip,
    carry: g0.carry && p <= PHASES.gesture[1],
    placed: gestureU >= 1,
    arm: 1 - smooth(PHASES.fade[0] + 0.02, PHASES.fade[1], p),           // visibility of the arm and the table (the head stays)
    explode: smooth(0.87, 0.97, p),
    dim: 1 - DIM * smooth(0.8, 0.88, p) + DIM * smooth(0.93, 0.97, p),   // 1 lit, 1 - DIM in the half dark while the head is looked at, lit again for the labels
    labels: smooth(0.95, 0.995, p),
    stage: stageAt(p),
    phase: phaseOf(p),
  };
}

/** Camera keys: position and target in the scene frame (metres, y up), by scroll position. Filled in by hero3d once the model is placed. */
export function cameraAt(keys, p) {
  let i = 0; while (i < keys.length - 2 && p > keys[i + 1].p) i += 1;
  const [a, b] = [keys[i], keys[i + 1]];
  const k = smooth(0, 1, (p - a.p) / (b.p - a.p));
  return { pos: a.pos.map((v, j) => lerp(v, b.pos[j], k)), target: a.target.map((v, j) => lerp(v, b.target[j], k)), fov: lerp(a.fov, b.fov, k) };
}
