// The 3D views of the technique pages. Each box carries data-3d="<mode>": gesture, translator, flow or stack.
// A view is built when the visitor comes close, drawn only while it is on screen, and leaves the page as it was without WebGL.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import data from './lab-data.json';
import cell from './vision-data.json';
import { latest } from './lab.js';
import { gestureWords, stalled } from './lab-logic.js';

const G = data.gesture;
const FPS = 15;                                                          // recorded poses per second of the real gesture (30 Hz, one in two)
const token = (name) => new THREE.Color(getComputedStyle(document.documentElement).getPropertyValue(name).trim());
const moving = () => document.documentElement.dataset.motion !== 'off';
const solid = (color, extra) => new THREE.MeshStandardMaterial({ color, roughness: 0.7, ...extra });
const load = (file) => new GLTFLoader().loadAsync(String(new URL(file, document.baseURI)));
const texture = (file, then) => {
  const t = new THREE.TextureLoader().load(String(new URL(file, document.baseURI)), then);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
};
const place = (parent, mesh, x, y, z) => { mesh.position.set(x, y, z); parent.add(mesh); return mesh; };

// ---------------------------------------------------------------- the cell (z up, metres, same frame as page B)
function buildTable(scene, redraw, bin = true, right = 0.695) {         // right edge: shorter when Romo's cart stands there
  place(scene, new THREE.Mesh(new THREE.BoxGeometry(right + 0.165, 0.66, 0.02), solid(0xb9bab6)), (right - 0.165) / 2, -0.181, -0.0115);
  const [x0, x1] = cell.mat.x, [y0, y1] = cell.mat.y;
  place(scene, new THREE.Mesh(new THREE.PlaneGeometry(x1 - x0, y1 - y0), new THREE.MeshBasicMaterial({ map: texture('vision/tapis.jpg', redraw), color: 0xcccccc })), (x0 + x1) / 2, (y0 + y1) / 2, 0);
  if (!bin) return;
  const white = solid(0xf2f2ef);
  for (const [w, d, h, x, y, z] of [[0.12, 0.084, 0.003, 0.265, -0.348, 0.0015], [0.12, 0.003, 0.06, 0.265, -0.3075, 0.03], [0.12, 0.003, 0.06, 0.265, -0.3885, 0.03], [0.003, 0.084, 0.06, 0.2065, -0.348, 0.03], [0.003, 0.084, 0.06, 0.3235, -0.348, 0.03]]) {
    place(scene, new THREE.Mesh(new THREE.BoxGeometry(w, d, h), white), x, y, z);
  }
}

// ---------------------------------------------------------------- the SO-101 with the team's V gripper (same mounting as the home page)
const E_F = new THREE.Vector3(0.1796, 0, 0.004), T_TOOL = new THREE.Vector3(-0.0079, 0, -0.088), MOUNT_FIT = new THREE.Vector3(0.0014, -0.0048, -0.0077);
const ALPHA = THREE.MathUtils.degToRad(36.5), JAW_PIVOT = new THREE.Vector3(0.158, 0, 0.078), JAW_CAD = 0.11;
const JOINTS = ['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll'];

