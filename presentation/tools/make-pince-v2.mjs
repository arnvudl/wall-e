// Corrects the gripper model after the photos of 2026-12-08 (IMG_9373, 9374, 9375): public/pince-v90.glb from tools/assets/pince-v90-base.glb (the first model).
// What the photos show and the first model did not: the MOVING jaw ends in a flat plate with a SQUARE hole (the fixed jaw keeps its V plate), and every plate is held by
// two stainless screws; the hub of the moving jaw carries four. Fingers and holes in the fingers were already right.
// Run: node tools/make-pince-v2.mjs     (no argument: the base model and the output are fixed)
// Frames (assembly frame of the CAD, millimetres): each plate has a local frame (a1 = across the plate along the jaw opening, a2 = its thickness, y = its width), found
// by principal axes of the original mesh; the moving plate is the same part as the fixed one, mirrored. Screw positions are measured on the holes of the fixed plate.
import { Document, NodeIO } from '@gltf-transform/core';

const FRAMES = {
  embout_fixe: { c: [173.903, 0.864, 0.275], V: [[-0.4824, 0.0458, -0.8747], [0.8752, -0.0165, -0.4835], [0.0365, 0.9988, 0.0321]] },
  embout_mobile: { c: [221.788, -2.172, 43.889], V: [[0.8518, -0.0479, 0.5217], [0.5226, 0.0083, -0.8525], [0.0365, 0.9988, 0.0321]] },
};
const PLATE = { a1: [-18.25, 6.3], a2: [1.6, 6.8], y: [-12.5, 12.5] };       // the plate of the V embout (the V notch is cut in its outline at the low a1 end)
const TAB = { a1: [-3.4, 2.5], a2: [-5.31, 1.6], y: [-7.2, 7.2] };           // the foot that goes into the end of the finger
const HOLE = { a1: [-13.5, -4.5], y: [-4.5, 4.5], floor: 2.8 };              // the square hole of the moving jaw's plate (9 x 9 mm, 4 mm deep)
const SCREW = { a1: 0.5, y: [-5.5, 5.5], r: 2.4, socket: 1.4 };              // two screws per plate, measured on the counterbores of the fixed plate
const HUB = { center: [158, 78], radius: 4.5, yface: 23.1 };                // four screws round the servo hub of the moving support (x, z; face at the largest y)

const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const norm = (a) => { const l = Math.hypot(...a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };

/** Triangle soup builder: each face gets its own vertices (flat shading), wound so that the normal points along `out`. */
function soup() {
  const pos = []; const idx = [];
  const tri = (p, q, r, out) => {
    let [a, b, c] = [p, q, r];
    if (dot(cross(sub(b, a), sub(c, a)), out) < 0) [b, c] = [c, b];
    const n = pos.length / 3; pos.push(...a, ...b, ...c); idx.push(n, n + 1, n + 2);
  };
  return { tri, quad: (p, q, r, s, out) => { tri(p, q, r, out); tri(p, r, s, out); }, pos, idx };
}

/** A box given in a local frame (lo, hi on the three local axes), turned into the assembly frame by `to` (local point -> mm, local vector -> mm direction). */
function box(S, to, lo, hi) {
  const P = (i, j, k) => to.p([[lo[0], hi[0]][i], [lo[1], hi[1]][j], [lo[2], hi[2]][k]]);
  const faces = [[[0, 0, 0], [0, 1, 0], [0, 1, 1], [0, 0, 1], [-1, 0, 0]], [[1, 0, 0], [1, 1, 0], [1, 1, 1], [1, 0, 1], [1, 0, 0]],
    [[0, 0, 0], [1, 0, 0], [1, 0, 1], [0, 0, 1], [0, -1, 0]], [[0, 1, 0], [1, 1, 0], [1, 1, 1], [0, 1, 1], [0, 1, 0]],
    [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, -1]], [[0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1], [0, 0, 1]]];
  for (const f of faces) S.quad(P(...f[0]), P(...f[1]), P(...f[2]), P(...f[3]), to.v(f[4]));
}

