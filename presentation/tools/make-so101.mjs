// URDF + STL (SO-ARM100, Apache-2.0) -> public/so101.glb (light, flat-shaded) + src/scene/so101-chain.js (joint table).
// Run once: `node tools/make-so101.mjs [path/to/SO101]`. The generated files are committed; Node is only needed to regenerate them.
import { mkdirSync, readFileSync, writeFileSync, copyFileSync, existsSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { Document, NodeIO } from '@gltf-transform/core';
import { MeshoptSimplifier } from 'meshoptimizer';

const SRC = resolve(process.argv[2] ?? '../robot_control_data/so101_model_src/SO-ARM100/Simulation/SO101');
const URDF = join(SRC, 'so101_new_calib.urdf');
if (!existsSync(URDF)) { console.error(`Source introuvable : ${URDF}\nLe site garde alors le bras simplifié.`); process.exit(1); }
const TARGET_TRIS = 2500;            // per unique part, then the error bound decides

const xml = readFileSync(URDF, 'utf8');
const attr = (s, k) => (s.match(new RegExp(`${k}="([^"]*)"`)) ?? [])[1];
const nums = (s) => (s ? s.trim().split(/\s+/).map(Number) : [0, 0, 0]);
const tags = (s, name) => [...s.matchAll(new RegExp(String.raw`<${name}\b[^>]*?(?:/>|>[\s\S]*?</${name}>)`, 'g'))].map((m) => m[0]);

const links = tags(xml, 'link').map((s) => ({
  name: attr(s, 'name'),
  visuals: tags(s, 'visual').map((v) => ({
    mesh: attr(v.match(/<mesh[^>]*>/)[0], 'filename').split('/').pop(),
    xyz: nums(attr((v.match(/<origin[^>]*>/) ?? [''])[0], 'xyz')), rpy: nums(attr((v.match(/<origin[^>]*>/) ?? [''])[0], 'rpy')),
  })),
}));
const joints = tags(xml, 'joint').filter((s) => /<parent/.test(s)).map((s) => {
  const org = (s.match(/<origin[^>]*>/) ?? [''])[0];
  const lim = (s.match(/<limit[^>]*>/) ?? [''])[0];
  return {
    name: attr(s, 'name'), type: attr(s, 'type'),
    parent: attr(s.match(/<parent[^>]*>/)[0], 'link'), child: attr(s.match(/<child[^>]*>/)[0], 'link'),
    xyz: nums(attr(org, 'xyz')), rpy: nums(attr(org, 'rpy')),
    lower: lim ? Number(attr(lim, 'lower')) : null, upper: lim ? Number(attr(lim, 'upper')) : null,
  };
});

function quat([r, p, y]) {                                   // URDF: R = Rz(y) Ry(p) Rx(r)
  const [cr, sr, cp, sp, cy, sy] = [Math.cos(r / 2), Math.sin(r / 2), Math.cos(p / 2), Math.sin(p / 2), Math.cos(y / 2), Math.sin(y / 2)];
  return [sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy];
}

function readStl(file) {
  const b = readFileSync(file);
  const n = b.readUInt32LE(80);
  if (84 + n * 50 !== b.length) throw new Error(`${file}: STL binaire attendu`);
  const key = new Map(); const pos = []; const idx = [];
  for (let i = 0; i < n; i += 1) for (let v = 0; v < 3; v += 1) {
    const o = 96 + i * 50 + v * 12;
    const p = [b.readFloatLE(o), b.readFloatLE(o + 4), b.readFloatLE(o + 8)];
    const k = p.map((x) => Math.round(x * 1e7)).join(',');
    if (!key.has(k)) { key.set(k, pos.length / 3); pos.push(...p); }
    idx.push(key.get(k));
  }
  return { pos: new Float32Array(pos), idx: new Uint32Array(idx) };
}

await MeshoptSimplifier.ready;
const doc = new Document();
const buffer = doc.createBuffer();
const scene = doc.createScene('so101');
const meshes = new Map();
const stats = [];
function meshFor(file) {
  if (meshes.has(file)) return meshes.get(file);
  const { pos, idx } = readStl(join(SRC, 'assets', file));
  const target = Math.min(idx.length, TARGET_TRIS * 3);
  const [out] = MeshoptSimplifier.simplify(idx, pos, 3, target, 0.004, []);
  const [remap] = [new Map()];
  const np = []; const ni = [];
  for (const i of out) { if (!remap.has(i)) { remap.set(i, np.length / 3); np.push(pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2]); } ni.push(remap.get(i)); }
  const name = file.replace(/\.stl$/i, '');
  const prim = doc.createPrimitive()
    .setIndices(doc.createAccessor(`${name}-i`).setType('SCALAR').setArray(new Uint16Array(ni)).setBuffer(buffer))
    .setAttribute('POSITION', doc.createAccessor(`${name}-p`).setType('VEC3').setArray(new Float32Array(np)).setBuffer(buffer))
    .setMaterial(doc.createMaterial(name).setBaseColorFactor([0.7, 0.7, 0.72, 1]).setRoughnessFactor(0.6).setMetallicFactor(0.1));
  const mesh = doc.createMesh(name).addPrimitive(prim);
  stats.push(`${name}: ${idx.length / 3} -> ${ni.length / 3} triangles`);
  meshes.set(file, mesh);
  return mesh;
}