async function buildArm(scene) {
  const [armFile, gripFile] = await Promise.all([load('so101.glb'), load('pince-v90.glb')]);
  const urdf = armFile.scene.getObjectByName('so101_urdf');
  const white = solid(0xeeeeea), dark = solid(0x25272b), print = solid(token('--salmon')), steel = solid(0xa4a7ad, { metalness: 0.5, roughness: 0.4 });
  urdf.traverse((o) => {
    if (!o.isMesh) return;
    const part = o.material?.name ?? '';
    if (/moving_jaw/.test(part) || o.name === 'gripper_link_v1') { o.visible = false; return; }
    o.material = /sts3215/.test(part) ? dark : white;
  });
  const grip = new THREE.Group();
  grip.matrixAutoUpdate = false;
  const shift = (v) => new THREE.Matrix4().makeTranslation(v.x, v.y, v.z);
  grip.matrix.copy(shift(MOUNT_FIT).multiply(shift(T_TOOL)).multiply(new THREE.Matrix4().makeRotationY(ALPHA)).multiply(shift(E_F.clone().negate())));
  urdf.getObjectByName('link_gripper_link').add(grip);
  const jaw = new THREE.Group();
  jaw.position.copy(JAW_PIVOT);
  grip.add(jaw);
  const plates = [];
  for (const [id, screws] of [['support_fixe'], ['embout_fixe', 'vis_embout_fixe'], ['support_mobile', 'vis_support_mobile'], ['embout_mobile', 'vis_embout_mobile']]) {
    const part = gripFile.scene.getObjectByName(id).clone();
    part.traverse((o) => { if (o.isMesh) o.material = print; });
    if (/embout/.test(id)) { let mesh = null; part.traverse((o) => { mesh ??= o.isMesh ? o : null; }); plates.push(mesh); }
    if (screws) { const s = gripFile.scene.getObjectByName(screws).clone(); s.traverse((o) => { if (o.isMesh) o.material = steel; }); part.add(s); }
    if (/mobile/.test(id)) { part.position.sub(JAW_PIVOT); jaw.add(part); } else grip.add(part);
  }
  const base = new THREE.Group();
  base.position.set(...cell.arm.base);
  base.rotation.z = THREE.MathUtils.degToRad(cell.arm.yaw);
  base.add(urdf);
  scene.add(base);
  // the lowest point of the arm at its zero pose stands on the table (as on the home page)
  base.updateMatrixWorld(true);
  base.position.z -= new THREE.Box3().setFromObject(base).min.z;
  const rot = [...JOINTS, 'gripper'].map((n) => urdf.getObjectByName(`rot_${n}`));
  const a = new THREE.Vector3(), b = new THREE.Vector3();
  const centre = (mesh, out) => { mesh.geometry.boundingBox ?? mesh.geometry.computeBoundingBox(); return mesh.geometry.boundingBox.getCenter(out).applyMatrix4(mesh.matrixWorld); };
  /** q = 5 joint angles and the jaw, radians. Returns the point between the two plates. */
  return (q) => {
    JOINTS.forEach((_, i) => { rot[i].rotation.z = q[i]; });
    jaw.rotation.y = -(q[5] - JAW_CAD);
    base.updateMatrixWorld(true);
    return centre(plates[0], a).add(centre(plates[1], b)).multiplyScalar(0.5).clone();
  };
}

const frameAt = (x) => {
  const i = Math.max(0, Math.min(G.frames.length - 1, x)), lo = Math.floor(i), hi = Math.min(G.frames.length - 1, lo + 1), k = i - lo;
  return { q: G.frames[lo].map((v, j) => v + (G.frames[hi][j] - v) * k), tick: G.ticks[lo] + (G.ticks[hi] - G.ticks[lo]) * k };
};
const indexOfTick = (tick) => Math.max(0, G.ticks.findIndex((t) => t >= tick));

function star(scene) {
  const shape = new THREE.Shape(Array.from({ length: 10 }, (_, i) => {
    const r = 0.0159 * (i % 2 ? 0.382 : 1), a = Math.PI / 2 + (i * Math.PI) / 5;
    return new THREE.Vector2(r * Math.cos(a), r * Math.sin(a));
  }));
  const geometry = new THREE.ExtrudeGeometry(shape, { depth: 0.0134, bevelEnabled: false }).translate(0, 0, -0.0067);
  const mesh = new THREE.Mesh(geometry, solid(0x35e07a, { emissive: 0x0f7a3a }));
  scene.add(mesh);
  return mesh;
}

// ---------------------------------------------------------------- Romo, drawn small beside the arm (its movement is ours)
const ROMO_REST = { joint_1: 0.229, joint_2: 0.15, joint_3: 0.55, joint_5: 0.5 };
const ROMO_REACH = { joint_1: 0.229, joint_2: 0.87, joint_3: 1.691, joint_5: 0.7035 };
async function buildRomo(scene) {
  const [arm, cart] = await Promise.all([load('romo.glb'), load('romo-chariot.glb')]);
  const group = new THREE.Group();
  group.position.set(0.7613, -0.0589, 0);
  const upright = new THREE.Group();                                       // the cart file is drawn y up
  upright.rotation.x = Math.PI / 2;
  upright.add(cart.scene);
  const facing = new THREE.Group();
  facing.rotation.z = Math.PI;
  const urdf = arm.scene.getObjectByName('romo_urdf');
  const yellow = solid(0xf2b800, { roughness: 0.45 }), grey = solid(0xa4a7ad, { metalness: 0.45, roughness: 0.35 });
  urdf.traverse((o) => { if (o.isMesh) o.material = /link_[456]/.test(o.name) ? grey : yellow; });
  facing.add(urdf);
  group.add(upright, facing);
  scene.add(group);
  const joints = Object.keys(ROMO_REST).map((n) => { const node = urdf.getObjectByName(`rot_${n}`); return [n, node, new THREE.Vector3(...(node.userData.axis ?? [0, 0, 1]))]; });
  return (k) => joints.forEach(([n, node, axis]) => node.quaternion.setFromAxisAngle(axis, ROMO_REST[n] + (ROMO_REACH[n] - ROMO_REST[n]) * k));
}

