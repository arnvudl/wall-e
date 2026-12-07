// Stäubli arm (ROS-Industrial staubli_experimental, Apache-2.0) -> public/romo.glb + src/scene/romo-chain.js.
// The TX2-40 has no free 3D model. We take the TX2-60 meshes (same family and look) and scale them to the TX2-40 reach (515 / 670 mm),
// with the TX2-40 joint limits from Stäubli's data sheet. This is an approximation until the official STEP file is available.
// Run once: `node tools/make-romo.mjs [dir with the STL files]`. The generated files are committed.
import { mkdirSync, readFileSync, writeFileSync, copyFileSync, existsSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { Document, NodeIO } from '@gltf-transform/core';
import { MeshoptSimplifier } from 'meshoptimizer';

const SRC = resolve(process.argv[2] ?? '../robot_control_data/romo_model_src');
if (!existsSync(join(SRC, 'base_link.stl'))) { console.error(`STL introuvables dans ${SRC}`); process.exit(1); }
const SCALE = 515 / 670;                 // TX2-40 reach / TX2-60 reach
const TARGET_TRIS = 1800;
const rad = (d) => (d * Math.PI) / 180;
const SCALED = (v) => v.map((x) => x * SCALE);

// TX2-60 chain (xacro tx2_60_macro), joint limits replaced by TX2-40 data-sheet values (A +-180, B +-125, C +-138, D +-190, E +133.5/-120, F +-270).
const JOINTS = [
  { name: 'joint_1', parent: 'base_link', child: 'link_1', xyz: [0, 0, 0.375], axis: [0, 0, 1], lower: -180, upper: 180 },
  { name: 'joint_2', parent: 'link_1', child: 'link_2', xyz: [0, 0, 0], axis: [0, 1, 0], lower: -125, upper: 125 },
  { name: 'joint_3', parent: 'link_2', child: 'link_3', xyz: [0, 0.02, 0.29], axis: [0, 1, 0], lower: -138, upper: 138 },
  { name: 'joint_4', parent: 'link_3', child: 'link_4', xyz: [0, 0, 0], axis: [0, 0, 1], lower: -190, upper: 190 },
  { name: 'joint_5', parent: 'link_4', child: 'link_5', xyz: [0, 0, 0.31], axis: [0, 1, 0], lower: -120, upper: 133.5 },
  { name: 'joint_6', parent: 'link_5', child: 'link_6', xyz: [0, 0, 0.07], axis: [0, 0, 1], lower: -270, upper: 270 },
];
const LINKS = ['base_link', 'link_1', 'link_2', 'link_3', 'link_4', 'link_5', 'link_6'];

function readStl(file) {
  const b = readFileSync(file);
  const n = b.readUInt32LE(80);
  if (84 + n * 50 !== b.length) throw new Error(`${file}: STL binaire attendu`);
  const key = new Map(); const pos = []; const idx = [];
  for (let i = 0; i < n; i += 1) for (let v = 0; v < 3; v += 1) {
    const o = 96 + i * 50 + v * 12;
    const p = [b.readFloatLE(o) * SCALE, b.readFloatLE(o + 4) * SCALE, b.readFloatLE(o + 8) * SCALE];
    const k = p.map((x) => Math.round(x * 1e7)).join(',');
    if (!key.has(k)) { key.set(k, pos.length / 3); pos.push(...p); }
    idx.push(key.get(k));
  }
  return { pos: new Float32Array(pos), idx: new Uint32Array(idx) };
}

await MeshoptSimplifier.ready;
const doc = new Document();
const buffer = doc.createBuffer();
const scene = doc.createScene('romo');
const stats = [];
function meshFor(name) {
  const { pos, idx } = readStl(join(SRC, `${name}.stl`));
  const [out] = MeshoptSimplifier.simplify(idx, pos, 3, Math.min(idx.length, TARGET_TRIS * 3), 0.003, []);
  const remap = new Map(); const np = []; const ni = [];
  for (const i of out) { if (!remap.has(i)) { remap.set(i, np.length / 3); np.push(pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2]); } ni.push(remap.get(i)); }
  const prim = doc.createPrimitive()
    .setIndices(doc.createAccessor(`${name}-i`).setType('SCALAR').setArray(new Uint16Array(ni)).setBuffer(buffer))
    .setAttribute('POSITION', doc.createAccessor(`${name}-p`).setType('VEC3').setArray(new Float32Array(np)).setBuffer(buffer))
    .setMaterial(doc.createMaterial(name).setBaseColorFactor([0.8, 0.8, 0.82, 1]));
  stats.push(`${name}: ${idx.length / 3} -> ${ni.length / 3} triangles`);
  return doc.createMesh(name).addPrimitive(prim);
}
// joint_<n> (static origin) > rot_<n> (rotated about its axis at run time; axis stored in extras) > link_<child> > mesh
const linkNode = (name) => {
  const node = doc.createNode(`link_${name}`).addChild(doc.createNode(`${name}_v0`).setMesh(meshFor(name)));
  for (const j of JOINTS.filter((x) => x.parent === name)) {
    const jn = doc.createNode(`joint_${j.name}`).setTranslation(SCALED(j.xyz));
    const rot = doc.createNode(`rot_${j.name}`).setExtras({ axis: j.axis });
    rot.addChild(linkNode(j.child));
    jn.addChild(rot);
    node.addChild(jn);
  }
  return node;
};
scene.addChild(doc.createNode('romo_urdf').addChild(linkNode('base_link')));
const glb = await new NodeIO().writeBinary(doc);
writeFileSync('public/romo.glb', glb);
console.log(stats.join('\n'));
console.log(`public/romo.glb : ${(glb.length / 1024).toFixed(0)} Ko`);
copyFileSync(join(SRC, 'LICENSE'), 'public/ROS-Industrial-staubli-LICENSE.txt');
writeFileSync('public/romo-NOTICE.txt',
  'romo.glb est dérivé de ros-industrial/staubli_experimental (Apache 2.0, texte joint), maillages du TX2-60 (links 1 à 4) et du TX60 (links 5 et 6).\n'
  + 'Modifications : maillages simplifiés, mis à l\'échelle 515/670 pour approcher la portée du TX2-40, limites d\'axes du TX2-40.\n'
  + 'APPROXIMATION : ce n\'est pas le modèle officiel du TX2-40 (STEP disponible sur le portail MyStäubli).\n');
const f = (a) => `[${a.map((x) => Number(x.toPrecision(9))).join(', ')}]`;
writeFileSync('src/scene/romo-chain.js',
  '// Generated by tools/make-romo.mjs (TX2-60 chain scaled to the TX2-40 reach, TX2-40 joint limits). Do not edit by hand.\n'
  + `export const ROMO_SCALE = ${SCALE};\n`
  + `export const ROMO_CHAIN = Object.freeze([\n${JOINTS.map((j) => `  Object.freeze({ name: '${j.name}', xyz: ${f(SCALED(j.xyz))}, rpy: [0, 0, 0], axis: ${f(j.axis)}, lower: ${rad(j.lower)}, upper: ${rad(j.upper)} }),`).join('\n')}\n]);\n`);
console.log('src/scene/romo-chain.js écrit');
