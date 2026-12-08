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
  const { STEPS } = await server.ssrLoadModule('/src/site/steps-film.js');
  const waypoints = buildGesture(); const r5 = (x) => Math.round(x * 1e5) / 1e5; const out = [];
  for (const sg of STEPS.segs) for (let i = 0; i < sg.n; i += 1) {
    const p = sg.from + sg.step * i;                       // tag o: opening, s: the six steps, e: the head approached and taken apart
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