// ---------------------------------------------------------------- the modes: each returns update(dt, t) and the camera to use
const PAGE = location.pathname.match(/technique-(\w)/)?.[1] ?? '';
const LED = !!document.querySelector('[data-lab="replay"] [data-3d]');   // inside the replay lab, the 3D follows its slider
const VIEW = {
  wide: { eye: [-0.2, -0.82, 0.55], look: [0.2, -0.15, 0.07], fov: 36 },
  close: { eye: [0.7, -0.3, 0.3], look: [0.17, -0.12, 0.06], fov: 30 },   // side view: the arm in profile, jaws seen from the side, not facing the camera
  duo: { eye: [-0.55, -1.5, 1.05], look: [0.4, -0.1, 0.12], fov: 40 },
  board: { eye: [-0.28, -0.66, 0.62], look: [0.17, -0.12, 0.04], fov: 36 },
};
// which part of the real gesture each page loops over
const LOOP = {
  g: [G.ticks[0], G.ticks.at(-1)],
  h: [G.grasp - 110, G.grasp + 70],                                      // approach, closing, lift: closing alone looks frozen
  i: [G.grasp - 12, G.ticks.at(-1)],
  j: [G.ticks[0], G.ticks.at(-1)],
};

async function gesture({ scene, redraw, say }) {
  buildTable(scene, redraw, true, PAGE === 'j' ? 0.575 : undefined);
  const pose = await buildArm(scene);
  const piece = star(scene);
  const picked = pose(frameAt(indexOfTick(G.grasp)).q), dropped = pose(frameAt(indexOfTick(G.release)).q);
  const [from, to] = (LOOP[PAGE] ?? LOOP.g).map(indexOfTick);
  const romo = PAGE === 'j' ? await buildRomo(scene).catch(() => null) : null;
  const rest = PAGE === 'j' ? 3.2 : 1.2;                                  // seconds held at the end
  const length = (to - from) / FPS;
  let at = 0, clock = 0, shown = -1;
  const show = (index) => {
    const { q, tick } = frameAt(index);
    const mid = pose(q);
    if (tick < G.grasp) piece.position.set(picked.x, picked.y, 0.0067);
    else if (tick < G.release) piece.position.set(mid.x, mid.y, Math.max(0.0067, mid.z));
    else piece.position.set(dropped.x, dropped.y, Math.max(0.0067, dropped.z - (tick - G.release) * 0.004));
    return tick;
  };
  return {
    view: PAGE === 'h' ? VIEW.close : PAGE === 'j' ? VIEW.duo : VIEW.wide,
    update(dt) {
      if (LED) {                                                            // the slider of the replay leads
        const frame = latest.replay?.frame ?? 0;
        if (frame === shown) return false;
        shown = frame;
        say(gestureWords(show(frame), G.grasp, G.release));
        return true;
      }
      if (!dt && shown >= 0) return false;
      clock += dt;
      const waiting = PAGE === 'g' && stalled(clock * 1000, latest.queue?.delay ?? 442);
      if (!waiting) at = (at + dt) % (length + rest);
      shown = from + Math.min(length, at) * FPS;
      const tick = show(shown);
      if (PAGE === 'g') say(waiting ? 'Le bras attend la réponse du modèle' : 'Le bras joue ses ordres', waiting);
      else if (romo) {
        const k = Math.max(0, Math.sin(Math.PI * Math.min(1, Math.max(0, (at - length) / rest))));
        romo(k * k * (3 - 2 * k));
        say(at > length ? 'La pièce est posée : à Romo de jouer' : gestureWords(tick, G.grasp, G.release));
      } else say(gestureWords(tick, G.grasp, G.release));
      return true;
    },
  };
}

