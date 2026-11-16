import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { STLLoader } from 'three/addons/loaders/STLLoader.js';

THREE.Object3D.DEFAULT_UP.set(0, 0, 1);            // world frame of the twin: z up, x right / y up in the top view

const W = 640, H = 360;
const JOINTS = ['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll', 'gripper'];
const GRIPPER_CLOSED_DEG = -8.0, GRIPPER_DEG_PER_PERCENT = 1.322;   // same as robot_control/twin/arm.py (measured)
const CAM_NAMES = ['dessus', 'pc', 'paysage'];
const CAM_COLORS = { dessus: 0xff5d5d, paysage: 0x5dd28a, pc: 0x5da8ff };
const $ = (id) => document.getElementById(id);

// --- conversion LeRobot -> URDF (same as robot_control/twin/arm.py) -------------------------------------------------
const jointOffsets = [0, 0, 0, 0, 0];                // degrees to add to LeRobot's values: their zero is not the model's (calibrated)
function toRadians(values) {
  const out = {};
  JOINTS.slice(0, 5).forEach((n, i) => { out[n] = (values[i] + jointOffsets[i]) * Math.PI / 180; });
  out.gripper = (GRIPPER_CLOSED_DEG + GRIPPER_DEG_PER_PERCENT * values[5]) * Math.PI / 180;
  return out;
}

// --- scene ----------------------------------------------------------------------------------------------------------
const scene = new THREE.Scene();
scene.add(new THREE.AmbientLight(0xffffff, 1.1));
const sun = new THREE.DirectionalLight(0xffffff, 1.3); sun.position.set(0.3, -0.6, 1.2); scene.add(sun);
const sun2 = new THREE.DirectionalLight(0xffffff, 0.5); sun2.position.set(-0.5, 0.5, 0.6); scene.add(sun2);
scene.traverse((o) => { if (o.isLight) { o.layers.enable(1); o.layers.enable(2); } });   // lights must be seen by the overlay cameras

const holder = $('view3d');
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
holder.appendChild(renderer.domElement);
const viewCamera = new THREE.PerspectiveCamera(40, 1, 0.02, 20);
viewCamera.position.set(0.28, -0.95, 0.75); viewCamera.up.set(0, 0, 1);
const controls = new OrbitControls(viewCamera, renderer.domElement);
controls.target.set(0.28, -0.18, 0.05); controls.update();

const ground = new THREE.Mesh(new THREE.PlaneGeometry(3, 3), new THREE.MeshBasicMaterial({ color: 0x20252d }));
ground.position.set(0.28, -0.18, -0.004); scene.add(ground);
const axes = new THREE.AxesHelper(0.1); scene.add(axes);

// --- calibration ------------------------------------------------------------------------------------------------------
let calibration = null;
function rodrigues(rvec) {
  const v = new THREE.Vector3(...rvec), angle = v.length(), m = new THREE.Matrix4();
  if (angle > 1e-12) m.makeRotationAxis(v.clone().normalize(), angle);
  return m;
}
function makeCamera(c) {
  const e = rodrigues(c.rvec).elements, t = new THREE.Vector3(...c.tvec);
  const x = new THREE.Vector3(e[0], e[4], e[8]), y = new THREE.Vector3(e[1], e[5], e[9]), z = new THREE.Vector3(e[2], e[6], e[10]);
  const centre = x.clone().multiplyScalar(-t.x).addScaledVector(y, -t.y).addScaledVector(z, -t.z);
  const cam = new THREE.PerspectiveCamera(2 * Math.atan(H / 2 / c.f) * 180 / Math.PI, W / H, 0.01, 10);
  cam.matrixAutoUpdate = false;
  cam.matrix.makeBasis(x, y.clone().negate(), z.clone().negate()).setPosition(centre);   // OpenCV axes -> three.js axes
  cam.updateMatrixWorld(true);
  cam.userData = { f: c.f, k1: c.k1, centre };
  return cam;
}
function movedCamera(dataset, episode) {
  const samples = calibration.moved_poses.filter((p) => p.dataset === dataset).sort((a, b) => a.episode - b.episode);
  if (!samples.length) return calibration.cameras.pc;
  let chosen = samples[0];
  for (const s of samples) if (s.episode <= episode) chosen = s;
  return chosen.camera;
}