/** A stainless screw head with a hexagon socket: axis w from the point `base` (mm, assembly) going out by `h`. */
function screwHead(S, base, axis, r, h, rs) {
  const w = norm(axis); const u = norm(cross(w, Math.abs(w[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0])); const v = cross(w, u);
  const at = (x, y, z) => [base[0] + u[0] * x + v[0] * y + w[0] * z, base[1] + u[1] * x + v[1] * y + w[1] * z, base[2] + u[2] * x + v[2] * y + w[2] * z];
  const N = 24; const C = (i, z) => at(r * Math.cos((2 * Math.PI * i) / N), r * Math.sin((2 * Math.PI * i) / N), z);
  const H = (k, z) => at(rs * Math.cos((2 * Math.PI * k) / 6), rs * Math.sin((2 * Math.PI * k) / 6), z);
  const depth = h * 0.55;
  for (let i = 0; i < N; i += 1) {                                            // side
    const [a, b] = [(2 * Math.PI * i) / N, (2 * Math.PI * (i + 1)) / N]; const m = (a + b) / 2;
    S.quad(C(i, 0), C(i + 1, 0), C(i + 1, h), C(i, h), [u[0] * Math.cos(m) + v[0] * Math.sin(m), u[1] * Math.cos(m) + v[1] * Math.sin(m), u[2] * Math.cos(m) + v[2] * Math.sin(m)]);
  }
  for (let k = 0; k < 6; k += 1) {                                            // top face between the circle and the hexagon, one sector per hexagon side
    for (let i = 4 * k; i < 4 * k + 4; i += 1) S.tri(H(k, h), C(i, h), C(i + 1, h), w);
    S.tri(H(k, h), C(4 * k + 4, h), H(k + 1, h), w);
    const mid = [(Math.cos((2 * Math.PI * k) / 6) + Math.cos((2 * Math.PI * (k + 1)) / 6)) / 2, (Math.sin((2 * Math.PI * k) / 6) + Math.sin((2 * Math.PI * (k + 1)) / 6)) / 2];
    S.quad(H(k, h), H(k + 1, h), H(k + 1, h - depth), H(k, h - depth), [-(u[0] * mid[0] + v[0] * mid[1]), -(u[1] * mid[0] + v[1] * mid[1]), -(u[2] * mid[0] + v[2] * mid[1])]);   // socket wall
    S.tri(at(0, 0, h - depth), H(k, h - depth), H(k + 1, h - depth), w);       // socket floor
  }
}

const io = new NodeIO();
const doc = await io.read('tools/assets/pince-v90-base.glb');
const root = doc.getRoot(); const buffer = root.listBuffers()[0]; const scene = root.listScenes()[0];
const nodeOf = (n) => root.listNodes().find((x) => x.getName() === n);
const frameOf = (name) => {
  const { c, V } = FRAMES[name];
  return { p: ([a, b, d]) => [c[0] + a * V[0][0] + b * V[1][0] + d * V[2][0], c[1] + a * V[0][1] + b * V[1][1] + d * V[2][1], c[2] + a * V[0][2] + b * V[1][2] + d * V[2][2]],
    v: ([a, b, d]) => [a * V[0][0] + b * V[1][0] + d * V[2][0], a * V[0][1] + b * V[1][1] + d * V[2][1], a * V[0][2] + b * V[1][2] + d * V[2][2]] };
};
const toMesh = (name, S, material) => {
  const m = (a) => a.map((x) => x * 0.001);
  const pos = new Float32Array(S.pos.map((x) => x * 0.001));
  const prim = doc.createPrimitive()
    .setIndices(doc.createAccessor(`${name}-i`).setType('SCALAR').setArray(new Uint16Array(S.idx)).setBuffer(buffer))
    .setAttribute('POSITION', doc.createAccessor(`${name}-p`).setType('VEC3').setArray(pos).setBuffer(buffer)).setMaterial(material);
  void m;
  return doc.createMesh(name).addPrimitive(prim);
};

// 1) the moving jaw's plate: flat, with a square hole, in the frame of the old plate
{
  const to = frameOf('embout_mobile'); const S = soup(); const [a0, a1] = PLATE.a1; const [h0, h1] = HOLE.a1; const [y0, y1] = PLATE.y; const [b0, b1] = PLATE.a2; const [hy0, hy1] = HOLE.y;
  box(S, to, [a0, b0, y0], [h0, b1, y1]); box(S, to, [h1, b0, y0], [a1, b1, y1]);
  box(S, to, [h0, b0, y0], [h1, b1, hy0]); box(S, to, [h0, b0, hy1], [h1, b1, y1]);
  box(S, to, [h0, b0, hy0], [h1, HOLE.floor, hy1]);
  box(S, to, [TAB.a1[0], TAB.a2[0], TAB.y[0]], [TAB.a1[1], TAB.a2[1], TAB.y[1]]);
  const node = nodeOf('embout_mobile'); const old = node.getMesh(); const material = old.listPrimitives()[0].getMaterial();
  const mesh = toMesh('embout_mobile', S, material); node.setMesh(mesh);
  for (const p of old.listPrimitives()) { p.getIndices()?.dispose(); p.getAttribute('POSITION')?.dispose(); p.getAttribute('NORMAL')?.dispose(); p.dispose(); }
  old.dispose();
}

// 2) the screws (stainless: the page gives them their own material), as separate nodes next to their part
const steel = doc.createMaterial('vis');
for (const name of ['embout_fixe', 'embout_mobile']) {
  const to = frameOf(name); const S = soup(); const front = to.v([0, 1, 0]);
  for (const y of SCREW.y) {
    const base = to.p([SCREW.a1, name === 'embout_fixe' ? PLATE.a2[1] - 1.9 : PLATE.a2[1], y]);   // the fixed plate has counterbores: the head sits in them
    screwHead(S, base, front, SCREW.r, name === 'embout_fixe' ? 1.7 : 1.5, SCREW.socket);
  }
  scene.addChild(doc.createNode(`vis_${name}`).setMesh(toMesh(`vis_${name}`, S, steel)));
}
{
  const S = soup();
  for (let k = 0; k < 4; k += 1) {
    const a = Math.PI / 4 + (k * Math.PI) / 2;
    screwHead(S, [HUB.center[0] + HUB.radius * Math.cos(a), HUB.yface - 0.2, HUB.center[1] + HUB.radius * Math.sin(a)], [0, 1, 0], 1.9, 1.5, 1.1);
  }
  scene.addChild(doc.createNode('vis_support_mobile').setMesh(toMesh('vis_support_mobile', S, steel)));
}
await io.write('public/pince-v90.glb', doc);
console.log('written public/pince-v90.glb');
