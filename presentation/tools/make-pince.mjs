// Designed gripper (FreeCAD STL, millimetres, assembly frame) -> public/pince-v90.glb (metres, assembly frame, light).
// Run once: `node tools/make-pince.mjs path/to/stl-folder`. Parts: SupportFixe, SupportMobile, EmboutFixe_V90_25, EmboutMobile_V90_25.
import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { Document, NodeIO } from '@gltf-transform/core';
import { MeshoptSimplifier } from 'meshoptimizer';

const SRC = resolve(process.argv[2] ?? '../../OpenBot/Shared/Transfers/pinces-stl');
const PARTS = { support_fixe: 'SupportFixe', support_mobile: 'SupportMobile', embout_fixe: 'EmboutFixe_V90_25', embout_mobile: 'EmboutMobile_V90_25' };
const TARGET_TRIS = 4000;

function readStl(file) {
  const b = readFileSync(file);
  const n = b.readUInt32LE(80);
  const key = new Map(); const pos = []; const idx = [];
  for (let i = 0; i < n; i += 1) for (let v = 0; v < 3; v += 1) {
    const o = 96 + i * 50 + v * 12;
    const p = [b.readFloatLE(o) / 1000, b.readFloatLE(o + 4) / 1000, b.readFloatLE(o + 8) / 1000];
    const k = p.map((x) => Math.round(x * 1e7)).join(',');
    if (!key.has(k)) { key.set(k, pos.length / 3); pos.push(...p); }
    idx.push(key.get(k));
  }
  return { pos: new Float32Array(pos), idx: new Uint32Array(idx) };
}

await MeshoptSimplifier.ready;
const doc = new Document(); const buffer = doc.createBuffer(); const scene = doc.createScene('pince');
for (const [name, file] of Object.entries(PARTS)) {
  const { pos, idx } = readStl(join(SRC, `${file}.stl`));
  const [out] = MeshoptSimplifier.simplify(idx, pos, 3, Math.min(idx.length, TARGET_TRIS * 3), 0.0008, []);
  const remap = new Map(); const np = []; const ni = [];
  for (const i of out) { if (!remap.has(i)) { remap.set(i, np.length / 3); np.push(pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2]); } ni.push(remap.get(i)); }
  const prim = doc.createPrimitive()
    .setIndices(doc.createAccessor(`${name}-i`).setType('SCALAR').setArray(new Uint16Array(ni)).setBuffer(buffer))
    .setAttribute('POSITION', doc.createAccessor(`${name}-p`).setType('VEC3').setArray(new Float32Array(np)).setBuffer(buffer))
    .setMaterial(doc.createMaterial(name));
  scene.addChild(doc.createNode(name).setMesh(doc.createMesh(name).addPrimitive(prim)));
  console.log(`${name}: ${idx.length / 3} -> ${ni.length / 3} triangles`);
}
await new NodeIO().write('public/pince-v90.glb', doc);
