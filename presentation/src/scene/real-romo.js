// The Stäubli arm (approximate TX2-40: scaled TX2-60 meshes, see public/romo-NOTICE.txt) driven by its joint chain.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { ROMO } from './timeline.js';
import { ROMO_ARM_JOINTS, ROMO_TOOL, sceneToRomo, solveRomo } from './romo-real.js';

export const ROMO_SCENE_SCALE = 10;                    // scene units per metre (1 unit = 10 cm, as written in timeline.js)
const OPEN = 0.012;                                     // m, half opening of the two fingers, closed on a piece
const OPEN_MAX = 0.034;

/** @param {string|URL} url  @param {{body: THREE.Material, dark: THREE.Material, jaw: THREE.Material}} mats */
export async function loadRealRomo(url, mats) {
  const gltf = await new GLTFLoader().loadAsync(String(url));
  const urdf = gltf.scene.getObjectByName('romo_urdf');
  if (!urdf) throw new Error('romo.glb: nœud romo_urdf introuvable');
  urdf.traverse((o) => {
    if (!o.isMesh) return;
    o.material = /link_2|link_4|link_6/.test(o.material.name) ? mats.dark : mats.body;       // light body, violet joints
    o.castShadow = true; o.receiveShadow = true;
  });
  const rot = {};
  for (let i = 1; i <= 6; i += 1) {
    const n = urdf.getObjectByName(`rot_joint_${i}`);
    if (!n) throw new Error(`romo.glb: nœud rot_joint_${i} manquant`);
    rot[`joint_${i}`] = { node: n, axis: new THREE.Vector3(...(n.userData.axis ?? [0, 0, 1])) };
  }
  // two simple fingers on the last link (its z axis is the tool direction)
  const fingers = [1, -1].map(() => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(0.008, 0.012, ROMO_TOOL * 0.9), mats.jaw);
    m.castShadow = true; m.position.z = ROMO_TOOL * 0.55;
    rot.joint_6.node.add(m);
    return m;
  });
  const palm = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.02, 0.012), mats.dark);
  palm.position.z = ROMO_TOOL * 0.1; rot.joint_6.node.add(palm);

  const root = new THREE.Group();
  const holder = new THREE.Group();
  holder.rotation.x = -Math.PI / 2;                      // arm frame z (up) -> scene y
  holder.scale.setScalar(ROMO_SCENE_SCALE);
  holder.add(urdf);
  root.add(holder);
  root.position.set(ROMO.base[0], 0, ROMO.base[1]);
  root.updateMatrixWorld(true);
  holder.position.y = -new THREE.Box3().setFromObject(root).min.y;

  return {
    root,
    update(pose) {
      const target = sceneToRomo(pose.tip[0] - ROMO.base[0], pose.tip[1], pose.tip[2] - ROMO.base[1], ROMO_SCENE_SCALE);
      const { q } = solveRomo(target);
      for (const name of ROMO_ARM_JOINTS) rot[name].node.quaternion.setFromAxisAngle(rot[name].axis, q[name]);
      const open = OPEN + (OPEN_MAX - OPEN) * Math.min(1, Math.max(0, pose.grip));
      fingers[0].position.x = open; fingers[1].position.x = -open;
    },
  };
}