// --- layers: 0 = 3D view, 1 = what camera views overlay (arm, markers), 2 = the simulated mat --------------------------
const LAYER_CAM = 1, LAYER_MAT = 2;
let photoMat = null, markerLines = [], frusta = [], sceneSpec = null, pieceMesh = null;

const srgb = (c) => new THREE.Color().setRGB(c[0] / 255, c[1] / 255, c[2] / 255, THREE.SRGBColorSpace);
function addStatic(obj) { obj.layers.enable(LAYER_MAT); scene.add(obj); return obj; }
function slab(x, y, z0, z1, material) {                   // a box between two heights over a rectangle [x0,x1] x [y0,y1]
  const m = new THREE.Mesh(new THREE.BoxGeometry(x[1] - x[0], y[1] - y[0], z1 - z0), material);
  m.position.set((x[0] + x[1]) / 2, (y[0] + y[1]) / 2, (z0 + z1) / 2); return m;
}
const textureLoader = new THREE.TextureLoader();
function loadTexture(url) { const t = textureLoader.load(url); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t; }

function buildScene(spec) {
  const { table, mat } = spec;
  addStatic(slab(table.x, table.y, table.top_z - 0.03, table.top_z, new THREE.MeshBasicMaterial({ color: srgb(table.color) })));
  addStatic(slab(mat.x, mat.y, -mat.thickness, 0, new THREE.MeshStandardMaterial({ color: srgb(mat.color), roughness: 0.9 })));
  const top = new THREE.Mesh(new THREE.PlaneGeometry(mat.x[1] - mat.x[0], mat.y[1] - mat.y[0]), new THREE.MeshBasicMaterial({ map: loadTexture('/data/scene/mat.png') }));
  top.position.set((mat.x[0] + mat.x[1]) / 2, (mat.y[0] + mat.y[1]) / 2, 0.0001); addStatic(top);
  // photo of the mat (median of the top camera), only to compare with the simulated mat
  const [px0, px1, py0, py1] = calibration.mat_extent || [-0.115, 0.65, -0.48, 0.115];
  photoMat = new THREE.Mesh(new THREE.PlaneGeometry(px1 - px0, py1 - py0), new THREE.MeshBasicMaterial({ map: loadTexture('/calibration/mat_top_view.png') }));
  photoMat.position.set((px0 + px1) / 2, (py0 + py1) / 2, 0.00015); photoMat.visible = false; addStatic(photoMat);
  for (const tape of spec.tapes) {
    addStatic(slab(tape.x, tape.y, 0.0002, 0.0004, new THREE.MeshBasicMaterial({ color: srgb(tape.color) })));
  }
  for (const mk of spec.markers) {
    const side = mk.size + 2 * mk.border;
    const plane = new THREE.Mesh(new THREE.PlaneGeometry(side, side), new THREE.MeshBasicMaterial({ map: loadTexture(`/data/scene/marker_${mk.id}.png`) }));
    plane.position.set(mk.x, mk.y, 0.0005); plane.rotation.z = mk.yaw; addStatic(plane);
    const half = mk.size / 2, c = Math.cos(mk.yaw), s = Math.sin(mk.yaw);
    const pts = [[-1, 1], [1, 1], [1, -1], [-1, -1]].map(([a, b]) => new THREE.Vector3(mk.x + c * a * half - s * b * half, mk.y + s * a * half + c * b * half, 0.0007));
    const line = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: 0xff2222 }));
    line.layers.enable(LAYER_CAM); scene.add(line); markerLines.push(line);          // red outline: drawn over the real image to check alignment
  }
  // The zones are bounded by the printed lines (not by the tape): drawn in the 3D view only, to check them against the mat.
  for (const [name, z] of Object.entries(spec.zones || {})) {
    const pts = [[z.x[0], z.y[0]], [z.x[1], z.y[0]], [z.x[1], z.y[1]], [z.x[0], z.y[1]]].map(([x, y]) => new THREE.Vector3(x, y, 0.0015));
    scene.add(new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: name === 'exchange' ? 0xff40ff : 0x40e0ff })));
  }
  const b = spec.box, wall = b.wall, boxMaterial = new THREE.MeshStandardMaterial({ color: srgb(b.color), roughness: 0.85 });
  const bx = b.x, by = b.y;
  for (const part of [
    slab(bx, by, 0, wall, boxMaterial),                                                                                   // bottom
    slab(bx, [by[0], by[0] + wall], 0, b.height, boxMaterial), slab(bx, [by[1] - wall, by[1]], 0, b.height, boxMaterial),  // front, back
    slab([bx[0], bx[0] + wall], by, 0, b.height, boxMaterial), slab([bx[1] - wall, bx[1]], by, 0, b.height, boxMaterial),  // left, right
  ]) addStatic(part);
}

