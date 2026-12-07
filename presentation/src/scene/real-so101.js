// The real SO-101 (SO-ARM100 meshes, see public/so101-NOTICE.txt) driven by the real joint chain. Loaded asynchronously.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { SO101 } from './timeline.js';
import { sceneToUrdf, solveReal } from './so101-real.js';

export const SO101_SCALE = 9;                         // scene units per metre: the arm is drawn about 9x bigger than the scene's 10 cm unit
const GRIP_CLOSED = -0.1;                             // rad, jaw closed on a piece
const GRIP_OPEN = 1.1;                                // rad, jaw open

/** @param {string|URL} url  @param {{body: THREE.Material, dark: THREE.Material, jaw: THREE.Material}} mats */
export async function loadRealSo101(url, mats) {
  const gltf = await new GLTFLoader().loadAsync(String(url));
  const urdf = gltf.scene.getObjectByName('so101_urdf');
  if (!urdf) throw new Error('so101.glb: nœud so101_urdf introuvable');
  urdf.traverse((o) => {
    if (!o.isMesh) return;
    const part = o.material.name;                      // the STL name, set by the converter
    o.material = /sts3215/.test(part) ? mats.dark : /moving_jaw/.test(part) ? mats.jaw : mats.body;
    o.castShadow = true; o.receiveShadow = true;
  });
  const node = (name) => { const n = urdf.getObjectByName(name); if (!n) throw new Error(`so101.glb: nœud ${name} manquant`); return n; };
  const rot = Object.fromEntries(['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll', 'gripper'].map((j) => [j, node(`rot_${j}`)]));

  const root = new THREE.Group();                     // scene frame: URDF z (up) -> y, URDF y -> -z, scaled
  const holder = new THREE.Group();
  holder.rotation.x = -Math.PI / 2;
  holder.scale.setScalar(SO101_SCALE);
  holder.add(urdf);
  root.add(holder);
  root.position.set(SO101.base[0], 0, SO101.base[1]);
  root.updateMatrixWorld(true);
  const floor = new THREE.Box3().setFromObject(root).min.y;     // lowest point of the base, at zero pose
  const floorZ = floor / SO101_SCALE;                           // same height in metres, URDF frame
  holder.position.y = -floor;

  return {
    root,
    floorZ,
    update(pose) {
      const [dx, dy, dz] = [pose.tip[0] - SO101.base[0], pose.tip[1], pose.tip[2] - SO101.base[1]];
      const target = sceneToUrdf(dx, dy, dz, SO101_SCALE);
      target[2] += floorZ;
      const { q } = solveReal(target);
      for (const [name, v] of Object.entries(q)) rot[name].rotation.z = v;
      rot.gripper.rotation.z = GRIP_CLOSED + (GRIP_OPEN - GRIP_CLOSED) * Math.min(1, Math.max(0, pose.grip));
    },
  };
}
