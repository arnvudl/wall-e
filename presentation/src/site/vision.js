// Page B: the cell in 3D seen from outside or through the three cameras, and the click that turns a pixel into millimetres.
// Nothing runs on its own: a picture is drawn only when something changes (a laptop on battery stays quiet).
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import data from './vision-data.json';
import { project, backproject, povPose, heightError, stageState, TOP_Z, WIDTH, HEIGHT } from './vision-geometry.js';

const NAMES = { dessus: 'caméra du dessus', paysage: 'caméra de côté', pc: 'caméra du PC' };
const HOME = { position: new THREE.Vector3(-0.58, -1.38, 0.8), target: new THREE.Vector3(0.22, -0.2, 0.34), fov: 41 };
const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const token = (name) => new THREE.Color(getComputedStyle(document.documentElement).getPropertyValue(name).trim());
const mm = (v) => `${Math.round(v * 1000)}`.replace('-', '−');

mountNumbers();
mountPick(document.querySelector('[data-pick]'));
mountSide(document.querySelector('[data-side]'));
const root = document.querySelector('[data-vision]');
if (root) mountStage(root);

function mountNumbers() {
  const piece = data.pieces[0].centre;
  document.querySelectorAll('[data-err]').forEach((el) => { el.textContent = `${Math.round(heightError(data.cameras[el.dataset.err], piece))} mm`; });
}

function mountPick(box) {
  if (!box) return;
  const cross = box.querySelector('[data-cross]');
  const out = box.parentElement.querySelector('[data-readout]');
  const show = (u, v) => {
    const [x, y] = backproject(data.cameras.dessus, [u, v], TOP_Z);
    cross.style.left = `${(u / WIDTH) * 100}%`;
    cross.style.top = `${(v / HEIGHT) * 100}%`;
    out.textContent = `x ${mm(x)} mm · y ${mm(y)} mm`;
  };
  box.addEventListener('click', (e) => {
    const r = box.getBoundingClientRect();
    show(((e.clientX - r.left) / r.width) * WIDTH, ((e.clientY - r.top) / r.height) * HEIGHT);
  });
  show(...project(data.cameras.dessus, [...data.pieces[0].centre, TOP_Z]));
}

function mountSide(svg) {
  if (!svg) return;
  const { radius, emptySpot } = data.crosscheck;
  const mark = ([u, v], text, cls) => `<g class="${cls}"><circle cx="${u}" cy="${v}" r="${radius}"/><text x="${u}" y="${v - radius - 6}">${text}</text></g>`;
  svg.innerHTML = data.pieces.map((p) => (p.colour === 'vert' ? mark(p.side, 'non jugé', 'mute') : mark(p.side, `${p.sidePixels} px`, 'ok'))).join('')
    + mark(emptySpot.at, `vide : ${emptySpot.pixels}`, 'mute');
}

