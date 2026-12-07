// Gate 3: the SO-101 as the hero of the home page, in real time (Three.js). The real GLB, the V gripper of the team, the real mat of the twin,
// a studio HDRI (Poly Haven, CC0, public/env/NOTICE.txt) for the light, ACES.
// It follows the cursor, then the scroll plays its grasp, the arm fades out and its head (wrist and gripper) comes apart with short labels.
// Loaded only on the home page, when the visitor is about to reach the section. With reduced motion (or no WebGL) it draws one still frame.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { HDRLoader } from 'three/examples/jsm/loaders/HDRLoader.js';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { forward } from '../scene/so101-real.js';
import { buildGesture, stateAt, cameraAt, clamp, smooth, ZONES, STAR_H, HEAD_POSE, TWIN_BASE, twinToArm } from './hero-motion.js';
import cell from './cell-twin.json';

gsap.registerPlugin(ScrollTrigger);

const WHITE = 0xe2dfd7; const DARK = 0x0b0b0e; const BLACK = 0x060607; const GREEN = 0x1d6a47; const SALMON = 0xffc3a3; const MAT_GREEN = 0x0e3a2c;
const HEAD_MESHES = ['wrist_link_v0', 'wrist_link_v1', 'gripper_link_v0'];
const STOCK_JAW = 'gripper_link_v1';                          // the stock fixed jaw (wrist_roll_follower): the V gripper of the team replaces it, both would overlap
// V gripper mounting, ESTIMATED on photos (same numbers as tools/render-cell.py): tip of the fixed jaw on the tool point, jaw slanted by 36.5 degrees.
const E_F = new THREE.Vector3(0.1796, 0, 0.004); const T_TOOL = new THREE.Vector3(-0.0079, 0, -0.088); const ALPHA = THREE.MathUtils.degToRad(36.5);
// the labels of the taken-apart head: node, text, offset along the tool axis (a) and across the arm plane (s), in metres
const EXPLODE = [
  { id: 'wrist_link_v0', text: 'Moteur du poignet', a: -0.075, s: 0.085 },
  { id: 'wrist_link_v1', text: 'Support du poignet', a: -0.085, s: -0.02 },
  { id: 'gripper_link_v0', text: 'Moteur de la pince', a: -0.02, s: -0.085 },
  { id: 'support_fixe', text: 'Pince : support fixe', a: 0.075, s: 0.075 },
  { id: 'embout_fixe', text: 'Embout fixe, en V', a: 0.12, s: 0.07 },
  { id: 'support_mobile', text: 'Pince : support mobile', a: 0.075, s: -0.075 },
  { id: 'embout_mobile', text: 'Embout mobile, en V', a: 0.12, s: -0.07 },
];

const EXPLODE_SCALE = 0.85;
const PUPPY = { k: 16, c: 4.2 };                              // spring stiffness and damping of the cursor follower (damping ratio about 0.52)
export class HeroUnavailable extends Error {}

// The cell as measured in the twin (calibration/twin/scene.json, twin frame, metres): table, printed mat (texture drawn by tools/make-mat.py:
// grid, tapes, the four ArUco, protractors) and the cardboard bin for the rejected pieces.
const MAT = { x0: cell.mat.x[0], x1: cell.mat.x[1], y0: cell.mat.y[0], y1: cell.mat.y[1] };

function starGeometry() {
  const r = 0.0159; const k = 0.382; const s = new THREE.Shape();
  for (let i = 0; i < 10; i += 1) { const rad = i % 2 === 0 ? r : r * k; const a = Math.PI / 2 + i * Math.PI / 5; const [x, y] = [rad * Math.cos(a), rad * Math.sin(a)]; if (i === 0) s.moveTo(x, y); else s.lineTo(x, y); }
  const geo = new THREE.ExtrudeGeometry(s, { depth: STAR_H, bevelEnabled: true, bevelSize: 0.0005, bevelThickness: 0.0005, bevelSegments: 1 });
  geo.rotateX(-Math.PI / 2); return geo;                          // lies flat, extruded upwards
}