async function translator({ el, scene, redraw }) {
  buildTable(scene, redraw, false);
  const pose = await buildArm(scene);
  const [x0, x1, y0, y1] = data.translator.zone_m;
  const corners = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]].map(([x, y]) => new THREE.Vector3(x, y, 0.001));
  scene.add(new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(corners), new THREE.LineBasicMaterial({ color: token('--salmon') })));
  const piece = place(scene, new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.016, 0.0134, 32).rotateX(Math.PI / 2), solid(0xf08a24)), 0, 0, 0.0067);
  const roll = frameAt(indexOfTick(G.grasp)).q[4];
  let now = null;
  return {
    view: VIEW.board,
    update(dt) {
      const goal = latest.translator;
      if (!goal) return false;
      const q = [...goal.angles.map((v, i) => THREE.MathUtils.degToRad(v + G.offsets[i])), roll, 0.5];
      const k = !now || !dt ? 1 : Math.min(1, dt * 12);
      const next = now ? now.map((v, i) => v + (q[i] - v) * k) : q;
      const changed = !now || next.some((v, i) => Math.abs(v - now[i]) > 1e-4);
      now = next;
      if (!changed) return false;
      piece.position.set(goal.x, goal.y, 0.0067);
      const tip = pose(now);
      el.dataset.gap = Math.round(Math.hypot(tip.x - goal.x, tip.y - goal.y) * 1000);   // mm, read by the review
      el.dataset.height = Math.round(tip.z * 1000);
      return true;
    },
  };
}

// An illustration: 50 orders of one joint, from noise (spread in depth) to a smooth movement
function flow({ scene }) {
  const { action, noise } = data.flow;
  const all = [...action, ...noise], low = Math.min(...all), high = Math.max(...all);
  const X = (i) => (i - 24.5) * 0.05, Z = (v) => ((v - low) / (high - low) - 0.5) * 1.1;
  const depth = (i) => ((noise[(i * 17) % 50] - low) / (high - low) - 0.5) * 1.4;
  const salmon = token('--salmon');
  const dot = new THREE.SphereGeometry(0.02, 16, 12);
  const dots = action.map(() => { const m = new THREE.Mesh(dot, solid(salmon)); scene.add(m); return m; });
  const line = (color) => { const l = new THREE.Line(new THREE.BufferGeometry().setFromPoints(action.map(() => new THREE.Vector3())), new THREE.LineBasicMaterial({ color })); scene.add(l); return l; };
  const now = line(salmon), goal = line(token('--text-3'));
  action.forEach((v, i) => goal.geometry.attributes.position.setXYZ(i, X(i), 0, Z(v)));
  goal.material = new THREE.LineDashedMaterial({ color: token('--text-3'), dashSize: 0.05, gapSize: 0.03 });   // dotted, as the page says
  goal.computeLineDistances();
  const grid = new THREE.GridHelper(2.6, 13, token('--line'), token('--line'));
  grid.position.z = -0.68;
  grid.rotation.x = Math.PI / 2;
  scene.add(grid);
  let t = -1;
  return {
    view: { eye: [-1.1, -2.9, 0.9], look: [0, 0, -0.05], fov: 34 },
    update(dt) {
      const want = latest.flow?.t ?? 0;
      const next = t < 0 || !dt ? want : t + (want - t) * Math.min(1, dt * 8);
      if (Math.abs(next - t) < 1e-4) return false;
      t = next;
      action.forEach((v, i) => {
        const p = new THREE.Vector3(X(i), depth(i) * (1 - t), Z((1 - t) * noise[i] + t * v));
        dots[i].position.copy(p);
        now.geometry.attributes.position.setXYZ(i, p.x, p.y, p.z);
      });
      now.geometry.attributes.position.needsUpdate = true;
      return true;
    },
  };
}

// The eleven filtered pictures as a deck: the current filter in front, the next ones behind
function stack({ scene, redraw }) {
  const sheet = new THREE.PlaneGeometry(1.74, 1);
  const frame = new THREE.EdgesGeometry(sheet);
  const cards = Array.from({ length: 11 }, (_, i) => {
    const card = new THREE.Mesh(sheet, new THREE.MeshBasicMaterial({ map: texture(`steps/f${i + 1}.jpg`, redraw), transparent: true }));
    card.add(new THREE.LineSegments(frame, new THREE.LineBasicMaterial({ color: token('--salmon'), transparent: true })));
    scene.add(card);
    return card;
  });
  let k = -1;
  return {
    view: { eye: [-0.52, 0.28, 2.35], look: [0.14, 0.1, -0.2], fov: 36, up: [0, 1, 0] },
    update(dt) {
      const want = latest.step?.at ?? 0;
      const next = k < 0 || !dt || Math.abs(want - k) > 3 ? want : k + (want - k) * Math.min(1, dt * 7);
      if (Math.abs(next - k) < 1e-4) return false;
      k = next;
      cards.forEach((card, i) => {
        const d = i - k;
        const gone = Math.max(0, -d);                                        // the filters already passed leave to the left
        card.position.set(d >= 0 ? d * 0.13 : d * 1.5, d >= 0 ? d * 0.085 : 0, d >= 0 ? -d * 0.34 : gone * 0.2);
        const opacity = d >= 0 ? Math.max(0, 1 - d * 0.09) : Math.max(0, 1 - gone * 1.4);
        card.material.opacity = opacity;
        card.children[0].material.opacity = opacity * (Math.abs(d) < 0.5 ? 1 : 0.35);
        card.visible = opacity > 0.01;
        card.renderOrder = 11 - i;
      });
      return true;
    },
  };
}