function mountStage(stage) {
  const canvas = stage.querySelector('canvas');
  const photo = stage.querySelector('[data-photo]');
  const fade = stage.querySelector('[data-fade]');
  const hint = stage.querySelector('[data-hint]');
  const tags = stage.querySelector('[data-tags]');
  const buttons = [...stage.querySelectorAll('[data-view]')];

  let renderer;
  const flat = new URLSearchParams(location.search).has('sans3d');     // ?sans3d shows the page as without WebGL
  try { renderer = flat ? null : new THREE.WebGLRenderer({ canvas, antialias: true }); } catch { renderer = null; }

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(HOME.fov, WIDTH / HEIGHT, 0.01, 10);
  camera.up.set(0, 0, 1);
  let controls = null;
  let view = 'libre';
  let frame = 0;

  const labels = Object.entries(data.cameras).map(([name, cam]) => {
    const span = document.createElement('span');
    span.textContent = NAMES[name];
    tags.append(span);
    return { span, at: new THREE.Vector3(...cam.C) };
  });

  function render() {
    if (!renderer) return;
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    const ratio = Math.min(devicePixelRatio, 2);
    if (canvas.width !== Math.round(w * ratio)) { renderer.setPixelRatio(ratio); renderer.setSize(w, h, false); }
    camera.updateMatrixWorld();
    renderer.render(scene, camera);
    for (const { span, at } of labels) {
      const p = at.clone().project(camera);
      const seen = view === 'libre' && p.z < 1 && Math.abs(p.x) < 0.96 && Math.abs(p.y) < 0.9;
      span.hidden = !seen;
      if (seen) { span.style.left = `${(p.x + 1) * 50}%`; span.style.top = `${(1 - p.y) * 50}%`; }
    }
  }

  /** Position, orientation and field of view of a viewpoint. */
  function poseOf(name) {
    if (name === 'libre') {
      const probe = new THREE.PerspectiveCamera();
      probe.up.set(0, 0, 1);
      probe.position.copy(HOME.position);
      probe.lookAt(HOME.target);
      return { position: probe.position, quaternion: probe.quaternion, fov: HOME.fov };
    }
    const { matrix, fov } = povPose(data.cameras[name]);
    const m = new THREE.Matrix4().set(...matrix);
    return { position: new THREE.Vector3().setFromMatrixPosition(m), quaternion: new THREE.Quaternion().setFromRotationMatrix(m), fov };
  }

  function arrive() {
    if (view === 'libre') {
      if (controls) { controls.enabled = true; controls.target.copy(HOME.target); controls.update(); }
    } else {
      photo.style.opacity = fade.value / 100;
    }
    render();
  }

  function go(name) {
    cancelAnimationFrame(frame);
    view = name;
    buttons.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.view === name)));
    const state = stageState(name, Boolean(renderer));
    stage.dataset.mode = !renderer ? 'flat' : name === 'libre' ? 'free' : 'pov';
    fade.disabled = !state.slider;
    hint.textContent = state.hint;
    photo.style.opacity = 0;
    if (state.photo) {
      photo.src = `./vision/pov-${state.photo}.jpg`;
      photo.alt = `La photo réelle prise par la ${NAMES[state.photo]}`;
      fade.value = 100;
    }
    if (controls) controls.enabled = false;
    if (!renderer) { photo.style.opacity = 1; return; }

    const from = { position: camera.position.clone(), quaternion: camera.quaternion.clone(), fov: camera.fov };
    const to = poseOf(name);
    const length = reduced() ? 0 : 900;
    let start = null;
    const step = (now) => {
      start ??= now;
      const t = length ? Math.min(1, (now - start) / length) : 1;
      const k = t * t * (3 - 2 * t);
      camera.position.lerpVectors(from.position, to.position, k);
      camera.quaternion.slerpQuaternions(from.quaternion, to.quaternion, k);
      camera.fov = from.fov + (to.fov - from.fov) * k;
      camera.updateProjectionMatrix();
      render();
      if (t < 1) frame = requestAnimationFrame(step); else arrive();
    };
    frame = requestAnimationFrame(step);
  }

  buttons.forEach((b) => b.addEventListener('click', () => go(b.dataset.view)));
  fade.addEventListener('input', () => { photo.style.opacity = fade.value / 100; });

  if (!renderer) { stage.querySelector('[data-view="libre"]').hidden = true; go('dessus'); return; }
  photo.style.opacity = 0;
  stage.dataset.mode = 'free';

  const first = poseOf('libre');
  camera.position.copy(first.position);
  camera.quaternion.copy(first.quaternion);
  controls = new OrbitControls(camera, canvas);
  controls.enableZoom = false;                       // the wheel keeps scrolling the page
  controls.enablePan = false;
  controls.maxPolarAngle = Math.PI * 0.46;
  controls.target.copy(HOME.target);
  controls.update();
  controls.addEventListener('change', () => { if (view === 'libre') render(); });
  new ResizeObserver(render).observe(canvas);
  buildCell(scene, render);
  render();
}

