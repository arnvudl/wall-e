// Per-frame data of the Blender film of the six steps: for each of the STEPS.frames scroll positions, the camera (the very keys of src/site/hero3d.js, through cameraAt), the arm
// angles and the star (stateAt of src/site/hero-motion.js, the cursor at rest), the stage of the build, Romo's drop and pose. Written to tools/film-data.json, read by tools/render-cell.py (FILM_DATA).
// Twin frame, metres, z up. The few numbers that come from the loaded 3D models are in tools/film-const.json (window.__hero.filmConst()).
// Run:  node tools/make-film-data.mjs
import { createServer } from 'vite';
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const C = JSON.parse(readFileSync(path.join(ROOT, 'tools', 'film-const.json'), 'utf8'));
const server = await createServer({ configFile: false, root: ROOT, server: { middlewareMode: true }, appType: 'custom', logLevel: 'error' });
try {
  const { stateAt, cameraAt, buildGesture, clamp, smooth, lerp } = await server.ssrLoadModule('/src/site/hero-motion.js');
  const waypoints = buildGesture(); const r5 = (x) => Math.round(x * 1e5) / 1e5; const out = [];
  // Where the pictures go: evenly in the AMOUNT OF MOTION on screen, not evenly in the scroll. The camera swoops and the arm sweep jump 20 to 50 px per picture when the pictures are spread evenly,
  // so they get most of the pictures; the still parts (a held pose) get a floor of them. N pictures, written to src/site/film-positions.json (read by src/site/steps-film.js).
  const N = Number(process.env.FILM_N || 330); const FLOOR = 0.18; const DP = 0.0005; const M = Math.round(1 / DP);
  const meas = (p) => { const st = stateAt(p, [0, 0], waypoints, C.floorZ); const cam = cameraAt(C.camKeys, p); const d = clamp((p - C.romo.drop.from) / (C.romo.drop.to - C.romo.drop.from), 0, 1);
    return { cp: cam.pos, ct: cam.target, fov: cam.fov, q: st.q, ex: st.explode, sg: [st.stage.mat, st.stage.bin, ...st.stage.pieces], dz: C.romo.drop.height * (1 - d) ** 3 }; };
  const mv = []; let prev = meas(0);
  for (let i = 1; i <= M; i += 1) { const m = meas(i * DP); let v = 0;
    v += Math.hypot(...m.cp.map((x, j) => x - prev.cp[j])) * 100 * 0.6 + Math.hypot(...m.ct.map((x, j) => x - prev.ct[j])) * 100 * 1.2 + Math.abs(m.fov - prev.fov) * 4;
    v += Math.max(...Object.keys(m.q).map((n) => Math.abs(m.q[n] - prev.q[n]))) * 180 / Math.PI * 2;
    v += Math.abs(m.ex - prev.ex) * 80 + m.sg.reduce((a, x, j) => a + Math.abs(x - prev.sg[j]), 0) * 25 + Math.abs(m.dz - prev.dz) * 40; mv.push(v); prev = m; }
  const mean = mv.reduce((a, b) => a + b, 0) / mv.length; const cum = [0]; for (const v of mv) cum.push(cum[cum.length - 1] + v + FLOOR * mean);
  const positions = []; let j = 0; for (let k = 0; k < N; k += 1) { const target = (cum[M] * k) / (N - 1); while (j < M && cum[j + 1] < target) j += 1; const fr = (target - cum[j]) / Math.max(1e-9, cum[Math.min(M, j + 1)] - cum[j]); positions.push(r5(Math.min(1, (j + fr) * DP))); }
  writeFileSync(path.join(ROOT, 'src', 'site', 'film-positions.json'), JSON.stringify(positions));
  for (let i = 0; i < positions.length; i += 1) {
    const p = positions[i]; const sg = { tag: 's' };         // one tag: the pictures are s-000, s-001 ...
    const st = stateAt(p, [0, 0], waypoints, C.floorZ); const S = st.stage; const cam = cameraAt(C.camKeys, p);
    const d = clamp((p - C.romo.drop.from) / (C.romo.drop.to - C.romo.drop.from), 0, 1); const k = smooth(0.7, 0.745, p);
    const mode = st.carry ? 'carry' : st.placed ? 'placed' : 'rest';
    out.push({
      tag: sg.tag, idx: i, p: r5(p), arm: r5(st.arm), explode: r5(st.explode), headDim: r5(st.dim), cam: { pos: cam.pos.map(r5), target: cam.target.map(r5), fov: r5(cam.fov) },
      q: Object.fromEntries(Object.entries(st.q).map(([n, v]) => [n, r5(v)])), jaw: r5(st.jaw),
      star: { mode, pos: mode === 'placed' ? C.placed.pos : [0.1372, -0.1466, C.matTop], yaw: mode === 'placed' ? C.placed.yaw : r5(0.4 + (1 - S.pieces[3]) * 4 - C.matYaw) },
      stage: { mat: r5(S.mat), bin: r5(S.bin), pieces: S.pieces.map(r5) },
      romo: { dz: r5(C.romo.drop.height * (1 - d) ** 3), visible: d > 0.0005, joints: Object.fromEntries(Object.keys(C.romo.reach).map((n) => [n, r5(lerp(C.romo.rest[n], C.romo.reach[n], k))])) },
      dim: r5(smooth(0.03, 0.08, p) * (1 - smooth(0.8, 0.88, p))),
    });
  }
  writeFileSync(path.join(ROOT, 'tools', 'film-data.json'), JSON.stringify({ frames: out }));
  console.log('film-data.json', out.length, 'frames');
} finally { await server.close(); }