const MODES = { gesture, translator, flow, stack };

// ---------------------------------------------------------------- one box: renderer, camera, clock
async function mount(el) {
  const canvas = document.createElement('canvas');
  const caption = el.dataset.note;
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true }); } catch { el.remove(); return; }
  el.prepend(canvas);
  const words = document.createElement('p');
  words.className = 'lab-3d-now';
  words.setAttribute('aria-hidden', 'true');
  if (el.dataset['3d'] === 'gesture') el.append(words);
  if (caption) { const p = document.createElement('p'); p.className = 'lab-3d-note'; p.textContent = caption; el.append(p); }

  const scene = new THREE.Scene();
  scene.add(new THREE.HemisphereLight(0xffffff, 0x8a8f95, 2));
  const sun = new THREE.DirectionalLight(0xffffff, 1.4);
  sun.position.set(-0.4, -0.6, 1);
  scene.add(sun);
  let dirty = true, visible = true, orbit = 0, last = 0;
  const redraw = () => { dirty = true; };
  const say = (text, warn = false) => { if (words.textContent !== text) words.textContent = text; words.classList.toggle('wait', warn); };

  let view;
  try { view = await MODES[el.dataset['3d']]({ el, scene, redraw, say }); } catch (error) { console.warn('3D', error); renderer.dispose(); el.remove(); return; }
  el.closest('[data-lab]')?.classList.add('has-3d');

  const { eye, look, fov, up = [0, 0, 1] } = view.view;
  const camera = new THREE.PerspectiveCamera(fov, 1, 0.01, 20);
  camera.up.set(...up);
  const target = new THREE.Vector3(...look), arm = new THREE.Vector3(...eye).sub(target), axis = new THREE.Vector3(...up);
  const aim = (angle) => { camera.position.copy(arm).applyAxisAngle(axis, angle).add(target); camera.lookAt(target); };
  aim(0);

  const size = () => {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.fov = w / h < 1.5 ? fov * (1.5 / (w / h)) ** 0.7 : fov;             // narrow boxes see a little wider
    camera.updateProjectionMatrix();
    dirty = true;
  };
  new ResizeObserver(size).observe(canvas);
  size();

  const tick = (now) => {
    if (!visible) return;
    requestAnimationFrame(tick);
    if (now - last < 32) return;                                                 // 30 pictures a second at most
    const dt = moving() && last ? Math.min(0.5, (now - last) / 1000) : 0;       // a slow computer drops pictures, not time
    last = now;
    const changed = view.update(dt);
    if (dt && el.dataset['3d'] !== 'stack') { orbit += dt; aim(0.2 * Math.sin(orbit / 4)); }
    if (changed || dirty || dt) { renderer.render(scene, camera); dirty = false; }
  };
  new IntersectionObserver(([entry]) => {
    const was = visible;
    visible = entry.isIntersecting;
    if (visible && !was) { last = 0; dirty = true; requestAnimationFrame(tick); }
  }).observe(el);
  view.update(0);
  renderer.render(scene, camera);
  requestAnimationFrame(tick);
}

export function mount3D(root = document) {
  const boxes = [...root.querySelectorAll('[data-3d]')];
  if (new URLSearchParams(location.search).has('sans3d')) return boxes.forEach((el) => el.remove());
  const near = new IntersectionObserver((entries) => entries.forEach((e) => {
    if (!e.isIntersecting) return;
    near.unobserve(e.target);
    mount(e.target);
  }), { rootMargin: '700px 0px' });
  boxes.forEach((el) => near.observe(el));
}
