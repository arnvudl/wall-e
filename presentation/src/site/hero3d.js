// Gate 3: the SO-101 as the hero of the home page, in real time (Three.js). The real GLB, the V gripper of the team, the real mat of the twin,
// a studio HDRI (Poly Haven, CC0, public/env/NOTICE.txt) for the light, ACES.
// The cursor steers the gripper. The scroll plays six named steps: the cell is built like Lego (mat, markers, bin, three cameras), the pieces fall on the pick zone and
// the cameras scan them, one is chosen, taken, put in the exchange zone and measured, handed to Romo. Then the arm fades and its head comes apart with short labels.
// Loaded only on the home page, when the visitor is about to reach the section. With reduced motion (or no WebGL) it draws one still frame.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { toCreasedNormals } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { HDRLoader } from 'three/examples/jsm/loaders/HDRLoader.js';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { forward } from '../scene/so101-real.js';
import { buildGesture, gesturePose, stateAt, cameraAt, clamp, smooth, lerp, ZONES, STAR_H, HEAD_POSE, TWIN_BASE, twinToArm } from './hero-motion.js';
import { createStepsFilm, applyFilmView, spreadLabels } from './steps-film.js';
import cell from './cell-twin.json';

gsap.registerPlugin(ScrollTrigger);