function pieceGeometry(spec, shape) {
  const h = spec.piece_height, p = spec.piece_shapes[shape];
  if (shape === 'circle') return new THREE.CylinderGeometry(p.diameter / 2, p.diameter / 2, h, 48).rotateX(Math.PI / 2).translate(0, 0, h / 2);
  if (shape === 'hexagon') return new THREE.CylinderGeometry(p.circumradius, p.circumradius, h, 6).rotateX(Math.PI / 2).translate(0, 0, h / 2);
  const outline = new THREE.Shape();
  if (shape === 'triangle') {
    const r = p.side / Math.sqrt(3);
    for (let k = 0; k < 3; k++) { const a = Math.PI / 2 + k * 2 * Math.PI / 3; k ? outline.lineTo(r * Math.cos(a), r * Math.sin(a)) : outline.moveTo(r * Math.cos(a), r * Math.sin(a)); }
  } else {
    for (let k = 0; k < 10; k++) {
      const a = Math.PI / 2 + k * Math.PI / 5, r = k % 2 ? p.outer_radius * p.inner_ratio : p.outer_radius;
      k ? outline.lineTo(r * Math.cos(a), r * Math.sin(a)) : outline.moveTo(r * Math.cos(a), r * Math.sin(a));
    }
  }
  return new THREE.ExtrudeGeometry(outline, { depth: h, bevelEnabled: false });
}
function makePiece(spec, shape) {
  const mesh = new THREE.Mesh(pieceGeometry(spec, shape), new THREE.MeshStandardMaterial({ color: srgb(spec.piece_shapes[shape].color), roughness: 0.6 }));
  mesh.layers.set(0); mesh.layers.enable(LAYER_MAT); scene.add(mesh); return mesh;
}
function buildFrusta(cams) {
  frusta.forEach((f) => scene.remove(f)); frusta = [];
  for (const name of CAM_NAMES) {
    const cam = cams[name], c = cam.userData.centre;
    const hw = 0.5 * W / cam.userData.f, hh = 0.5 * H / cam.userData.f, d = 0.18;
    const corners = [[-hw, -hh], [hw, -hh], [hw, hh], [-hw, hh]].map(([a, b]) => new THREE.Vector3(a * d, -b * d, -d).applyMatrix4(cam.matrix));
    const pts = [];
    corners.forEach((p, i) => { pts.push(c, p, p, corners[(i + 1) % 4]); });
    const lines = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: CAM_COLORS[name] }));
    scene.add(lines); frusta.push(lines);
  }
}

// --- URDF arm -----------------------------------------------------------------------------------------------------------
const stlLoader = new STLLoader();
const stlCache = new Map();
function loadStl(url) {
  if (!stlCache.has(url)) stlCache.set(url, new Promise((res, rej) => stlLoader.load(url, res, undefined, rej)));
  return stlCache.get(url);
}
const num = (s) => (s || '0 0 0').trim().split(/\s+/).map(Number);
function applyOrigin(obj, node) {
  const o = node && node.querySelector(':scope > origin');
  if (!o) return;
  const [x, y, z] = num(o.getAttribute('xyz')), [r, p, w] = num(o.getAttribute('rpy'));
  obj.position.set(x, y, z); obj.rotation.set(r, p, w, 'ZYX');      // URDF: R = Rz(yaw) Ry(pitch) Rx(roll)
}

