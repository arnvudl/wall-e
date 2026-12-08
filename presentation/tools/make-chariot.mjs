// Slims the GLB of Romo's cart exported by Blender (tools/render-cell.py with CART_GLB) -> public/romo-chariot.glb.
// Run: node tools/make-chariot.mjs   (input tools/_out/chariot-raw.glb). Joins the meshes by material, welds, quantizes (KHR_mesh_quantization, read natively by three.js).
import { NodeIO } from '@gltf-transform/core';
import { KHRMeshQuantization } from '@gltf-transform/extensions';
import { dedup, join, prune, quantize, weld, flatten, simplify } from '@gltf-transform/functions';
import { MeshoptSimplifier } from 'meshoptimizer';

const io = new NodeIO().registerExtensions([KHRMeshQuantization]);
const doc = await io.read('tools/_out/chariot-raw.glb');
await MeshoptSimplifier.ready;
await doc.transform(flatten(), join({ keepNamed: false }), weld(), simplify({ simplifier: MeshoptSimplifier, ratio: 0.5, error: 0.0005 }), dedup(), prune(), quantize({ quantizePosition: 14, quantizeNormal: 10 }));
await io.write('public/romo-chariot.glb', doc);
for (const m of doc.getRoot().listMaterials()) console.log(m.getName(), m.getBaseColorFactor().map((v) => +v.toFixed(3)), m.getMetallicFactor(), m.getRoughnessFactor());
console.log('meshes', doc.getRoot().listMeshes().length);