function buildCell(scene, render) {
  const salmon = token('--salmon');
  const ink = token('--accent-ink');
  scene.background = token('--paper-1');
  scene.add(new THREE.HemisphereLight(0xffffff, 0x8a8f95, 2.2));
  const sun = new THREE.DirectionalLight(0xffffff, 1.4);
  sun.position.set(-0.4, -0.6, 1);
  scene.add(sun);
  const solid = (color, extra) => new THREE.MeshStandardMaterial({ color, roughness: 0.7, ...extra });
  const at = (mesh, x, y, z) => { mesh.position.set(x, y, z); scene.add(mesh); return mesh; };

  at(new THREE.Mesh(new THREE.BoxGeometry(0.86, 0.66, 0.02), solid(0xe9e9e6)), 0.265, -0.181, -0.0115);
  const [x0, x1] = data.mat.x;
  const [y0, y1] = data.mat.y;
  const texture = new THREE.TextureLoader().load('./vision/tapis.jpg', render);
  texture.colorSpace = THREE.SRGBColorSpace;
  at(new THREE.Mesh(new THREE.PlaneGeometry(x1 - x0, y1 - y0), new THREE.MeshBasicMaterial({ map: texture })), (x0 + x1) / 2, (y0 + y1) / 2, 0);

  // the four pieces, with the outline the top camera measured
  for (const p of data.pieces) {
    const shape = new THREE.Shape(p.outline.map(([x, y]) => new THREE.Vector2(x, y)));
    const body = new THREE.ExtrudeGeometry(shape, { depth: TOP_Z, bevelEnabled: false });
    at(new THREE.Mesh(body, solid(new THREE.Color(`rgb(${p.rgb.join(',')})`))), 0, 0, 0);
  }

  const white = solid(0xf2f2ef);                     // the bin, 12 x 8.4 x 6 cm, open
  for (const [w, d, h, x, y, z] of [[0.12, 0.084, 0.003, 0.265, -0.348, 0.0015], [0.12, 0.003, 0.06, 0.265, -0.3075, 0.03], [0.12, 0.003, 0.06, 0.265, -0.3885, 0.03], [0.003, 0.084, 0.06, 0.2065, -0.348, 0.03], [0.003, 0.084, 0.06, 0.3235, -0.348, 0.03]]) {
    at(new THREE.Mesh(new THREE.BoxGeometry(w, d, h), white), x, y, z);
  }

  // the cameras: a body, the cone of what they see, and the rays of the top camera to the pieces
  const line = (points, color) => scene.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(points), new THREE.LineBasicMaterial({ color })));
  for (const cam of Object.values(data.cameras)) {
    const centre = new THREE.Vector3(...cam.C);
    const { matrix } = povPose(cam);
    const body = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.034, 0.03), solid(0x2b2e33));
    body.quaternion.setFromRotationMatrix(new THREE.Matrix4().set(...matrix));
    at(body, ...cam.C);
    const corners = [[0, 0], [WIDTH, 0], [WIDTH, HEIGHT], [0, HEIGHT]].map(([u, v]) => {
      const ray = [(u - WIDTH / 2) / cam.f, (v - HEIGHT / 2) / cam.f, 1];
      return new THREE.Vector3(...[0, 1, 2].map((i) => cam.C[i] + 0.12 * (ray[0] * cam.R[0][i] + ray[1] * cam.R[1][i] + cam.R[2][i])));
    });
    line(corners.flatMap((c, i) => [centre, c, c, corners[(i + 1) % 4]]), ink);
  }
  const top = new THREE.Vector3(...data.cameras.dessus.C);
  line(data.pieces.flatMap((p) => [top, new THREE.Vector3(...p.centre, TOP_Z)]), salmon);

  loadArm(scene, render, solid);
}

// The real SO-101 meshes, base measured on the mat, joints as recorded on that very picture.
async function loadArm(scene, render, solid) {
  const gltf = await new GLTFLoader().loadAsync('./so101.glb');
  const urdf = gltf.scene.getObjectByName('so101_urdf');
  if (!urdf) return;
  const body = solid(0xeeeeea);
  const motor = solid(0x25272b);
  urdf.traverse((o) => { if (o.isMesh) o.material = /sts3215/.test(o.material.name) ? motor : body; });
  const rad = THREE.MathUtils.degToRad;
  for (const [name, deg] of Object.entries(data.arm.joints)) urdf.getObjectByName(`rot_${name}`).rotation.z = rad(deg);
  urdf.getObjectByName('rot_gripper').rotation.z = -0.1;
  const base = new THREE.Group();
  base.position.set(...data.arm.base);
  base.rotation.z = rad(data.arm.yaw);
  base.add(urdf);
  scene.add(base);
  render();
}