async function buildArm(urdfText, style) {
  const doc = new DOMParser().parseFromString(urdfText, 'text/xml');
  const links = {}, joints = {}, root = new THREE.Group();
  const meshJobs = [];
  for (const link of doc.querySelectorAll('robot > link')) {
    const g = new THREE.Group(); links[link.getAttribute('name')] = g;
    for (const vis of link.querySelectorAll(':scope > visual')) {
      const mesh = vis.querySelector('geometry > mesh'); if (!mesh) continue;
      const material = vis.querySelector(':scope > material')?.getAttribute('name');
      const holder = new THREE.Group(); applyOrigin(holder, vis); g.add(holder);
      const color = material === 'sts3215' ? style.dark : style.body;
      meshJobs.push(loadStl('/model/' + mesh.getAttribute('filename')).then((geo) => {
        const m = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({
          color, roughness: 0.55, metalness: 0.05, transparent: style.opacity < 1, opacity: style.opacity, depthWrite: style.opacity >= 1 }));
        m.layers.enable(LAYER_CAM); holder.add(m);
      }));
    }
  }
  const children = new Set();
  for (const j of doc.querySelectorAll('robot > joint')) {
    const parent = j.querySelector('parent').getAttribute('link'), child = j.querySelector('child').getAttribute('link');
    const origin = new THREE.Group(); applyOrigin(origin, j);
    const rot = new THREE.Group(); origin.add(rot); rot.add(links[child]);
    links[parent].add(origin); children.add(child);
    const axis = new THREE.Vector3(...num(j.querySelector('axis')?.getAttribute('xyz') || '0 0 1'));
    joints[j.getAttribute('name')] = { rot, axis, type: j.getAttribute('type') };
  }
  root.add(links['base_link']);
  const tool = new THREE.Object3D();                       // site "gripperframe" of the MJCF, in the frame of the gripper body
  tool.position.set(-0.0079, -0.000218121, -0.0981274); tool.quaternion.set(0, 0.707107, 0, 0.707107);
  links['gripper_link'].add(tool);
  await Promise.all(meshJobs);
  const set = (angles) => {
    for (const [name, q] of Object.entries(angles)) {
      const j = joints[name]; if (j && j.type === 'revolute') j.rot.quaternion.setFromAxisAngle(j.axis, q);
    }
  };
  root.traverse((o) => { if (o.isMesh) o.layers.enable(LAYER_CAM); });
  return { root, set, tool };
}

// --- base pose ------------------------------------------------------------------------------------------------------------
const basePose = { x: 0.28, y: 0.02, z: 0.0, yaw: -90 };
let calibratedPose = null, poseIsManual = false;
const armBase = new THREE.Group(); scene.add(armBase);
function applyBase() {
  armBase.position.set(basePose.x, basePose.y, basePose.z);
  armBase.rotation.set(0, 0, basePose.yaw * Math.PI / 180);
  $('pose').value = JSON.stringify({ x_m: +basePose.x.toFixed(4), y_m: +basePose.y.toFixed(4), z_m: +basePose.z.toFixed(4), yaw_deg: +basePose.yaw.toFixed(2) });
  const status = $('poseStatus'); if (status) { status.textContent = poseIsManual ? 'réglée à la main (pas la pose calibrée)' : (calibratedPose ? 'calibrée (calibration/twin/arm_base.json)' : 'valeur de départ (pas de calibration)'); status.style.color = poseIsManual ? 'var(--accent)' : 'var(--ok)'; }
  dirty = true;
}
function makeSliders(container, specs, onChange) {
  for (const s of specs) {
    const row = document.createElement('div'); row.className = 'row';
    row.innerHTML = `<span>${s.label}</span><input type="range" min="${s.min}" max="${s.max}" step="${s.step}" value="${s.value}"><output></output>`;
    const input = row.querySelector('input'), out = row.querySelector('output');
    const show = () => { out.textContent = (+input.value).toFixed(s.digits ?? 2) + (s.unit || ''); };
    input.addEventListener('input', () => { show(); onChange(s.key, +input.value); }); show();
    container.appendChild(row); s.input = input; s.show = show;
  }
}

// --- camera views -----------------------------------------------------------------------------------------------------------
const camViews = [];
const r2 = new THREE.WebGLRenderer({ antialias: false, alpha: true, preserveDrawingBuffer: true });
r2.setSize(W, H, false); r2.setPixelRatio(1);
const rt = new THREE.WebGLRenderTarget(W, H, { samples: 4 });
const quadScene = new THREE.Scene(), quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
const quadMat = new THREE.ShaderMaterial({
  uniforms: { uScene: { value: rt.texture }, uReal: { value: null }, uRealOpacity: { value: 1 }, uSimOpacity: { value: 0.85 },
              uF: { value: 600 }, uK1: { value: 0 }, uSize: { value: new THREE.Vector2(W, H) } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }',
  fragmentShader: `
    varying vec2 vUv; uniform sampler2D uScene, uReal; uniform float uRealOpacity, uSimOpacity, uF, uK1; uniform vec2 uSize;
    void main(){
      vec2 px = vec2(vUv.x * uSize.x, (1.0 - vUv.y) * uSize.y);          // pixel of the real (distorted) image, y down
      vec2 xd = (px - 0.5 * uSize) / uF, xu = xd;
      for (int i = 0; i < 10; i++) { xu = xd / (1.0 + uK1 * dot(xu, xu)); }   // undo the lens distortion of the model
      vec2 pu = xu * uF + 0.5 * uSize;
      vec4 sim = texture2D(uScene, vec2(pu.x / uSize.x, 1.0 - pu.y / uSize.y));
      vec3 real = texture2D(uReal, vUv).rgb;
      vec3 base = real * uRealOpacity;
      gl_FragColor = vec4(mix(base, sim.rgb, sim.a * uSimOpacity), 1.0);
      #include <colorspace_fragment>
    }`,
});
quadScene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), quadMat));
const blank = new THREE.DataTexture(new Uint8Array([20, 20, 20, 255]), 1, 1); blank.needsUpdate = true;