export async function mountHero(section, { reduced = false } = {}) {
  const stage = section.querySelector('.robot-stage'); const canvas = section.querySelector('canvas');
  const caps = [...section.querySelectorAll('[data-cap]')]; const tagsBox = section.querySelector('.robot-tags');
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'high-performance' }); } catch { throw new HeroUnavailable('webgl'); }
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05; renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap; renderer.setClearColor(0x000000, 0);

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environmentIntensity = 0.9;
  const hdr = await new HDRLoader().loadAsync(String(new URL('env/studio_small_09_1k.hdr', document.baseURI))).catch(() => null);   // real studio light (CC0)
  if (hdr) { hdr.mapping = THREE.EquirectangularReflectionMapping; scene.environment = pmrem.fromEquirectangular(hdr).texture; hdr.dispose(); }
  else { scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture; scene.environmentIntensity = 0.75; }                 // fallback: studio built in code
  pmrem.dispose();
  const key = new THREE.DirectionalLight(0xfff4e6, 2.6); key.position.set(0.5, 1.1, 0.7); key.castShadow = true;
  Object.assign(key.shadow.camera, { left: -0.5, right: 0.5, top: 0.5, bottom: -0.5, near: 0.2, far: 3 }); key.shadow.mapSize.set(2048, 2048); key.shadow.radius = 5; key.shadow.bias = -0.0006; key.shadow.normalBias = 0.004;
  const rim = new THREE.DirectionalLight(SALMON, 1.6); rim.position.set(-0.6, 0.5, -0.9);
  scene.add(key, key.target, rim);
  const camera = new THREE.PerspectiveCamera(30, 1, 0.02, 8);

  // --- materials: the arm and the head have their own, so the arm can fade while the head stays
  const std = (color, rough, extra = {}) => new THREE.MeshPhysicalMaterial({ color, roughness: rough, metalness: 0, ...extra });
  const M = {
    whiteArm: std(WHITE, 0.6), darkArm: std(DARK, 0.5), whiteHead: std(WHITE, 0.6), darkHead: std(DARK, 0.5), black: std(BLACK, 0.45, { clearcoat: 0.2, clearcoatRoughness: 0.5 }),
    wire: std(0x8e0d0a, 0.32, { clearcoat: 0.4 }), matt: new THREE.MeshStandardMaterial({ roughness: 0.82, metalness: 0, color: 0xffffff }),
    table: std(0x4d4841, 0.9), matEdge: std(0x0e2e26, 0.8), card: std(0xcfc8c0, 0.9), clampBlack: std(0x0c0c0e, 0.45), clampRed: std(0xc2121a, 0.4),
    star: std(GREEN, 0.5), ring: new THREE.MeshBasicMaterial({ color: SALMON, transparent: true }),
    shadow: new THREE.ShadowMaterial({ opacity: 0.5 }),
  };
  const headMats = [[M.whiteHead, M.whiteHead.color.clone()], [M.darkHead, M.darkHead.color.clone()], [M.black, M.black.color.clone()]];   // dimmed in the half dark
  const fading = [M.clampBlack, M.clampRed, M.whiteArm, M.darkArm, M.wire, M.matt, M.star, M.ring, M.shadow, M.table, M.matEdge, M.card];
  const baseOpacity = new Map([[M.shadow, 0.5]]);

  // --- the arm
  const load = new GLTFLoader();
  const [armGltf, gripGltf, matTex] = await Promise.all([load.loadAsync(String(new URL('so101.glb', document.baseURI))), load.loadAsync(String(new URL('pince-v90.glb', document.baseURI))),
    new THREE.TextureLoader().loadAsync(String(new URL('cell/tapis.png', document.baseURI)))]);
  matTex.colorSpace = THREE.SRGBColorSpace; matTex.anisotropy = 8; M.matt.map = matTex;
  const urdf = armGltf.scene.getObjectByName('so101_urdf');
  const holder = new THREE.Group(); holder.rotation.x = -Math.PI / 2; holder.add(urdf);          // URDF z up -> scene y up
  const world = new THREE.Group(); scene.add(world); world.add(holder);
  const armMeshes = []; const headParts = new Map();
  urdf.traverse((o) => {
    if (!o.isMesh) return;
    const part = o.material?.name ?? ''; const isHead = HEAD_MESHES.includes(o.name);
    if (/moving_jaw/.test(part) || o.name === STOCK_JAW) { o.visible = false; o.userData.jaw = true; return; }            // the V gripper replaces the stock jaws
    const dark = /sts3215/.test(part);
    o.material = isHead ? (dark ? M.darkHead : M.whiteHead) : (dark ? M.darkArm : M.whiteArm);
    o.castShadow = true; o.receiveShadow = true; o.geometry.computeVertexNormals();
    if (isHead) headParts.set(o.name, o); else armMeshes.push(o);
  });
  const node = (n) => urdf.getObjectByName(n);
  const rot = Object.fromEntries(['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll'].map((n) => [n, node(`rot_${n}`)]));
  const setPose = (q) => { for (const [n, v] of Object.entries(q)) rot[n].rotation.z = v; };
  const link = node('link_gripper_link');
  const grip = new THREE.Group(); grip.matrixAutoUpdate = false;
  grip.matrix.copy(new THREE.Matrix4().makeTranslation(T_TOOL.x, T_TOOL.y, T_TOOL.z).multiply(new THREE.Matrix4().makeRotationY(ALPHA)).multiply(new THREE.Matrix4().makeTranslation(-E_F.x, -E_F.y, -E_F.z)));
  link.add(grip);
  for (const id of ['support_fixe', 'embout_fixe', 'support_mobile', 'embout_mobile']) {
    const m = gripGltf.scene.getObjectByName(id).clone(); m.traverse((o) => { if (o.isMesh) { o.material = M.black; o.castShadow = true; o.geometry.computeVertexNormals(); } });
    grip.add(m); headParts.set(id, m);
  }
  // the lowest point of the base at zero pose is the table
  setPose({ shoulder_pan: 0, shoulder_lift: 0, elbow_flex: 0, wrist_flex: 0, wrist_roll: 0 }); world.updateMatrixWorld(true);
  const floorZ = new THREE.Box3().setFromObject(holder).min.y;
  holder.position.y = -floorZ;
  const toWorld = (u) => holder.localToWorld(new THREE.Vector3(u[0], u[1], u[2]));

  // --- table, mat, shadow, star
  let clampGroup = null;
  const mat = new THREE.Group();                                                          // the twin frame: x right, y up on the top view; here z = -y
  const slab = (mx0, mx1, my0, my1, y0, y1, material, cast = false) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(mx1 - mx0, y1 - y0, my1 - my0), material);
    m.position.set((mx0 + mx1) / 2, (y0 + y1) / 2, -(my0 + my1) / 2); m.receiveShadow = true; m.castShadow = cast; mat.add(m); return m;
  };
  slab(-0.14, 0.7, -0.54, 0.22, -0.03, -0.0004, M.table);      // the table (cell-twin.json gives its full size; only the part round the mat is drawn)                    // table top
  slab(MAT.x0, MAT.x1, MAT.y0, MAT.y1, -0.0004, 0.002, M.matEdge);                                                           // thickness of the mat
  const matPlane = new THREE.Mesh(new THREE.PlaneGeometry(MAT.x1 - MAT.x0, MAT.y1 - MAT.y0), M.matt);
  matPlane.rotation.x = -Math.PI / 2; matPlane.receiveShadow = true; matPlane.position.set((MAT.x0 + MAT.x1) / 2, 0.0021, -(MAT.y0 + MAT.y1) / 2); mat.add(matPlane);
  { const bx = cell.box; const w = bx.wall; const [x0, x1] = bx.x; const [y0, y1] = bx.y;               // the bin: floor and four walls
    slab(x0, x1, y0, y1, 0.002, 0.002 + w, M.card, true); slab(x0, x1, y0, y0 + w, 0.002, bx.height, M.card, true); slab(x0, x1, y1 - w, y1, 0.002, bx.height, M.card, true);
    slab(x0, x0 + w, y0, y1, 0.002, bx.height, M.card, true); slab(x1 - w, x1, y0, y1, 0.002, bx.height, M.card, true); }
  const [ox, oy] = twinToArm([0, 0]); mat.position.set(ox, 0, -oy); mat.rotation.y = -TWIN_BASE.yaw; world.add(mat);       // twin frame -> arm frame
  // the quick clamp that holds the base on the table (red handle, black jaw), as on the photos; stylised, its place is estimated
  { const c = new THREE.Group(); const part = (g, m, x, y, z) => { const o = new THREE.Mesh(g, m); o.position.set(x, y, z); o.castShadow = true; o.receiveShadow = true; c.add(o); return o; };
    part(new THREE.BoxGeometry(0.034, 0.01, 0.03), M.clampBlack, 0, 0.019, 0);                           // jaw on the foot of the base
    part(new THREE.CylinderGeometry(0.0045, 0.0045, 0.03, 12), M.clampBlack, 0, 0.039, 0);                // screw
    part(new THREE.CylinderGeometry(0.0055, 0.0055, 0.055, 12), M.clampRed, 0, 0.056, 0).rotation.x = Math.PI / 2;   // T handle
    c.position.set(-0.03, 0, 0.062); world.add(c); clampGroup = c; }
  const ground = new THREE.Mesh(new THREE.CircleGeometry(1.6, 48), M.shadow); ground.rotation.x = -Math.PI / 2; ground.position.y = -0.03; ground.receiveShadow = true; world.add(ground);
  const star = new THREE.Mesh(starGeometry(), M.star); star.castShadow = true; star.receiveShadow = true; world.add(star);
  const ring = new THREE.Mesh(new THREE.TorusGeometry(0.0285, 0.0007, 8, 64), M.ring); ring.rotation.x = Math.PI / 2; world.add(ring);
  const MAT_TOP = 0.0021;                                                                    // top of the printed mat above the table
  const starAt = ([x, y]) => new THREE.Vector3(x, MAT_TOP, -y);
  ring.position.copy(starAt(ZONES.star)).setY(MAT_TOP + 0.0015);

  // --- wires: red, along the arm, rebuilt from the joint positions at each frame
  const wires = [0, 1, 2].map((i) => { const m = new THREE.Mesh(new THREE.BufferGeometry(), i === 1 ? M.black : M.wire); m.castShadow = true; world.add(m); return m; });
  const wirePts = ['joint_shoulder_pan', 'joint_shoulder_lift', 'joint_elbow_flex', 'joint_wrist_flex', 'joint_wrist_roll'];
  const wp = new THREE.Vector3(); const wn = new THREE.Vector3(); const wa = new THREE.Vector3();
  function updateWires() {
    const pts = wirePts.map((n) => node(n).getWorldPosition(new THREE.Vector3()));
    wn.set(0, 0, 1).transformDirection(rot.shoulder_lift.matrixWorld);                                   // across the arm plane
    wires.forEach((w, i) => {
      const off = [0.017, 0.011, -0.014][i];
      const path = []; pts.forEach((p, k) => { path.push(p.clone().addScaledVector(wn, off).setY(p.y + 0.012 * (1 - k / 4))); if (k < pts.length - 1) { wa.copy(p).add(pts[k + 1]).multiplyScalar(0.5); path.push(wa.clone().addScaledVector(wn, off * 1.8).setY(wa.y + 0.012)); } });
      w.geometry.dispose(); w.geometry = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(path), 28, 0.0011, 5, false);
    });
  }

  // --- labels of the exploded head
  const tags = EXPLODE.map((e) => { const el = document.createElement('span'); el.className = 'tag'; el.textContent = e.text; tagsBox?.append(el); return { ...e, el, part: headParts.get(e.id), base: headParts.get(e.id).position.clone() }; });

  // --- keys of the camera, from the arm's own frame
  const waypoints = buildGesture(floorZ);
  const fh = forward(HEAD_POSE); const headMid = [(fh.tip[0] + fh.wrist[0]) / 2, (fh.tip[1] + fh.wrist[1]) / 2, (fh.tip[2] + fh.wrist[2]) / 2];
  const wa3 = (u) => toWorld(u).toArray();
  const camKeys = [
    { p: 0, pos: wa3([0.46, -1.2, floorZ + 0.46]), target: wa3([0.08, -0.02, floorZ + 0.1]), fov: 28 },
    { p: 0.1, pos: wa3([0.46, -1.2, floorZ + 0.46]), target: wa3([0.08, -0.02, floorZ + 0.1]), fov: 28 },
    { p: 0.2, pos: wa3([0.5, -1.15, floorZ + 0.62]), target: wa3([0.12, 0.04, floorZ + 0.04]), fov: 28 },
    { p: 0.46, pos: wa3([0.5, -1.15, floorZ + 0.62]), target: wa3([0.12, 0.04, floorZ + 0.04]), fov: 28 },
    { p: 0.64, pos: wa3([headMid[0] - 0.07, -0.84, headMid[2]]), target: wa3([headMid[0] - 0.07, headMid[1], headMid[2]]), fov: 22 },
    { p: 1, pos: wa3([headMid[0] - 0.07, -0.84, headMid[2]]), target: wa3([headMid[0] - 0.07, headMid[1], headMid[2]]), fov: 22 },
  ];

  // --- state, loop, quality
  const mouse = [0, 0]; const mouseTo = [0, 0]; const mouseV = [0, 0]; let target = 0; let shown = 0; let visible = false; let raf = 0; let last = 0; let still = 0;
  const frames = []; let level = 0;
  const LEVELS = [{ dpr: 2, shadow: 2048, on: true }, { dpr: 1.25, shadow: 1024, on: true }, { dpr: 1, shadow: 0, on: false }];
  function applyLevel(n) {
    level = n; const L = LEVELS[n]; renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, L.dpr)); renderer.shadowMap.enabled = L.on; key.castShadow = L.on;
    if (L.on) { key.shadow.mapSize.set(L.shadow, L.shadow); key.shadow.map?.dispose(); key.shadow.map = null; }
    scene.traverse((o) => { if (o.material) { const ms = Array.isArray(o.material) ? o.material : [o.material]; ms.forEach((m) => { m.needsUpdate = true; }); } });
    resize();
  }
  function resize() { const w = canvas.clientWidth || 800; const h = canvas.clientHeight || 450; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); }

  const setFade = (f) => {
    for (const m of fading) { const o = f * (baseOpacity.get(m) ?? 1); const tr = f < 0.999 || m === M.ring; if (tr !== m.transparent) m.needsUpdate = true; m.transparent = tr; m.opacity = o; m.depthWrite = f > 0.5 && m !== M.shadow; }
    armMeshes.forEach((m) => { m.visible = f > 0.01; }); wires.forEach((w) => { w.visible = f > 0.01; }); mat.visible = ground.visible = f > 0.01;
  };

  const tmp = new THREE.Vector3(); const axis = new THREE.Vector3(); const side = new THREE.Vector3(); const box = new THREE.Box3();
  function frame(p, mx, my) {
    const st = stateAt(p, [mx, my], waypoints, floorZ);
    if (window.__poseOverride) st.q = window.__poseOverride;
    setPose(st.q); world.updateMatrixWorld(true);
    const tip = forward(st.q).tip; const tipW = toWorld(tip);
    // the star: on the mat, in the jaw, or put down in the exchange zone
    star.rotation.y = 0.4;
    if (st.carry) star.position.set(tipW.x, tipW.y - STAR_H * 1.1, tipW.z);
    else if (st.placed) star.position.copy(starAt(ZONES.exchange));
    else star.position.copy(starAt(ZONES.star));
    ring.visible = !st.carry && !st.placed;
    setFade(st.arm); updateWires();
    for (const [m, base] of headMats) { m.color.copy(base).multiplyScalar(st.dim); m.envMapIntensity = st.dim; }
    // head taken apart
    const ex = st.explode;
    if (ex > 0.001 || p > 0.62) {
      const wr = node('joint_wrist_roll').getWorldPosition(new THREE.Vector3()); const tp = toWorld(forward(st.q).tip);
      axis.copy(tp).sub(wr).normalize(); // offsets are in metres at full explosion
 side.set(0, 1, 0).addScaledVector(axis, -axis.y).normalize();
      for (const t of tags) {
        t.part.position.copy(t.base); t.part.parent.updateMatrixWorld(true);
        const w0 = t.part.parent.localToWorld(t.base.clone());
        tmp.copy(w0).addScaledVector(axis, t.a * ex * EXPLODE_SCALE).addScaledVector(side, t.s * ex * EXPLODE_SCALE);
        t.part.position.copy(t.part.parent.worldToLocal(tmp)); t.part.updateMatrixWorld(true);
      }
    } else for (const t of tags) t.part.position.copy(t.base);
    const cam = cameraAt(camKeys, p);
    camera.position.set(...cam.pos); camera.fov = cam.fov; camera.updateProjectionMatrix(); camera.lookAt(...cam.target);
    key.target.position.copy(toWorld([0.12, 0, floorZ])); key.position.copy(key.target.position).add(new THREE.Vector3(0.5, 1.1, 0.7));
    renderer.render(scene, camera);
    // captions and labels
    caps.forEach((c) => { const [a, b] = [Number(c.dataset.from), Number(c.dataset.to)]; const f = Math.min(0.04, (b - a) / 3); const k = Math.min(a <= 0 ? 1 : smooth(a, a + f, p), 1 - smooth(b - f, b, p)); c.style.opacity = k.toFixed(3); c.style.transform = `translateY(${((1 - k) * 18).toFixed(1)}px)`; c.style.visibility = k < 0.01 ? 'hidden' : 'visible'; });
    const [cw, ch] = [canvas.clientWidth, canvas.clientHeight];
    tags.forEach((t, i) => {                                                  // the labels come one after the other, not all at once
      const from = i * 0.12; const k = Math.min(1, smooth(from, from + 0.28, st.labels) * smooth(0.55, 0.9, ex));
      if (k < 0.01) { t.el.style.opacity = '0'; return; }
      box.setFromObject(t.part).getCenter(tmp); tmp.project(camera);
      t.el.style.opacity = String(k); t.el.style.transform = `translate(${((tmp.x * 0.5 + 0.5) * cw).toFixed(1)}px, ${((-tmp.y * 0.5 + 0.5) * ch).toFixed(1)}px)`;
    });
  }

  let ticks = 0; const cpu = []; const gpu = [];
  function tick(now) {
    raf = 0; if (!visible) return;
    ticks += 1;
    const dt = Math.min(0.1, (now - (last || now)) / 1000); last = now;
    // the gripper follows the cursor like a puppy: a spring that is a little slow and overshoots, then settles
    for (let i = 0; i < 2; i += 1) { mouseV[i] += ((mouseTo[i] - mouse[i]) * PUPPY.k - mouseV[i] * PUPPY.c) * dt; mouse[i] += mouseV[i] * dt; }
    shown += (target - shown) * (1 - Math.exp(-dt * 7));
    const c0 = performance.now(); frame(shown, mouse[0], mouse[1]); cpu.push(performance.now() - c0); if (cpu.length > 120) cpu.shift();
    if (window.__heroGpu) { renderer.getContext().finish(); gpu.push(performance.now() - c0); if (gpu.length > 120) gpu.shift(); }
    // adaptive quality: 30 slow frames in a row (over 24 ms between two frames) -> one level lower
    if (dt > 0) { frames.push(dt * 1000); if (frames.length > 60) frames.shift(); }
    if (frames.length >= 30 && level < LEVELS.length - 1 && frames.slice(-30).every((f) => f > 24)) { applyLevel(level + 1); frames.length = 0; }
    const moving = Math.abs(target - shown) > 1e-4 || Math.abs(mouseTo[0] - mouse[0]) > 5e-4 || Math.abs(mouseTo[1] - mouse[1]) > 5e-4 || Math.abs(mouseV[0]) > 2e-3 || Math.abs(mouseV[1]) > 2e-3;
    still = moving ? 0 : still + 1;
    if (still < 3) raf = requestAnimationFrame(tick);                         // at rest nothing is drawn: no battery spent
  }
  const wake = () => { still = 0; if (visible && !raf) { last = performance.now() - 16; raf = requestAnimationFrame(tick); } };

  resize(); applyLevel(0);
  window.__hero = { stats: () => ({ cpu: cpu.slice(), gpu: gpu.slice(), ticks, target, shown, visible, level, frames: frames.slice(), calls: renderer.info.render.calls, triangles: renderer.info.render.triangles, geometries: renderer.info.memory.geometries, textures: renderer.info.memory.textures }), setProgress(p) { target = shown = p; wake(); }, floorZ, M,
    bench(n = 300) {                                                                      // draws n frames one after the other, GPU waited for: the cost of a frame without the browser's own pacing
      const ms = []; const gl = renderer.getContext();
      for (let i = 0; i < n; i += 1) { const t = performance.now(); frame(i / (n - 1), Math.sin(i / 20) * 0.5, 0); gl.finish(); ms.push(performance.now() - t); }
      ms.sort((x, y) => x - y); const at = (q) => Number(ms[Math.min(n - 1, Math.floor(n * q))].toFixed(2));
      return { frames: n, median: at(0.5), p95: at(0.95), max: Number(ms[n - 1].toFixed(2)), dpr: renderer.getPixelRatio(), size: [canvas.width, canvas.height] };
    } };

  if (reduced) {                                                                           // one still frame, nothing moves
    section.classList.add('static'); frame(0, 0, 0); caps.forEach((c) => { c.style.opacity = '1'; c.style.transform = 'none'; c.style.visibility = 'visible'; });
    new ResizeObserver(() => { resize(); frame(0, 0, 0); }).observe(canvas);
    return { dispose() { renderer.dispose(); } };
  }
  addEventListener('pointermove', (e) => { const r = stage.getBoundingClientRect(); mouseTo[0] = clamp(((e.clientX - r.left) / r.width) * 2 - 1, -1, 1); mouseTo[1] = clamp(((e.clientY - r.top) / r.height) * 2 - 1, -1, 1); wake(); }, { passive: true });
  const trigger = ScrollTrigger.create({ trigger: section, start: 'top top', end: 'bottom bottom', onUpdate: (self) => { target = self.progress; wake(); }, onToggle: (self) => { visible = self.isActive || visible; wake(); } });
  new IntersectionObserver((e) => { visible = e[0].isIntersecting; if (visible) wake(); }, { rootMargin: '10% 0px' }).observe(section);
  new ResizeObserver(() => { resize(); wake(); still = 0; }).observe(canvas);
  target = shown = trigger.progress; visible = true; frame(shown, 0, 0); visible = false;
  // for captures: ?robot=0.45 puts the page at that moment of the scroll, &mouse=0.8,-0.3 puts the cursor there (nothing else changes)
  const q = new URLSearchParams(location.search);
  if (q.has('robot')) {
    const p = clamp(Number(q.get('robot')), 0, 1); const [mx, my] = (q.get('mouse') ?? '0,0').split(',').map(Number);
    document.documentElement.style.scrollBehavior = 'auto';
    scrollTo(0, section.getBoundingClientRect().top + scrollY + p * (section.offsetHeight - innerHeight));
    mouseTo[0] = mouse[0] = clamp(mx || 0, -1, 1); mouseTo[1] = mouse[1] = clamp(my || 0, -1, 1);
    target = shown = p; visible = true; frame(p, mouse[0], mouse[1]); raf = requestAnimationFrame(tick);
  }
  return { dispose() { trigger.kill(); renderer.dispose(); } };
}