const WHITE = 0xe2dfd7; const DARK = 0x0b0b0e; const BLACK = 0x060607; const GREEN = 0x1d6a47; const SALMON = 0xffc3a3; const MAT_GREEN = 0x0e3a2c;
const HEAD_MESHES = ['wrist_link_v0', 'wrist_link_v1', 'gripper_link_v0'];
const STOCK_JAW = 'gripper_link_v1';                          // the stock fixed jaw (wrist_roll_follower): the V gripper of the team replaces it, both would overlap
// V gripper mounting, ESTIMATED on photos (same numbers as tools/render-cell.py): tip of the fixed jaw on the tool point, jaw slanted by 36.5 degrees.
const E_F = new THREE.Vector3(0.1796, 0, 0.004); const T_TOOL = new THREE.Vector3(-0.0079, 0, -0.088); const ALPHA = THREE.MathUtils.degToRad(36.5);
// the hub of the moving jaw in the CAD frame (x, z measured on the four screw holes of the support, y free) and the jaw angle the CAD file is drawn at (radians, stock gripper joint)
// shift of the gripper on the stock tool frame (metres, in that frame), FITTED on the six grasps of the recording of 2026-12-08: it brings the middle of the two plates onto the
// piece each time (mean of six; spread 20 mm along x, 8 mm along y and z, so the fit is good to about a centimetre). Close to tool_offset_m of calibration/twin/arm_base.json.
const MOUNT_FIT = new THREE.Vector3(0.0014, -0.0048, -0.0077);   // was (-0.0081, -0.0170, 0.0130): that fit left the motor of the gripper 2 cm off its two plates; now the hub of the moving jaw sits on the axis of the stock servo
const JAW_PIVOT = new THREE.Vector3(0.158, 0, 0.078); const JAW_CAD = 0.11;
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
  const film = reduced ? null : createStepsFilm(stage, canvas);                            // the Blender film of the whole section (src/site/steps-film.js); null or dead = the full Three.js scene
  const hint = section.querySelector('.hint'); const caps = [...section.querySelectorAll('[data-cap]')]; const tagsBox = section.querySelector('.robot-tags');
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
  const key = new THREE.DirectionalLight(0xfff4e6, 2.6); const KEY0 = 2.6; key.position.set(0.5, 1.1, 0.7); key.castShadow = true;
  Object.assign(key.shadow.camera, { left: -0.5, right: 0.5, top: 0.5, bottom: -0.5, near: 0.2, far: 3 }); key.shadow.mapSize.set(2048, 2048); key.shadow.radius = 5; key.shadow.bias = -0.0006; key.shadow.normalBias = 0.004;
  const rim = new THREE.DirectionalLight(SALMON, 1.6); rim.position.set(-0.6, 0.5, -0.9);
  scene.add(key, key.target, rim);
  const camera = new THREE.PerspectiveCamera(30, 1, 0.02, 8);

  // --- materials: the arm and the head have their own, so the arm can fade while the head stays
  const std = (color, rough, extra = {}) => new THREE.MeshPhysicalMaterial({ color, roughness: rough, metalness: 0, ...extra });
  const M = {
    whiteArm: std(WHITE, 0.6), darkArm: std(DARK, 0.5), whiteHead: std(WHITE, 0.6), darkHead: std(DARK, 0.5), black: std(BLACK, 0.45, { clearcoat: 0.2, clearcoatRoughness: 0.5 }), print: std(BLACK, 0.5, { flatShading: true }),   // print: the 3D-printed gripper, flat faces
    wire: std(0x8e0d0a, 0.32, { clearcoat: 0.4 }), matt: new THREE.MeshStandardMaterial({ roughness: 0.82, metalness: 0, color: 0xffffff }),
    table: std(0xa59b81, 0.55), leg: std(0x24479c, 0.7), matEdge: std(0x0e2e26, 0.8), card: std(0xb9ada0, 0.92), cardIn: std(0x6f665d, 0.95),
    metal: new THREE.MeshStandardMaterial({ color: 0x7b8087, roughness: 0.32, metalness: 0.9 }), inox: std(0xc9ccd1, 0.28, { metalness: 1 }),
    clamp: std(0x0f0f12, 0.5, { clearcoat: 0.15 }), redPad: std(0x8f1d18, 0.5),
    romoBody: std(0xf2b800, 0.42, { clearcoat: 0.15 }), romoGrey: std(0xa4a7ad, 0.32, { metalness: 0.45 }), romoSheath: std(0x090a0b, 0.55),
    marks: new THREE.MeshStandardMaterial({ roughness: 0.82, metalness: 0, color: 0xffffff, alphaTest: 0.05, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }),
    star: std(GREEN, 0.5), circle: std(0xff8c14, 0.5), hexagon: std(0xffe23c, 0.5), triangle: std(0xd7232d, 0.5), ring: new THREE.MeshBasicMaterial({ color: SALMON, transparent: true }),
    shadow: new THREE.ShadowMaterial({ opacity: 0.5 }),
  };
  // the light of the scan, the boxes round the pieces, the measure and the exchange square: set at each frame from the step they belong to
  const glow = (color, extra = {}) => new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0, depthWrite: false, side: THREE.DoubleSide, ...extra });
  const FX = { scan: glow(0xfff0e6), boxCold: glow(0xbfc7cf), boxStar: glow(0xbfc7cf),
    measure: glow(0x74e3ac), exchange: glow(SALMON) };
  const COLD = new THREE.Color(0xbfc7cf); const HOT = new THREE.Color(SALMON);
  const headMats = [[M.whiteHead, M.whiteHead.color.clone()], [M.darkHead, M.darkHead.color.clone()], [M.black, M.black.color.clone()], [M.print, M.print.color.clone()], [M.inox, M.inox.color.clone()]];   // dimmed in the half dark
  const fading = [M.metal, M.clamp, M.redPad, M.whiteArm, M.darkArm, M.wire, M.matt, M.marks, M.star, M.circle, M.hexagon, M.triangle, M.ring, M.shadow, M.table, M.leg, M.matEdge, M.card, M.cardIn];
  const baseOpacity = new Map([[M.shadow, 0.5]]);

  // --- the arm
  const load = new GLTFLoader();
  const texLoad = new THREE.TextureLoader();
  const [armGltf, gripGltf, matTex, marksTex] = await Promise.all([load.loadAsync(String(new URL('so101.glb', document.baseURI))), load.loadAsync(String(new URL('pince-v90.glb', document.baseURI))),
    texLoad.loadAsync(String(new URL('cell/tapis.png', document.baseURI))), texLoad.loadAsync(String(new URL('cell/tapis-marques.png', document.baseURI)))]);
  for (const t of [matTex, marksTex]) { t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; }
  M.matt.map = matTex; M.marks.map = marksTex; M.matt.color.set(0xa4a8a6); M.marks.color.set(0xb4b4b2);   // the mat is a little darker: the steps play in the half dark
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
  grip.matrix.copy(new THREE.Matrix4().makeTranslation(MOUNT_FIT.x, MOUNT_FIT.y, MOUNT_FIT.z).multiply(new THREE.Matrix4().makeTranslation(T_TOOL.x, T_TOOL.y, T_TOOL.z)).multiply(new THREE.Matrix4().makeRotationY(ALPHA)).multiply(new THREE.Matrix4().makeTranslation(-E_F.x, -E_F.y, -E_F.z)));
  link.add(grip);
  // the moving jaw turns about the hub of its servo (its position in the CAD frame, from the holes of the support) by the angle the recording gives; the fixed jaw stays
  const jawG = new THREE.Group(); jawG.position.copy(JAW_PIVOT); grip.add(jawG);
  for (const [id, screws] of [['support_fixe', null], ['embout_fixe', 'vis_embout_fixe'], ['support_mobile', 'vis_support_mobile'], ['embout_mobile', 'vis_embout_mobile']]) {
    const m = gripGltf.scene.getObjectByName(id).clone(); m.traverse((o) => { if (o.isMesh) { o.material = M.print; o.castShadow = true; } });
    if (screws) { const s = gripGltf.scene.getObjectByName(screws).clone(); s.traverse((o) => { if (o.isMesh) { o.material = M.inox; o.castShadow = true; } }); m.add(s); }
    if (/mobile/.test(id)) { m.position.sub(JAW_PIVOT); jawG.add(m); } else grip.add(m);
    headParts.set(id, m);
  }
  // the lowest point of the base at zero pose is the table
  setPose({ shoulder_pan: 0, shoulder_lift: 0, elbow_flex: 0, wrist_flex: 0, wrist_roll: 0 }); world.updateMatrixWorld(true);
  const floorZ = new THREE.Box3().setFromObject(holder).min.y;
  holder.position.y = -floorZ;
  const toWorld = (u) => holder.localToWorld(new THREE.Vector3(u[0], u[1], u[2]));

  // --- the cell, built piece by piece (the groups drop in with the scroll): table, mat, its markings, bin, three cameras, pieces
  const mat = new THREE.Group();                                                          // the twin frame: x right, y up on the top view; here z = -y
  const box3 = (parent, mx0, mx1, my0, my1, y0, y1, material, cast = false) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(mx1 - mx0, y1 - y0, my1 - my0), material);
    m.position.set((mx0 + mx1) / 2, (y0 + y1) / 2, -(my0 + my1) / 2); m.receiveShadow = true; m.castShadow = cast; parent.add(m); return m;
  };
  const MAT_TOP = 0.0021;                                                                    // top of the printed mat above the table
  const T = { x0: -0.14, x1: 0.60, y0: -0.46, y1: 0.09 };                                     // the table of the photos: ~10 cm of margin left of the mat, ~5 cm in front, ~3 cm right, the clamp at the back (same numbers as tools/render-cell.py)
  box3(mat, T.x0, T.x1, T.y0, T.y1, -0.03, -0.0004, M.table);                                // cream top, as on the photos
  for (const [lx, ly] of [[T.x0 + 0.03, T.y0 + 0.03], [T.x1 - 0.03, T.y0 + 0.03], [T.x0 + 0.03, T.y1 - 0.03], [T.x1 - 0.03, T.y1 - 0.03]]) box3(mat, lx - 0.02, lx + 0.02, ly - 0.02, ly + 0.02, -0.58, -0.03, M.leg, true);   // blue legs
  const matG = new THREE.Group(); mat.add(matG);
  box3(matG, MAT.x0, MAT.x1, MAT.y0, MAT.y1, -0.0004, 0.002, M.matEdge);                    // thickness of the mat
  const matPlane = new THREE.Mesh(new THREE.PlaneGeometry(MAT.x1 - MAT.x0, MAT.y1 - MAT.y0), M.matt);
  matPlane.rotation.x = -Math.PI / 2; matPlane.receiveShadow = true; matPlane.position.set((MAT.x0 + MAT.x1) / 2, MAT_TOP, -(MAT.y0 + MAT.y1) / 2); matG.add(matPlane);
  const marksPlane = new THREE.Mesh(new THREE.PlaneGeometry(MAT.x1 - MAT.x0, MAT.y1 - MAT.y0), M.marks);                 // ArUco, tapes, protractors, printed on the mat
  marksPlane.rotation.x = -Math.PI / 2; marksPlane.receiveShadow = true; marksPlane.position.set((MAT.x0 + MAT.x1) / 2, MAT_TOP + 0.0006, -(MAT.y0 + MAT.y1) / 2); marksPlane.userData.y0 = marksPlane.position.y; mat.add(marksPlane);
  const binG = new THREE.Group(); mat.add(binG);                                             // the cardboard bin of the rejected pieces: open, paper-coloured walls
  { const bx = cell.box; const w = bx.wall * 1.4; const [x0, x1] = bx.x; const [y0, y1] = bx.y; const h = bx.height; const b0 = 0.002;
    box3(binG, x0, x1, y0, y1, b0, b0 + w, M.cardIn, true); box3(binG, x0, x1, y0, y0 + w, b0, h, M.card, true); box3(binG, x0, x1, y1 - w, y1, b0, h, M.card, true);
    box3(binG, x0, x0 + w, y0, y1, b0, h, M.card, true); box3(binG, x1 - w, x1, y0, y1, b0, h, M.card, true);
    const flap = (cx, cy, rx, rz) => { const f = new THREE.Mesh(new THREE.BoxGeometry(rx, 0.0015, rz), M.card); f.position.set(cx, h + 0.004, -cy); f.castShadow = true; return f; };
    const fl = flap((x0 + x1) / 2, y0 - 0.014, x1 - x0, 0.03); fl.rotation.x = -0.9; fl.position.y = h - 0.004; binG.add(fl);   // a folded flap on the front, as on the real box
    const fr = flap(x1 + 0.012, (y0 + y1) / 2, 0.026, y1 - y0); fr.rotation.z = -0.8; fr.position.y = h - 0.002; binG.add(fr); }
  const [ox, oy] = twinToArm([0, 0]); mat.position.set(ox, 0, -oy); mat.rotation.y = -TWIN_BASE.yaw; world.add(mat);       // twin frame -> arm frame
  // three cameras, shown only by a small lens light and by their beams (no body, no stand). Their place (x, y) is the real one (calibration/twin/cameras.json); the height is lowered so that all three fit in the picture (schematic)
  const tp = (x, y, z) => new THREE.Vector3(x, z, -y);
  const PICK = [(cell.zones.pick.x[0] + cell.zones.pick.x[1]) / 2, (cell.zones.pick.y[0] + cell.zones.pick.y[1]) / 2];
  const CAMS = [[0.17, -0.184, 0.5], [0.085, -0.45, 0.2], [-0.125, -0.315, 0.19]];
  const camsG = CAMS.map(([x, y, z]) => {
    const g = new THREE.Group(); g.position.copy(tp(x, y, 0)); mat.add(g);
    const lens = new THREE.Mesh(new THREE.SphereGeometry(0.0038, 16, 12), glow(SALMON)); lens.position.set(0, z, 0); lens.userData.lens = true; g.add(lens);
    g.userData = { head: tp(x, y, z), lens }; return g;
  });
  // the scan: the field of each camera on the pick zone, a line that sweeps over the zone, then a box round each piece
  const [pz, py0, py1] = [cell.zones.pick, cell.zones.pick.y[0], cell.zones.pick.y[1]];
  const fxMat = new THREE.Group(); mat.add(fxMat);
  const corners = [tp(pz.x[0], py0, 0.003), tp(pz.x[1], py0, 0.003), tp(pz.x[1], py1, 0.003), tp(pz.x[0], py1, 0.003)];
  camsG.forEach((g) => {                                                                       // each camera has its own beam, lit once the camera is in place
    g.userData.line = new THREE.LineBasicMaterial({ color: SALMON, transparent: true, opacity: 0, depthWrite: false }); g.userData.fill = glow(SALMON);
    const pts = []; corners.forEach((c, i) => { pts.push(g.userData.head, c, c, corners[(i + 1) % 4]); });
    fxMat.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(pts), g.userData.line));
    const tri = []; corners.forEach((c, i) => { tri.push(g.userData.head, c, corners[(i + 1) % 4]); });
    fxMat.add(new THREE.Mesh(new THREE.BufferGeometry().setFromPoints(tri), g.userData.fill));
  });
  const scanBar = new THREE.Mesh(new THREE.BoxGeometry(0.0022, 0.0016, py1 - py0), FX.scan); scanBar.position.copy(tp(pz.x[0], (py0 + py1) / 2, 0.0045)); fxMat.add(scanBar);
  const outline = (parent, w, d, t, material) => {                                            // four thin bars: a square line that is visible at any size
    for (const [sx, sz, px, pz2] of [[w, t, 0, d / 2], [w, t, 0, -d / 2], [t, d, w / 2, 0], [t, d, -w / 2, 0]]) { const m = new THREE.Mesh(new THREE.BoxGeometry(sx, 0.0012, sz), material); m.position.set(px, 0, pz2); parent.add(m); }
  };
  const exch = cell.zones.exchange; const exchG = new THREE.Group(); exchG.position.copy(tp((exch.x[0] + exch.x[1]) / 2, (exch.y[0] + exch.y[1]) / 2, 0.0036)); fxMat.add(exchG);
  outline(exchG, exch.x[1] - exch.x[0] - 0.01, exch.y[1] - exch.y[0] - 0.01, 0.0048, FX.exchange);
  // the pieces (shapes and colours of calibration/twin/scene.json): they fall on the pick zone one after the other. The star is the one that is chosen.
  const fx = new THREE.Group(); world.add(fx);
  const pieceGeo = { circle: new THREE.CylinderGeometry(0.01455, 0.01455, STAR_H, 32), hexagon: new THREE.CylinderGeometry(0.0131, 0.0131, STAR_H, 6), triangle: new THREE.CylinderGeometry(0.01807, 0.01807, STAR_H, 3) };
  const ground = new THREE.Mesh(new THREE.CircleGeometry(1.6, 48), M.shadow); ground.rotation.x = -Math.PI / 2; ground.position.y = -0.58; ground.receiveShadow = true; world.add(ground);
  const star = new THREE.Mesh(starGeometry(), M.star); star.castShadow = true; star.receiveShadow = true; world.add(star);
  const ring = new THREE.Mesh(new THREE.TorusGeometry(0.0285, 0.0007, 8, 64), M.ring); ring.rotation.x = Math.PI / 2; world.add(ring);
  const starAt = ([x, y]) => new THREE.Vector3(x, MAT_TOP, -y);
  const PIECES = [['circle', [0.065, -0.115], 0.0225], ['hexagon', [0.16, -0.115], 0.0215], ['triangle', [0.065, -0.215], 0.023]].map(([shape, at, r]) => {
    const m = new THREE.Mesh(pieceGeo[shape], M[shape]); m.castShadow = true; m.receiveShadow = true; m.position.copy(starAt(twinToArm(at))); m.userData = { at: m.position.clone(), r }; m.position.y = MAT_TOP + STAR_H / 2; world.add(m); return m;
  });
  const boxOf = (center, r, material) => { const g = new THREE.Group(); g.position.copy(center).setY(MAT_TOP + 0.0035); outline(g, r * 2, r * 2, 0.0024, material); fx.add(g); return g; };
  const boxes = [...PIECES.map((m) => boxOf(m.userData.at, m.userData.r, FX.boxCold)), boxOf(starAt(ZONES.star), 0.0225, FX.boxStar)];
  ring.position.copy(starAt(ZONES.star)).setY(MAT_TOP + 0.0015);
  const measureG = new THREE.Group(); measureG.position.copy(starAt(ZONES.exchange)).setY(MAT_TOP + 0.012); fx.add(measureG);               // a gauge across the star: its width is measured
  { const bar = new THREE.Mesh(new THREE.BoxGeometry(0.0318, 0.0014, 0.0032), FX.measure); measureG.add(bar);
    for (const sx of [-1, 1]) { const tick = new THREE.Mesh(new THREE.BoxGeometry(0.0032, 0.0014, 0.014), FX.measure); tick.position.x = sx * 0.0159; measureG.add(tick); } }
  // the quick clamp that holds the base on the table, as on the photos of 2026-12-08: black, a big round red knob and a red pad under the screw; stylised, its place is estimated
  { const c = new THREE.Group(); const part = (g, m, x, y, z) => { const o = new THREE.Mesh(g, m); o.position.set(x, y, z); o.castShadow = true; o.receiveShadow = true; c.add(o); return o; };
    part(new THREE.BoxGeometry(0.009, 0.07, 0.016), M.clamp, -0.026, 0.035, 0);                         // the post, against the edge of the foot
    part(new THREE.BoxGeometry(0.052, 0.008, 0.016), M.clamp, -0.004, 0.066, 0);                        // the arm over the foot
    part(new THREE.CylinderGeometry(0.0036, 0.0036, 0.024, 14), M.metal, 0.014, 0.05, 0);              // the screw
    part(new THREE.CylinderGeometry(0.0085, 0.0085, 0.006, 20), M.redPad, 0.014, 0.036, 0);            // its pad on the foot, red
    part(new THREE.BoxGeometry(0.03, 0.02, 0.02), M.clamp, 0.014, 0.077, 0);                            // the handle block, black
    const knob = part(new THREE.CylinderGeometry(0.0125, 0.0125, 0.006, 28), M.redPad, 0.014, 0.077, 0.0125); knob.rotation.x = Math.PI / 2;   // the big round red knob on its side
    c.position.set(-0.03, 0, 0.062); world.add(c); }

  // --- Romo, the Stäubli arm of the lab, on his aluminium cart, in the half dark at the back (the same arm and cart as the Blender picture, tools/render-cell.py).
  // Loaded only when the visitor is about to reach step 6 (about 250 kB); he waits with his hand up, then holds his tool over the exchange zone.
  const ROMO_AT = [0.7613, -0.0589];                                                        // twin frame, metres: 50 cm from the base of the SO-101, on the exchange side
  const ROMO_REST = { joint_1: 0.229, joint_2: 0.15, joint_3: 0.55, joint_5: 0.5 };         // waiting, hand raised
  const ROMO_REACH = { joint_1: 0.229, joint_2: 0.87, joint_3: 1.691, joint_5: 0.7035 };    // the tool over the exchange zone, 10 cm above the mat (inverse kinematics, src/scene/romo-real.js)
  const ROMO_LOAD_AT = 0.4;                                                                 // scroll position from which the files are fetched: well before he comes down, so that he never pops in
  const ROMO_DROP = { from: 0.685, to: 0.755, height: 1.9 };                                // he comes down from above the screen, tied to the scroll, and settles softly
  let romo = null; let romoLoading = false; let romoPoseKey = -1;
  async function loadRomo() {
    romoLoading = true;
    try {
      const [arm, cart] = await Promise.all([load.loadAsync(String(new URL('romo.glb', document.baseURI))), load.loadAsync(String(new URL('romo-chariot.glb', document.baseURI)))]);
      const group = new THREE.Group(); group.position.set(ROMO_AT[0], 0, -ROMO_AT[1]);       // in the twin frame (x, up, -y) of `mat`
      const facing = new THREE.Group(); facing.rotation.y = Math.PI; group.add(facing);       // he faces the mat (towards -x of the twin)
      const up = new THREE.Group(); up.rotation.x = -Math.PI / 2; facing.add(up);            // file z up -> scene y up
      const ur = arm.scene.getObjectByName('romo_urdf'); up.add(ur);
      ur.traverse((o) => { if (!o.isMesh) return; o.material = /link_[456]/.test(o.name) ? M.romoGrey : M.romoBody; o.geometry = toCreasedNormals(o.geometry, THREE.MathUtils.degToRad(38)); });
      group.add(cart.scene);
      const mats = new Set([M.romoBody, M.romoGrey, M.romoSheath]);
      const cartMats = new Set(); cart.scene.traverse((o) => { if (o.isMesh) cartMats.add(o.material); });
      // brushed aluminium, darkened like the table (he is in the half dark): fine streaks in the roughness and the bump, black T-slot grooves that stay readable
      const brushed = (() => { const c = document.createElement('canvas'); c.width = 64; c.height = 256; const g = c.getContext('2d'); g.fillStyle = '#808080'; g.fillRect(0, 0, 64, 256);
        let seed = 7; const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
        for (let i = 0; i < 700; i += 1) { const v = Math.floor(90 + rnd() * 110); g.fillStyle = `rgb(${v},${v},${v})`; g.fillRect(Math.floor(rnd() * 64), 0, 1, 256); }
        const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(3, 1); t.anisotropy = 4; return t; })();
      const TONES = { alu: 0x686b72, 'alu-tole': 0x4c4f56, jante: 0x5a5c62, 'alu-rainure': 0x020203, pneu: 0x1d1d20, 'socle-noir': 0x08080a, 'chariot-jaune': 0x6e5204, 'chariot-jaune-clair': 0x785a05 };
      cartMats.forEach((m) => {
        if (TONES[m.name] !== undefined) m.color.setHex(TONES[m.name]); else m.color.multiplyScalar(0.46);
        if (m.name === 'alu' || m.name === 'alu-tole') { m.metalness = 0.6; m.roughness = 0.8; m.roughnessMap = brushed; m.bumpMap = brushed; m.bumpScale = 0.35; m.envMapIntensity = 0.12; m.needsUpdate = true; }
        if ((m.name.startsWith('chariot-') || m.name === 'socle-noir') && !/lampe|ecran/.test(m.name)) { m.metalness = 0; m.roughness = Math.max(m.roughness, 0.85); m.envMapIntensity = 0.3; m.needsUpdate = true; }   // painted plates and plastic: matte, no pink glint of the key light
        mats.add(m);
      });
      mats.forEach((m) => { fading.push(m); baseOpacity.set(m, 1); });
      const joints = Object.fromEntries(['joint_1', 'joint_2', 'joint_3', 'joint_5'].map((n) => { const o = ur.getObjectByName(`rot_${n}`); return [n, { node: o, axis: new THREE.Vector3(...(o.userData.axis ?? [0, 0, 1])) }]; }));
      { // the tool on the flange (its z axis is the tool direction): a palm and two fingers, ROMO_TOOL long, so that the tip can be seen over the exchange square
        const j6 = ur.getObjectByName('rot_joint_6'); const bit = (w, h, d, m, x, z) => { const o = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); o.position.set(x, 0, z); o.castShadow = true; j6.add(o); };
        bit(0.056, 0.024, 0.014, M.romoGrey, 0, 0.007); bit(0.010, 0.016, 0.064, M.romoSheath, 0.014, 0.046); bit(0.010, 0.016, 0.064, M.romoSheath, -0.014, 0.046); }
      const sheath = new THREE.Mesh(new THREE.BufferGeometry(), M.romoSheath); group.add(sheath);   // the black corrugated sheath along the arm, rebuilt from the joints
      group.visible = false; mat.add(group);
      romo = { group, joints, sheath, mats };
    } catch { romoLoading = false; return; }                                                // the page works without him
    wake();
  }
  const sp = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()]; const sn = new THREE.Vector3(); const sd = new THREE.Vector3();
  function updateRomo(p) {
    if (!romo) { if (p > ROMO_LOAD_AT && !romoLoading) loadRomo(); return; }
    const d = clamp((p - ROMO_DROP.from) / (ROMO_DROP.to - ROMO_DROP.from), 0, 1);
    romo.group.position.y = ROMO_DROP.height * (1 - d) ** 3;
    romo.group.visible = d > 0.0005;                                                        // above the frame while d is small: nothing appears out of thin air
    if (!romo.group.visible) return;
    const k = smooth(0.7, 0.745, p); if (k === romoPoseKey) return; romoPoseKey = k;
    for (const [n, j] of Object.entries(romo.joints)) j.node.quaternion.setFromAxisAngle(j.axis, lerp(ROMO_REST[n], ROMO_REACH[n], k));
    romo.group.updateMatrixWorld(true);
    ['joint_1', 'joint_2', 'joint_3', 'joint_5'].forEach((n, i) => romo.group.worldToLocal(romo.joints[n].node.getWorldPosition(sp[i])));
    sd.copy(sp[2]).sub(sp[0]); sn.set(sd.z, 0, -sd.x).normalize().multiplyScalar(0.042);
    const pts = [sp[0].clone().add(sn).setY(sp[0].y - 0.08), sp[0].clone().add(sn).setY(sp[0].y + 0.09), sp[1].clone().addScaledVector(sn, 1.3), sp[2].clone().addScaledVector(sn, 1.2), sp[3].clone().addScaledVector(sn, 0.8)];
    romo.sheath.geometry.dispose(); romo.sheath.geometry = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 40, 0.0085, 6, false);
  }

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
  // where the jaws are: the middle of the two plates (the star is held between them), found on the model itself, at the moment of the grasp and of the release of the real gesture
  const setJaw = (jaw) => { jawG.rotation.y = -(jaw - JAW_CAD); };                      // opening grows with the jaw angle: the moving plate turns away from the fixed one
  const meshOf = (m) => { let r = null; m.traverse((o) => { if (!r && o.isMesh) r = o; }); return r; };
  const plates = [meshOf(headParts.get('embout_fixe')), meshOf(headParts.get('embout_mobile'))];
  const centreOf = (m, out) => { if (!m.geometry.boundingBox) m.geometry.computeBoundingBox(); return m.geometry.boundingBox.getCenter(out).applyMatrix4(m.matrixWorld); };
  const cA = new THREE.Vector3(); const cB = new THREE.Vector3();
  const jawPose = () => { centreOf(plates[0], cA); centreOf(plates[1], cB); return { mid: cA.clone().add(cB).multiplyScalar(0.5), yaw: Math.atan2(cB.x - cA.x, cB.z - cA.z), gap: cA.distanceTo(cB) }; };
  const atGesture = (u) => { const g = gesturePose(waypoints, u); setPose(g.q); setJaw(g.jaw); world.updateMatrixWorld(true); return jawPose(); };
  const picked = atGesture(waypoints.grasp); const dropped = atGesture(waypoints.release);
  const CARRY_DY = 0.004;                                                                  // the plates are held a little above the middle of the star
  measureG.position.set(dropped.mid.x, MAT_TOP + 0.012, dropped.mid.z);                    // the gauge is where the star was really put down
  const fh = forward(HEAD_POSE); const headMid = [(fh.tip[0] + fh.wrist[0]) / 2, (fh.tip[1] + fh.wrist[1]) / 2, (fh.tip[2] + fh.wrist[2]) / 2];
  const wa3 = (u) => toWorld(u).toArray();
  const ROMO_VIEW = { pos: [1.75, 0.45, floorZ + 1.0], target: [0.1, 0.34, floorZ - 0.1], fov: 38 };                    // same view as the Blender picture of the cell (tools/render-cell.py)
  const SHIFT = -0.16;                                                                     // metres along the arm's x: moves the whole picture to the right on screen
  const camKeys = [
    { p: 0, pos: wa3([0.46, -1.2, floorZ + 0.46]), target: wa3([0.08, -0.02, floorZ + 0.1]), fov: 28 },
    { p: 0.05, pos: wa3([0.46, -1.2, floorZ + 0.46]), target: wa3([0.08, -0.02, floorZ + 0.1]), fov: 28 },
    { p: 0.2, pos: wa3([0.5 + SHIFT, -1.15, floorZ + 0.62]), target: wa3([0.12 + SHIFT, 0.04, floorZ + 0.04]), fov: 28 },    // the arm sits right of the frame: the text column keeps the left
    { p: 0.66, pos: wa3([0.5 + SHIFT, -1.15, floorZ + 0.62]), target: wa3([0.12 + SHIFT, 0.04, floorZ + 0.04]), fov: 28 },
    { p: 0.715, pos: wa3(ROMO_VIEW.pos), target: wa3(ROMO_VIEW.target), fov: ROMO_VIEW.fov },                          // step 6: the camera turns to the side of the two robots (Romo is 50 cm to the left of the arm, at the back)
    { p: 0.78, pos: wa3(ROMO_VIEW.pos), target: wa3(ROMO_VIEW.target), fov: ROMO_VIEW.fov },
    { p: 0.84, pos: wa3([headMid[0] - 0.07, -0.84, headMid[2]]), target: wa3([headMid[0] - 0.07, headMid[1], headMid[2]]), fov: 22 },
    { p: 1, pos: wa3([headMid[0] - 0.07, -0.84, headMid[2]]), target: wa3([headMid[0] - 0.07, headMid[1], headMid[2]]), fov: 22 },
  ];

  // --- state, loop, quality
  let target = 0; let shown = 0; let visible = false; let raf = 0; let last = 0; let still = 0;
  const frames = []; let level = 0;
  const LEVELS = [{ dpr: 2, shadow: 2048, on: true }, { dpr: 1.25, shadow: 1024, on: true }, { dpr: 1, shadow: 0, on: false }];
  function applyLevel(n) {
    level = n; const L = LEVELS[n]; renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, L.dpr)); renderer.shadowMap.enabled = L.on; key.castShadow = L.on;
    if (L.on) { key.shadow.mapSize.set(L.shadow, L.shadow); key.shadow.map?.dispose(); key.shadow.map = null; }
    scene.traverse((o) => { if (o.material) { const ms = Array.isArray(o.material) ? o.material : [o.material]; ms.forEach((m) => { m.needsUpdate = true; }); } });
    resize();
  }
  function resize() { const w = canvas.clientWidth || 800; const h = canvas.clientHeight || 450; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); film?.resize(w, h); }
  const setFade = (f) => {
    for (const m of fading) { const o = f * (baseOpacity.get(m) ?? 1); const tr = f < 0.999 || m === M.ring; if (tr !== m.transparent) m.needsUpdate = true; m.transparent = tr; m.opacity = o; m.depthWrite = f > 0.5 && m !== M.shadow; }
    armMeshes.forEach((m) => { m.visible = f > 0.01; }); wires.forEach((w) => { w.visible = f > 0.01; }); mat.visible = ground.visible = fx.visible = f > 0.01;
  };

  const tmp = new THREE.Vector3(); const axis = new THREE.Vector3(); const side = new THREE.Vector3(); const box = new THREE.Box3();
  // the Blender film draws everything of the section: the arm, the cell, Romo, the head taken apart. Three.js draws nothing while it plays (no renderer.render, no overlay);
  // it only places the HTML labels of the exploded head, from the same parts, camera and offsets as the film (the loop below: LABELS_FROM)
  const LABELS_FROM = 0.94; let full = false;                                              // full: the exports and benches below draw the Three.js scene whatever the film does
  const filmOn = () => !!film?.active && !full;
  let syncW = 0; let syncH = 0;
  function syncFilm() { const w = canvas.clientWidth; const h = canvas.clientHeight; if (w > 0 && h > 0 && (w !== syncW || h !== syncH)) { syncW = w; syncH = h; film.resize(w, h); } }   // the film is centred on the real size of the stage, whenever the observer has or has not run yet
  function frame(p, mx, my) {
    if (filmOn()) {
      syncFilm();
      film.show(p); captions(p);
      if (p < LABELS_FROM) { for (const t of tags) t.el.style.opacity = '0'; return; }
      const sf = stateAt(p, [0, 0], waypoints, floorZ); setPose(sf.q); setJaw(sf.jaw); world.updateMatrixWorld(true);
      explodeHead(sf); aimCamera(p); placeTags(sf); return;
    }
    const st = stateAt(p, [mx, my], waypoints, floorZ);
    if (window.__poseOverride) st.q = window.__poseOverride;
    if (window.__stateOverride) Object.assign(st, window.__stateOverride);                  // for captures: e.g. {explode: 0, dim: 1, arm: 0, jaw: 0.4}
    setPose(st.q); setJaw(st.jaw); world.updateMatrixWorld(true);
    const S = st.stage; const ease = (k) => 1 - (1 - k) ** 3;
    // the cell is built like Lego: each group drops in, one after the other, as the first steps go by
    const drop = (g, k, h) => { g.visible = k > 0.001; g.position.y = (g.userData.y0 ?? 0) + (1 - ease(k)) * h; };
    drop(matG, S.mat, 0.14); drop(marksPlane, S.marks, 0.03); drop(binG, S.bin, 0.16); camsG.forEach((g, i) => drop(g, S.cams[i], 0.14));
    // the pieces fall on the pick zone one after the other
    PIECES.forEach((m, i) => { const k = S.pieces[i]; m.visible = k > 0.001; m.position.y = m.userData.at.y + STAR_H / 2 + (1 - ease(k)) * 0.22; m.rotation.y = (1 - k) * 4; });
    // the star: on the mat, in the jaw, or put down in the exchange zone
    star.rotation.y = 0.4; star.visible = S.pieces[3] > 0.001;
    if (st.carry) { const j = jawPose(); star.position.set(j.mid.x, Math.max(MAT_TOP, j.mid.y - CARRY_DY), j.mid.z); star.rotation.y = 0.4 + j.yaw - picked.yaw; }
    else if (st.placed) { star.position.copy(dropped.mid).setY(MAT_TOP); star.rotation.y = 0.4 + dropped.yaw - picked.yaw; }
    else { star.position.copy(starAt(ZONES.star)); star.position.y += (1 - ease(S.pieces[3])) * 0.22; star.rotation.y = 0.4 + (1 - S.pieces[3]) * 4; }
    ring.visible = !st.carry && !st.placed && S.choose > 0.01; baseOpacity.set(M.ring, S.choose);
    updateRomo(p); setFade(st.arm); updateWires();
    // the scan, the boxes, the measure and the exchange square belong to their step
    const a = st.arm;
    camsG.forEach((g, i) => { const k = S.cams[i]; g.userData.line.opacity = Math.min(1, 0.22 * k + 0.5 * S.beams) * k * a; g.userData.fill.opacity = (0.018 * k + 0.06 * S.beams) * k * a; g.userData.lens.material.opacity = k * a; });
    FX.scan.opacity = 0.95 * S.beams * a; scanBar.visible = S.beams > 0.01;
    const dimScene = smooth(0.03, 0.08, p) * (1 - smooth(0.8, 0.88, p));                                     // the steps play in the half dark; the head is lit again at the end
    scene.environmentIntensity = 0.9 - 0.42 * dimScene; key.intensity = KEY0 * (1 - 0.38 * dimScene);
    scanBar.position.x = lerp(pz.x[0], pz.x[1], S.sweep);
    FX.boxCold.opacity = 0.85 * S.boxes * a * (1 - 0.6 * S.choose); FX.boxStar.opacity = 0.95 * S.boxes * a; FX.boxStar.color.lerpColors(COLD, HOT, S.choose);
    boxes.forEach((b, i) => { b.visible = S.boxes > 0.01 && (i < 3 ? S.pieces[i] > 0.9 : S.pieces[3] > 0.9); });
    FX.measure.opacity = S.measure * a; measureG.visible = S.measure > 0.01; measureG.rotation.y = 0.4 + dropped.yaw - picked.yaw; measureG.scale.x = 0.4 + 0.6 * S.measure;
    FX.exchange.opacity = 0.9 * S.exchange * a; exchG.visible = S.exchange > 0.01; exchG.scale.setScalar(1 + 0.05 * Math.sin(p * 260));
    for (const [m, base] of headMats) { m.color.copy(base).multiplyScalar(st.dim); m.envMapIntensity = st.dim; }
    explodeHead(st);
    aimCamera(p);
    key.target.position.copy(toWorld([0.12, 0, floorZ])); key.position.copy(key.target.position).add(new THREE.Vector3(0.5, 1.1, 0.7));
    renderer.render(scene, camera);
    captions(p); placeTags(st);
  }
  function aimCamera(p) {
    const cam = window.__camOverride ?? cameraAt(camKeys, p);                               // __camOverride: {pos, target, fov} in scene metres, for close-up captures
    if (filmOn()) applyFilmView(camera, film.rect, canvas.clientWidth || film.rect.w, canvas.clientHeight || film.rect.h);   // the very frame of the film (16:9, centred)
    else { camera.clearViewOffset(); camera.aspect = (canvas.clientWidth || 800) / (canvas.clientHeight || 450); }
    camera.position.set(...cam.pos); camera.fov = cam.fov; camera.updateProjectionMatrix(); camera.lookAt(...cam.target);
  }
  function captions(p) {
    if (hint) hint.style.opacity = (1 - smooth(0.045, 0.075, p)).toFixed(3);                  // the scroll hint is for the opening only: it never lands on the cell
    caps.forEach((c) => { const [a, b] = [Number(c.dataset.from), Number(c.dataset.to)]; const f = Math.min(0.04, (b - a) / 3); const k = Math.min(a <= 0 ? 1 : smooth(a, a + f, p), 1 - smooth(b - f, b, p)); c.style.opacity = k.toFixed(3); c.style.transform = `translateY(${((1 - k) * 18).toFixed(1)}px)`; c.style.visibility = k < 0.01 ? 'hidden' : 'visible'; });
  }
  function placeTags(st) {
    const [cw, ch] = [canvas.clientWidth, canvas.clientHeight]; const ex = st.explode; const shown = [];
    tags.forEach((t, i) => {                                                  // the labels come one after the other, not all at once
      const from = i * 0.06; const k = Math.min(1, smooth(from, from + 0.5, st.labels) * smooth(0.55, 0.9, ex));
      if (k < 0.01) { t.el.style.opacity = '0'; return; }
      box.setFromObject(t.part).getCenter(tmp); tmp.project(camera);
      shown.push({ t, k, x: (tmp.x * 0.5 + 0.5) * cw, y: (-tmp.y * 0.5 + 0.5) * ch });
    });
    const dy = spreadLabels(shown);                                           // two labels never sit on one another
    shown.forEach((o, n) => { o.t.el.style.opacity = String(o.k); o.t.el.style.transform = `translate(${o.x.toFixed(1)}px, ${(o.y + dy[n]).toFixed(1)}px)`; });
  }
  // head taken apart: each part leaves along the tool axis and across the arm plane
  function explodeHead(st) {
    const ex = st.explode;
    if (ex > 0.001) {
      const wr = node('joint_wrist_roll').getWorldPosition(new THREE.Vector3()); const tp = toWorld(forward(st.q).tip);
      axis.copy(tp).sub(wr).normalize();                           // offsets are in metres at full explosion
      side.set(0, 1, 0).addScaledVector(axis, -axis.y).normalize();
      for (const t of tags) {
        t.part.position.copy(t.base); t.part.parent.updateMatrixWorld(true);
        const w0 = t.part.parent.localToWorld(t.base.clone());
        tmp.copy(w0).addScaledVector(axis, t.a * ex * EXPLODE_SCALE).addScaledVector(side, t.s * ex * EXPLODE_SCALE);
        t.part.position.copy(t.part.parent.worldToLocal(tmp)); t.part.updateMatrixWorld(true);
      }
    } else for (const t of tags) t.part.position.copy(t.base);
  }

  let ticks = 0; const cpu = []; const gpu = [];
  function tick(now) {
    raf = 0; if (!visible) return;
    ticks += 1;
    const dt = Math.min(0.1, (now - (last || now)) / 1000); last = now;
    shown += (target - shown) * (1 - Math.exp(-dt * 7));
    const c0 = performance.now(); frame(shown, 0, 0); cpu.push(performance.now() - c0); if (cpu.length > 120) cpu.shift();
    if (window.__heroGpu) { renderer.getContext().finish(); gpu.push(performance.now() - c0); if (gpu.length > 120) gpu.shift(); }
    // adaptive quality: 30 slow frames in a row (over 24 ms between two frames) -> one level lower
    if (dt > 0) { frames.push(dt * 1000); if (frames.length > 60) frames.shift(); }
    if (frames.length >= 30 && level < LEVELS.length - 1 && frames.slice(-30).every((f) => f > 24)) { applyLevel(level + 1); frames.length = 0; }
    const moving = Math.abs(target - shown) > 1e-4 || !!film?.busy;
    still = moving ? 0 : still + 1;
    if (still < 3) raf = requestAnimationFrame(tick);                         // at rest nothing is drawn: no battery spent
  }
  const wake = () => { still = 0; if (visible && !raf) { last = performance.now() - 16; raf = requestAnimationFrame(tick); } };

  resize(); applyLevel(0);
  window.__hero = { film,
    // the few numbers of the scene that tools/make-film-data.mjs cannot compute (they come from the loaded models): camera keys and the star put down, in the twin frame
    filmConst() {
      const r5 = (x) => Math.round(x * 1e5) / 1e5; world.updateMatrixWorld(true);
      const tw = (v) => { const l = mat.worldToLocal(new THREE.Vector3(...(Array.isArray(v) ? v : v.toArray()))); return [r5(l.x), r5(-l.z), r5(l.y)]; };
      return { camKeys: camKeys.map((k) => ({ p: k.p, pos: tw(k.pos), target: tw(k.target), fov: k.fov })), placed: { pos: tw(dropped.mid), yaw: r5(0.4 + dropped.yaw - picked.yaw - mat.rotation.y) },
        romo: { drop: ROMO_DROP, rest: ROMO_REST, reach: ROMO_REACH }, matTop: MAT_TOP, matYaw: r5(mat.rotation.y) };
    },
    // everything the Blender film needs at scroll p, in the twin frame (x, y, z up, metres): camera, arm angles, star, stage of the build, Romo. Exported to tools/film-data.json (see tools/make-film.py)
    filmState(p) {
      const r5 = (x) => Math.round(x * 1e5) / 1e5; const st0 = stateAt(p, [0, 0], waypoints, floorZ);
      full = true; frame(p, 0, 0); full = false; world.updateMatrixWorld(true);
      const tw = (v) => { const l = mat.worldToLocal(new THREE.Vector3(...(Array.isArray(v) ? v : v.toArray()))); return [r5(l.x), r5(-l.z), r5(l.y)]; };
      const cam = cameraAt(camKeys, p); const dd = clamp((p - ROMO_DROP.from) / (ROMO_DROP.to - ROMO_DROP.from), 0, 1); const kk = smooth(0.7, 0.745, p); const S = st0.stage;
      return { p: r5(p), cam: { pos: tw(cam.pos), target: tw(cam.target), fov: r5(cam.fov) }, q: Object.fromEntries(Object.entries(st0.q).map(([n, v]) => [n, r5(v)])), jaw: r5(st0.jaw),
        carry: st0.carry, placed: st0.placed, star: { pos: tw(star.position), yaw: r5(star.rotation.y - mat.rotation.y) }, stage: { mat: r5(S.mat), marks: r5(S.marks), bin: r5(S.bin), pieces: S.pieces.map(r5) },
        romo: { dz: r5(ROMO_DROP.height * (1 - dd) ** 3), visible: dd > 0.0005, joints: Object.fromEntries(Object.keys(ROMO_REACH).map((n) => [n, r5(lerp(ROMO_REST[n], ROMO_REACH[n], kk))])) },
        dim: r5(smooth(0.03, 0.08, p) * (1 - smooth(0.8, 0.88, p))) };
    },
    stats: () => ({ cpu: cpu.slice(), gpu: gpu.slice(), ticks, target, shown, visible, level, frames: frames.slice(), calls: renderer.info.render.calls, triangles: renderer.info.render.triangles, geometries: renderer.info.memory.geometries, textures: renderer.info.memory.textures }), setProgress(p) { target = shown = p; wake(); }, floorZ, M,
    // fit of the gripper mounting on the recording: for each grasp (arm angles, jaw angle, the piece's place in the arm frame), where the plates' middle should move, in the tool frame
    fitMount(cases, h = 0.012) {
      const rows = cases.map((c) => { setPose(c.q); setJaw(c.jaw); world.updateMatrixWorld(true); const m = jawPose().mid; const R = new THREE.Matrix3().setFromMatrix4(link.matrixWorld); return { m: m.toArray(), d: new THREE.Vector3(c.star[0], MAT_TOP + h, -c.star[1]).sub(m).applyMatrix3(R.transpose()).toArray() }; });
      const mean = [0, 1, 2].map((k) => rows.reduce((s, r) => s + r.d[k], 0) / rows.length);
      return { mean, rows, spread: [0, 1, 2].map((k) => Math.max(...rows.map((r) => r.d[k])) - Math.min(...rows.map((r) => r.d[k]))) };
    },
    jaws: () => ({ picked: { mid: picked.mid.toArray(), gap: picked.gap }, dropped: { mid: dropped.mid.toArray(), gap: dropped.gap }, star: starAt(ZONES.star).toArray(), exchange: starAt(ZONES.exchange).toArray(), head: wa3(headMid) }),
    // the cost of a frame of the film over a scroll of the whole section (up, then down), one step every dt ms like a real scroll: what the main thread spends in frame(), and how often the exact picture was there
    async filmBench(steps = 600, dt = 16) {
      const ms = []; let exactDraws = 0; const pause = (t) => new Promise((r) => setTimeout(r, t));
      for (let k = 0; k < steps * 2; k += 1) { const p = k < steps ? k / (steps - 1) : 1 - (k - steps) / (steps - 1); const t = performance.now(); frame(p, 0, 0); ms.push(performance.now() - t); if (!film?.busy) exactDraws += 1; await pause(dt); }
      const sorted = ms.slice().sort((x, y) => x - y); const at = (q) => Number(sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * q))].toFixed(2));
      return { frames: ms.length, median: at(0.5), p95: at(0.95), p99: at(0.99), max: Number(sorted[sorted.length - 1].toFixed(2)), over50: ms.filter((x) => x > 50).length, over16: ms.filter((x) => x > 16).length, exactShare: Number((exactDraws / ms.length).toFixed(3)), cache: film?.cache.stats() };
    },
    bench(n = 300) {                                                                      // the Three.js scene alone (the fallback): draws n frames one after the other, GPU waited for: the cost of a frame without the browser's own pacing
      const ms = []; const gl = renderer.getContext(); full = true;
      for (let i = 0; i < n; i += 1) { const t = performance.now(); frame(i / (n - 1), 0, 0); gl.finish(); ms.push(performance.now() - t); }
      full = false;
      ms.sort((x, y) => x - y); const at = (q) => Number(ms[Math.min(n - 1, Math.floor(n * q))].toFixed(2));
      return { frames: n, median: at(0.5), p95: at(0.95), max: Number(ms[n - 1].toFixed(2)), dpr: renderer.getPixelRatio(), size: [canvas.width, canvas.height] };
    } };

  if (reduced) {                                                                           // one still frame, nothing moves
    section.classList.add('static'); frame(0.3, 0, 0); caps.forEach((c) => { c.style.opacity = '1'; c.style.transform = 'none'; c.style.visibility = 'visible'; });
    new ResizeObserver(() => { resize(); frame(0.3, 0, 0); }).observe(canvas);
    return { dispose() { renderer.dispose(); } };
  }
  const trigger = ScrollTrigger.create({ trigger: section, start: 'top top', end: 'bottom bottom', onUpdate: (self) => { target = self.progress; wake(); }, onToggle: (self) => { visible = self.isActive || visible; wake(); } });
  if (film) { film.onChange = wake; let was = film.active; const poll = setInterval(() => { if (film.active !== was) { was = film.active; wake(); } if (performance.now() > 30000) clearInterval(poll); }, 400); }          // the film became ready while the visitor stands still: draw it
  new IntersectionObserver((e) => { visible = e[0].isIntersecting; if (visible) wake(); }, { rootMargin: '10% 0px' }).observe(section);
  new ResizeObserver(() => { resize(); wake(); still = 0; }).observe(canvas);
  target = shown = trigger.progress; visible = true; frame(shown, 0, 0); visible = false;
  // for captures: ?robot=0.45 puts the page at that moment of the scroll
  const q = new URLSearchParams(location.search);
  if (q.has('robot')) {
    const p = clamp(Number(q.get('robot')), 0, 1);
    document.documentElement.style.scrollBehavior = 'auto';
    scrollTo(0, section.getBoundingClientRect().top + scrollY + p * (section.offsetHeight - innerHeight));
    target = shown = p; visible = true; frame(p, 0, 0); raf = requestAnimationFrame(tick);
  }
  return { dispose() { trigger.kill(); renderer.dispose(); } };
}