function buildCamViews() {
  const box = $('cams'); box.innerHTML = '';
  CAM_NAMES.forEach((name) => {
    const wrap = document.createElement('div'); wrap.className = 'cam';
    wrap.innerHTML = `<div class="title"><span>${name}</span><span class="info"></span></div>`;
    const canvas = document.createElement('canvas'); canvas.width = W; canvas.height = H; wrap.appendChild(canvas); box.appendChild(wrap);
    canvas.addEventListener('click', () => wrap.classList.toggle('big'));
    camViews.push({ name, canvas, ctx: canvas.getContext('2d'), texture: null, info: wrap.querySelector('.info') });
  });
}
function renderCameraViews(cams) {
  const showMat = $('showMatInCams').checked;
  quadMat.uniforms.uRealOpacity.value = +$('realOpacity').value;
  quadMat.uniforms.uSimOpacity.value = +$('simOpacity').value;
  camViews.forEach((v) => {
    const cam = cams[v.name]; if (!cam) return;
    cam.layers.set(LAYER_CAM); if (showMat) cam.layers.enable(LAYER_MAT);
    r2.setRenderTarget(rt); r2.setClearColor(0x000000, 0); r2.clear(); r2.render(scene, cam);
    r2.setRenderTarget(null);
    quadMat.uniforms.uF.value = cam.userData.f; quadMat.uniforms.uK1.value = cam.userData.k1;
    quadMat.uniforms.uReal.value = v.texture || blank;
    r2.render(quadScene, quadCam);
    v.ctx.drawImage(r2.domElement, 0, 0);
    v.info.textContent = `f ${cam.userData.f.toFixed(0)} px · k1 ${cam.userData.k1.toFixed(3)}`;
  });
}

// --- episode ------------------------------------------------------------------------------------------------------------------
let cams = null, episode = null, frameIndex = 0, armState = null, armAction = null, playing = false, dirty = true, loadToken = 0;
const jointValues = [0, 0, 0, 0, 0, 0];
const jointSliders = [];