// Hierarchy: joint_<j> (static origin) > rot_<j> (rotated about local z at run time) > link_<child> > visuals.
const linkNode = (name) => {
  const link = links.find((l) => l.name === name);
  const node = doc.createNode(`link_${name}`);
  link.visuals.forEach((v, i) => node.addChild(doc.createNode(`${name}_v${i}`).setMesh(meshFor(v.mesh)).setTranslation(v.xyz).setRotation(quat(v.rpy))));
  for (const j of joints.filter((x) => x.parent === name)) {
    const jn = doc.createNode(`joint_${j.name}`).setTranslation(j.xyz).setRotation(quat(j.rpy));
    const rot = doc.createNode(`rot_${j.name}`);
    rot.addChild(linkNode(j.child));
    jn.addChild(rot);
    node.addChild(jn);
  }
  return node;
};
const childSet = new Set(joints.map((j) => j.child));
const rootName = links.find((l) => !childSet.has(l.name)).name;
const root = doc.createNode('so101_urdf').addChild(linkNode(rootName));       // URDF frame: x forward, y left, z up (metres)
scene.addChild(root);

const io = new NodeIO();
const glb = await io.writeBinary(doc);
mkdirSync('public', { recursive: true });
writeFileSync('public/so101.glb', glb);
console.log(stats.join('\n'));
console.log(`public/so101.glb : ${(glb.length / 1024).toFixed(0)} Ko`);

copyFileSync(resolve(SRC, '../../LICENSE'), 'public/SO-ARM100-LICENSE.txt');
writeFileSync('public/so101-NOTICE.txt',
  'so101.glb est dérivé du projet SO-ARM100 (TheRobotStudio / HuggingFace, licence Apache 2.0, texte joint).\n'
  + 'Modifications : maillages STL simplifiés et réunis dans un fichier glTF binaire, arbre articulaire repris de so101_new_calib.urdf.\n'
  + 'Les pinces agrandies de notre matériel ne sont pas dans ce modèle : c\'est la pince standard.\n');

const f = (a) => `[${a.map((x) => Number(x.toPrecision(9))).join(', ')}]`;
const rev = joints.filter((j) => j.type === 'revolute');
writeFileSync('src/scene/so101-chain.js',
  '// Generated by tools/make-so101.mjs from so101_new_calib.urdf (SO-ARM100, Apache-2.0). Do not edit by hand.\n'
  + `export const SO101_CHAIN = Object.freeze([\n${joints.map((j) => `  Object.freeze({ name: '${j.name}', type: '${j.type}', xyz: ${f(j.xyz)}, rpy: ${f(j.rpy)}, lower: ${j.lower}, upper: ${j.upper} }),`).join('\n')}\n]);\n`
  + `export const SO101_ACTIVE = Object.freeze([${rev.map((j) => `'${j.name}'`).join(', ')}]);\n`);
console.log('src/scene/so101-chain.js écrit');