function setJoints(values, action) {
  if (armState && !action) armState.set(toRadians(values));
  if (armAction && action) armAction.set(toRadians(values));
}
function loadFrameImages(i) {
  const token = ++loadToken;
  camViews.forEach((v) => {
    const file = episode.files[v.name]?.[i]; if (!file) return;
    const img = new Image();
    img.onload = () => {
      if (token !== loadToken) return;
      const tex = new THREE.Texture(img); tex.colorSpace = THREE.SRGBColorSpace; tex.needsUpdate = true;
      v.texture?.dispose(); v.texture = tex; dirty = true;
    };
    img.src = `/data/${episode.name}/${file}`;
  });
}
const toolOffset = new THREE.Vector3();
// The top camera sometimes loses the piece (hidden by the arm, odd light): then its position is taken from the tip of the
// gripper when it takes it or lets it go (that tip is within about 10 mm of the real piece, see scripts/fit_arm_pose.py).
function fillMissingPiecePositions(meta) {
  const p = meta.piece; if (!p) return;
  const tipAt = (i) => { armState.set(toRadians(meta.state[i])); armBase.updateMatrixWorld(true); const v = armState.tool.localToWorld(toolOffset.clone()); return [v.x, v.y]; };
  if (!p.start && p.pick != null) { p.start = tipAt(p.pick); p.estimated = (p.estimated || []).concat('départ'); }
  if (!p.end && p.release != null) { p.end = tipAt(p.release); p.estimated = (p.estimated || []).concat('arrivée'); }
}
function placePiece(i) {
  const p = episode?.piece; if (!p || !pieceMesh) return;
  let x, y, z = 0;
  if (p.pick != null && i >= p.pick && i <= (p.release ?? Infinity)) {      // held: it follows the tip of the gripper
    armBase.updateMatrixWorld(true);
    const v = armState.tool.localToWorld(toolOffset.clone());
    x = v.x; y = v.y; z = Math.max(0, v.z - sceneSpec.piece_height / 2);
  } else if (p.release != null && i > p.release && p.end) { [x, y] = p.end; }
  else if (p.start) { [x, y] = p.start; }
  else return;
  pieceMesh.position.set(x, y, z);
}
function showFrame(i) {
  frameIndex = i;
  $('frame').value = i;
  const guess = episode.piece?.estimated?.length ? `  ·  pièce estimée (${episode.piece.estimated.join(', ')})` : '';
  $('frameLabel').textContent = `${i + 1} / ${episode.frames}  ·  ${(i / episode.fps).toFixed(1)} s${guess}`;
  armState.set(toRadians(episode.state[i])); armAction.set(toRadians(episode.action[i]));
  episode.state[i].forEach((v, k) => { jointSliders[k].input.value = v; jointSliders[k].show(); });
  placePiece(i); loadFrameImages(i); dirty = true;
}
async function loadEpisode(name) {
  const meta = await (await fetch(`/data/${name}/meta.json`)).json();
  meta.name = name; episode = meta;
  if (pieceMesh) { scene.remove(pieceMesh); pieceMesh = null; }
  if (meta.piece) { pieceMesh = makePiece(sceneSpec, meta.piece.shape); fillMissingPiecePositions(meta); }
  cams = {
    dessus: makeCamera(calibration.cameras.dessus),
    paysage: makeCamera(calibration.cameras.paysage),
    pc: makeCamera(movedCamera(meta.dataset, meta.episode)),
  };
  buildFrusta(cams);
  $('frame').max = meta.frames - 1;
  showFrame(0);
}

// --- main -----------------------------------------------------------------------------------------------------------------------
function resize() {
  const w = holder.clientWidth, h = holder.clientHeight;
  renderer.setSize(w, h, false); viewCamera.aspect = w / h; viewCamera.updateProjectionMatrix(); dirty = true;
}
addEventListener('resize', resize);
controls.addEventListener('change', () => { dirty = true; });

async function main() {
  buildCamViews();
  calibration = await (await fetch('/calibration/cameras.json')).json();
  sceneSpec = await (await fetch('/calibration/scene.json')).json();
  buildScene(sceneSpec);
  for (const piece of sceneSpec.pieces) { const m = makePiece(sceneSpec, piece.shape); m.position.set(piece.x, piece.y, 0); m.rotation.z = piece.yaw; if (!pieceMesh) pieceMesh = m; }
  // The first version of this page saved the base pose in the browser at every load and then let it override the calibrated
  // one (a stale -90 degrees: 54 mm off at the gripper). That key is purged; a hand-set pose now lives under a new key that is
  // only written when a slider is moved, and the page says which pose is in use.
  try { localStorage.removeItem('twin.base'); } catch (e) { /* ignore */ }
  try {
    const saved = await (await fetch('/calibration/arm_base.json')).json();
    Object.assign(basePose, { x: saved.x_m, y: saved.y_m, z: saved.z_m ?? 0, yaw: saved.yaw_deg });
    JOINTS.slice(0, 5).forEach((n, i) => { jointOffsets[i] = saved.joint_offsets_deg?.[n] ?? 0; });
    toolOffset.set(...(saved.tool_offset_m || [0, 0, 0]));
    calibratedPose = { ...basePose };
  } catch (e) { /* no calibrated pose yet: first guess */ }
  try {
    const manual = JSON.parse(localStorage.getItem('twin.base.v2') || 'null');
    if (manual) { Object.assign(basePose, manual); poseIsManual = true; }
  } catch (e) { /* ignore */ }

  const urdf = await (await fetch('/model/so101_new_calib.urdf')).text();
  armState = await buildArm(urdf, { body: 0xf4f4f0, dark: 0x2a2a2a, opacity: 1 });
  armAction = await buildArm(urdf, { body: 0xffb454, dark: 0xffb454, opacity: 0.4 });
  armBase.add(armState.root, armAction.root);

  const baseSpecs = [
    { key: 'x', label: 'x (m)', min: -0.1, max: 0.7, step: 0.001, value: basePose.x, digits: 3 },
    { key: 'y', label: 'y (m)', min: -0.5, max: 0.2, step: 0.001, value: basePose.y, digits: 3 },
    { key: 'z', label: 'hauteur (m)', min: -0.02, max: 0.05, step: 0.0005, value: basePose.z, digits: 4 },
    { key: 'yaw', label: 'cap (°)', min: -180, max: 180, step: 0.1, value: basePose.yaw, digits: 1 },
  ];
  makeSliders($('base'), baseSpecs, (k, v) => { basePose[k] = v; poseIsManual = true; applyBase(); try { localStorage.setItem('twin.base.v2', JSON.stringify(basePose)); } catch (e) { /* page works without it */ } });
  applyBase();

  const jointSpecs = JOINTS.map((n, i) => ({ key: i, label: n, min: i === 5 ? 0 : -150, max: i === 5 ? 100 : 150, step: 0.1, value: 0, digits: 1 }));
  makeSliders($('joints'), jointSpecs,
    (k, v) => { jointValues[k] = v; armState.set(toRadians(jointValues)); armAction.set(toRadians(jointValues)); dirty = true; });
  jointSliders.push(...jointSpecs);

  const list = await (await fetch('/api/episodes')).json();
  const select = $('episode');
  select.innerHTML = list.length ? list.map((n) => `<option>${n}</option>`).join('') : '<option value="">(aucun épisode exporté)</option>';
  if (!list.length) {
    cams = { dessus: makeCamera(calibration.cameras.dessus), paysage: makeCamera(calibration.cameras.paysage), pc: makeCamera(calibration.cameras.pc) };
    buildFrusta(cams);
    $('msg').textContent = "Aucun épisode exporté : lancez scripts/export_twin_episode.py. Les sliders pilotent le bras.";
  } else {
    await loadEpisode(select.value);
    $('msg').remove();
  }
  select.addEventListener('change', () => select.value && loadEpisode(select.value));
  for (const id of ['realOpacity', 'simOpacity']) {
    const el = $(id), out = el.parentElement.querySelector('output'); const show = () => { out.textContent = Math.round(el.value * 100) + ' %'; };
    el.addEventListener('input', () => { show(); dirty = true; }); show();
  }
  $('resetPose').addEventListener('click', () => {
    try { localStorage.removeItem('twin.base.v2'); } catch (e) { /* ignore */ }
    if (calibratedPose) Object.assign(basePose, calibratedPose);
    poseIsManual = false; baseSpecs.forEach((s) => { s.input.value = basePose[s.key]; s.show(); }); applyBase(); if (episode) showFrame(frameIndex);
  });
  $('showMatInCams').addEventListener('change', () => { dirty = true; });
  $('photoMat').addEventListener('change', () => { photoMat.visible = $('photoMat').checked; dirty = true; });
  $('showAction').addEventListener('change', () => { armAction.root.visible = $('showAction').checked; dirty = true; });
  $('showState').addEventListener('change', () => { armState.root.visible = $('showState').checked; dirty = true; });
  $('frame').addEventListener('input', () => episode && showFrame(+$('frame').value));
  $('play').addEventListener('click', () => { if (!episode) return; playing = !playing; $('play').textContent = playing ? '⏸ Pause' : '▶ Lecture'; last = performance.now(); acc = 0; });

  resize();
  requestAnimationFrame(loop);
  window.__twin = { get piece() { return pieceMesh; }, tcp: () => { armBase.updateMatrixWorld(true); return armState.tool.localToWorld(toolOffset.clone()).toArray(); }, get episode() { return episode; }, basePose, applyBase, showFrame, scene, get cams() { return cams; }, setView: (p, t) => { viewCamera.position.set(...p); controls.target.set(...t); controls.update(); dirty = true; } };
}
let last = 0, acc = 0;
function loop(now) {
  if (playing && episode) {
    acc += (now - last) / 1000 * +$('speed').value * episode.fps; last = now;
    while (acc >= 1) { acc -= 1; showFrame((frameIndex + 1) % episode.frames); }
  }
  if (dirty && cams) {
    dirty = false;
    renderer.render(scene, viewCamera);
    renderCameraViews(cams);
  }
  requestAnimationFrame(loop);
}
main().catch((e) => { $('msg').textContent = 'Erreur : ' + e.message; console.error(e); });
