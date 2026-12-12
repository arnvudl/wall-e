// Two animated mock-ups for the oral (page alimentation-3d.html, linked from module 12): a vibratory bowl and a flexible feeder. 1 unit = 1 cm.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const SALMON = 0xffc3a3, PIECE_H = 1.34;
const rand = (a, b) => a + Math.random() * (b - a);
const mat = (color, extra) => new THREE.MeshStandardMaterial({ color, roughness: 0.6, ...extra });
const v3 = (x, y, z) => new THREE.Vector3(x, y, z);
const ease = (k) => k * k * (3 - 2 * k);
const clamp = (k) => Math.min(1, Math.max(0, k));

// outlines in cm, centred on the centre of the piece
const apexY = Math.sqrt(3.1 ** 2 - 1.4 ** 2);                       // triangle 31, 31, 28 mm
const ring = (n, radius) => Array.from({ length: n }, (_, i) => {
  const a = Math.PI / 2 + (i / n) * Math.PI * 2, r = radius(i);
  return [Math.cos(a) * r, Math.sin(a) * r];
});
const OUTLINES = {
  triangle: [[0, apexY * 2 / 3], [-1.4, -apexY / 3], [1.4, -apexY / 3]],
  circle: ring(28, () => 1.5),
  hexagon: ring(6, () => 1.6),
  star: ring(10, (i) => (i % 2 ? 0.85 : 1.7)),
};
function pieceMesh(kind, material) {
  const shape = new THREE.Shape(OUTLINES[kind].map(([x, y]) => new THREE.Vector2(x, y)));
  const geometry = new THREE.ExtrudeGeometry(shape, { depth: PIECE_H, bevelEnabled: false });
  geometry.rotateX(-Math.PI / 2).translate(0, -PIECE_H / 2, 0);
  return new THREE.Mesh(geometry, material);
}

function gripper(scene) {
  const g = new THREE.Group(), body = mat(SALMON), dark = mat(0x3a3d44);
  const box = (w, h, d, m, x, y) => { const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); b.position.set(x, y, 0); g.add(b); return b; };
  box(4.6, 1.4, 2, body, 0, 4.2);
  box(1.2, 5, 1.2, dark, 0, 7.4);
  const jaws = [box(0.5, 3.4, 1.4, body, -2.2, 1.9), box(0.5, 3.4, 1.4, body, 2.2, 1.9)];
  g.userData.close = (k) => jaws.forEach((j, i) => { j.position.x = (i ? 1 : -1) * (2.2 - 0.45 * k); });
  scene.add(g);
  return g;
}

function stage(canvas, eye, look, update) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x000000);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x30333a, 1.9));
  const sun = new THREE.DirectionalLight(0xffffff, 1.6);
  sun.position.set(10, 30, 15);
  scene.add(sun);
  const camera = new THREE.PerspectiveCamera(34, 1, 0.1, 400);
  camera.position.set(...eye);
  const controls = new OrbitControls(camera, canvas);
  controls.target.set(...look);
  controls.enableZoom = false;
  controls.enablePan = false;
  controls.update();
  canvas.style.touchAction = 'pan-y';
  const resize = () => {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.fov = w / h < 1.6 ? 34 * (1.6 / (w / h)) ** 0.7 : 34;
    camera.updateProjectionMatrix();
  };
  new ResizeObserver(resize).observe(canvas);
  resize();
  const step = update(scene);
  let last = 0;
  const loop = (now) => {
    const dt = last ? Math.min(0.05, (now - last) / 1000) : 0;
    last = now;
    step(dt, now / 1000);
    renderer.render(scene, camera);
  };
  new IntersectionObserver((entries) => {
    last = 0;
    renderer.setAnimationLoop(entries.at(-1).isIntersecting ? loop : null);
  }).observe(canvas);
}

// ---------------------------------------------------------------- vibratory bowl
function bowl(scene) {
  const R = 10.4, TURNS = 1.5 * Math.PI * 2, RISE = 5, GATE = 0.72, SPEED = 0.085;
  const EXIT_X = -R, END_Z = -17;
  const steel = mat(0x8b9099, { metalness: 0.6, roughness: 0.35, side: THREE.DoubleSide });
  const floor = new THREE.Mesh(new THREE.CylinderGeometry(12.6, 12.6, 0.4, 64), mat(0x474b53, { metalness: 0.4 }));
  floor.position.y = -0.3;
  const wall = new THREE.Mesh(new THREE.CylinderGeometry(12.6, 12.6, RISE, 64, 1, true),
    mat(0x8b9099, { transparent: true, opacity: 0.18, side: THREE.DoubleSide, depthWrite: false }));
  wall.position.y = RISE / 2;
  const rim = new THREE.Mesh(new THREE.TorusGeometry(12.6, 0.18, 8, 96).rotateX(Math.PI / 2), steel);
  rim.position.y = RISE;
  const base = new THREE.Mesh(new THREE.CylinderGeometry(9, 10, 4, 48), mat(0x23262c));
  base.position.y = -4.5;
  const springs = [0, 1, 2].map((i) => {
    const a = i * 2.094, s = new THREE.Mesh(new THREE.TorusKnotGeometry(0.55, 0.14, 64, 8, 1, 6), steel);
    s.position.set(Math.cos(a) * 9, -1.6, Math.sin(a) * 9);
    return s;
  });
  const shaker = new THREE.Group();
  shaker.add(floor, wall, rim);
  scene.add(shaker, base, ...springs);

  // spiral track
  const points = [], index = [];
  for (let i = 0; i <= 240; i += 1) {
    const s = i / 240, a = s * TURNS;
    for (const r of [R - 1.9, R + 2.2]) points.push(Math.cos(a) * r, s * RISE, Math.sin(a) * r);
    if (i) { const n = i * 2; index.push(n - 2, n - 1, n, n - 1, n + 1, n); }
  }
  const track = new THREE.BufferGeometry();
  track.setAttribute('position', new THREE.Float32BufferAttribute(points, 3));
  track.setIndex(index);
  track.computeVertexNormals();
  shaker.add(new THREE.Mesh(track, steel));
  const chute = new THREE.Mesh(new THREE.BoxGeometry(4, 0.25, -END_Z), steel);
  chute.position.set(EXIT_X, RISE - 0.13, END_Z / 2);
  const stop = new THREE.Mesh(new THREE.BoxGeometry(4, 1.4, 0.3), mat(SALMON));
  stop.position.set(EXIT_X, RISE + 0.7, END_Z - 0.15);
  shaker.add(chute, stop);

  const along = (s) => v3(Math.cos(s * TURNS) * R, s * RISE + PIECE_H / 2, Math.sin(s * TURNS) * R);
  const gate = new THREE.Mesh(new THREE.BoxGeometry(2.4, 0.5, 0.5), mat(0xef6a3a, { emissive: 0x5a1d08 }));
  const gateAt = along(GATE), a = GATE * TURNS;
  gate.position.set(Math.cos(a) * (R + 1.3), gateAt.y + 0.55, Math.sin(a) * (R + 1.3));
  gate.rotation.y = -a;
  shaker.add(gate);

  const white = mat(0xe9e6e0), dot = new THREE.MeshBasicMaterial({ color: 0x111111 });
  const pieces = Array.from({ length: 13 }, (_, i) => {
    const mesh = pieceMesh('triangle', white.clone());
    const mark = new THREE.Mesh(new THREE.CircleGeometry(0.34, 20).rotateX(-Math.PI / 2), dot);
    mark.position.set(0, PIECE_H / 2 + 0.01, -apexY * 0.42);
    mesh.add(mark);
    scene.add(mesh);
    const p = { mesh, state: 'track', s: i / 13, turn: Math.floor(Math.random() * 3), t: 0, from: v3(0, 0, 0), to: v3(0, 0, 0) };
    if (p.s > GATE) p.turn = 0;
    return p;
  });
  const yaw = (p, s) => Math.PI / 2 - s * TURNS + p.turn * (Math.PI * 2 / 3);
  const queue = [];
  const hand = gripper(scene);
  const HOVER = v3(EXIT_X, RISE + 7, END_Z + 1.8), AWAY = v3(EXIT_X - 9, RISE + 5, END_Z + 1.8);
  let carried = null, pick = 0, good = 0, back = 0;
  const now = document.getElementById('bol-now');

  return (dt, time) => {
    shaker.position.y = Math.sin(time * 90) * 0.05;
    pieces.forEach((p, i) => {
      const buzz = Math.abs(Math.sin(time * 31 + i * 1.7)) * 0.12;
      if (p.state === 'track') {
        const before = p.s;
        p.s += SPEED * dt;
        p.mesh.position.copy(along(Math.min(1, p.s))).y += buzz;
        p.mesh.rotation.set(0, yaw(p, p.s), 0);
        p.mesh.material.color.set(before >= GATE && p.turn === 0 ? SALMON : 0xe9e6e0);
        if (before < GATE && p.s >= GATE) {
          if (p.turn === 0) good += 1;
          else {
            back += 1; p.state = 'fall'; p.t = 0;
            p.from.copy(p.mesh.position);
            const angle = rand(0, 6.28), r = rand(1, 6);
            p.to.set(Math.cos(angle) * r, PIECE_H / 2, Math.sin(angle) * r);
          }
        }
        if (p.s >= 1) { p.state = 'chute'; queue.push(p); }
      } else if (p.state === 'fall') {
        p.t += dt / 0.8;
        const k = clamp(p.t);
        p.mesh.position.lerpVectors(p.from, p.to, k).y += Math.sin(Math.PI * k) * 2.5;
        p.mesh.rotation.set(k * 6.283, yaw(p, GATE), k * 6.283);
        if (k === 1) { p.state = 'floor'; p.t = rand(1, 3); }
      } else if (p.state === 'floor') {
        p.t -= dt;
        p.mesh.position.y = PIECE_H / 2 + buzz * 2;
        p.mesh.rotation.y += dt;
        const free = pieces.every((o) => o === p || o.state !== 'track' || o.s > 0.05);
        if (p.t <= 0 && free) { p.state = 'track'; p.s = 0; p.turn = Math.floor(Math.random() * 3); }
      } else if (p.state === 'chute') {
        const z = END_Z + 1.8 + queue.indexOf(p) * 3.2, target = Math.max(z, p.mesh.position.z - 8 * dt);
        p.mesh.position.set(EXIT_X, RISE + PIECE_H / 2 + buzz, p.mesh.position.z > z ? target : z);
        p.mesh.rotation.set(0, yaw(p, 1), 0);
      }
    });

    // the gripper takes the first piece of the chute: always at the same place, always turned the same way
    const first = queue[0], ready = first && first.mesh.position.z <= END_Z + 1.85;
    if (pick > 0 || ready) pick += dt;
    const down = v3(EXIT_X, RISE + 0.1, END_Z + 1.8);
    if (pick <= 0) { hand.position.copy(HOVER); hand.userData.close(0); }
    else if (pick < 0.7) hand.position.lerpVectors(HOVER, down, ease(pick / 0.7));
    else if (pick < 1) { hand.userData.close((pick - 0.7) / 0.3); if (!carried) { carried = queue.shift(); carried.state = 'held'; } }
    else if (pick < 1.6) hand.position.lerpVectors(down, HOVER, ease((pick - 1) / 0.6));
    else if (pick < 2.3) hand.position.lerpVectors(HOVER, AWAY, ease((pick - 1.6) / 0.7));
    else if (pick < 3) {
      hand.userData.close(0);
      if (carried) { carried.state = 'floor'; carried.t = 1; carried.mesh.position.set(rand(-4, 4), PIECE_H / 2, rand(-4, 4)); carried = null; }
      hand.position.lerpVectors(AWAY, HOVER, ease((pick - 2.3) / 0.7));
    } else pick = 0;
    if (carried) carried.mesh.position.set(hand.position.x, hand.position.y + 0.7, hand.position.z);
    const words = `Bien tournées : ${good} · renvoyées au fond : ${back}`;
    if (now.textContent !== words) now.textContent = words;
  };
}

// ---------------------------------------------------------------- flexible feeder
function feeder(scene) {
  const W = 19.5, D = 15, TOP = 0;
  const table = new THREE.Group();
  const block = (w, h, d, material, x, y, z) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), material); m.position.set(x, y, z); table.add(m); return m; };
  block(30, 7, 17.1, mat(0x2a2e36, { metalness: 0.3 }), 0, -4, 0);
  block(W, 0.5, D, new THREE.MeshBasicMaterial({ color: 0xf6f7f9 }), 0, -0.25, 0);
  const lip = mat(0x8b9099, { metalness: 0.5 });
  for (const z of [-D / 2 - 0.25, D / 2 + 0.25]) block(W + 1, 1, 0.5, lip, 0, 0.3, z);
  for (const x of [-W / 2 - 0.25, W / 2 + 0.25]) block(0.5, 1, D, lip, x, 0.3, 0);
  scene.add(table);
  const lens = v3(0, 22, 0);
  const cam = new THREE.Mesh(new THREE.BoxGeometry(5, 2.4, 3), mat(0x3a3d44));
  cam.position.copy(lens);
  const post = new THREE.Mesh(new THREE.BoxGeometry(0.8, 29, 0.8), lip);
  post.position.set(0, 7, -10);
  const arm = new THREE.Mesh(new THREE.BoxGeometry(0.8, 0.8, 10), lip);
  arm.position.set(0, 21.5, -5);
  const corners = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([x, z]) => v3(x * W / 2, 0, z * D / 2));
  const rays = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(corners.flatMap((c) => [lens, c])),
    new THREE.LineBasicMaterial({ color: SALMON, transparent: true, opacity: 0.25 }));
  scene.add(cam, post, arm, rays);

  const shadow = new THREE.MeshBasicMaterial({ color: 0x14161a });
  const kinds = ['triangle', 'circle', 'hexagon', 'star'];
  const pieces = Array.from({ length: 11 }, (_, i) => {
    const kind = kinds[i % 4], mesh = pieceMesh(kind, shadow);
    mesh.add(new THREE.LineSegments(new THREE.EdgesGeometry(mesh.geometry, 40), new THREE.LineBasicMaterial({ color: 0x777d87 })));
    scene.add(mesh);
    return { kind, mesh, x: 0, z: 0, a: 0, from: null, out: false };
  });
  const halo = new THREE.Mesh(new THREE.TorusGeometry(2.3, 0.18, 8, 48).rotateX(Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xef6a3a }));
  scene.add(halo);
  const hand = gripper(scene);
  const HOVER = v3(0, 11, 9), BIN = v3(15, 8, 2);
  const bin = new THREE.Mesh(new THREE.BoxGeometry(5, 2.5, 5), mat(SALMON, { transparent: true, opacity: 0.35 }));
  bin.position.set(15, 1, 2);
  scene.add(bin);

  const scatter = () => {
    const placed = [];
    pieces.forEach((p) => {
      p.from = { x: p.out ? rand(-3, 3) : p.x, y: p.out ? 9 : PIECE_H / 2, z: p.out ? -D / 2 : p.z, a: p.a };
      let x, z, tries = 0;
      do { x = rand(-W / 2 + 2, W / 2 - 2); z = rand(-D / 2 + 2, D / 2 - 2); tries += 1; }
      while (tries < 80 && placed.some((o) => Math.hypot(o.x - x, o.z - z) < 3.3));
      Object.assign(p, { x, z, a: rand(0, 6.28), out: false });
      p.mesh.visible = true;
      placed.push(p);
    });
  };
  const alone = (p) => pieces.every((o) => o === p || o.out || Math.hypot(o.x - p.x, o.z - p.z) > 4.4);
  let phase = 'shake', t = 0, target = null, taken = 0;
  const say = document.getElementById('plateau-now');
  const view = document.getElementById('vue').getContext('2d');
  scatter();

  return (dt, time) => {
    t += dt;
    let words = 'Secousses';
    halo.visible = false;
    table.position.y = 0;
    if (phase === 'shake') {
      const k = clamp(t / 1);
      table.position.y = Math.sin(time * 80) * 0.12 * (1 - k);
      pieces.forEach((p, i) => {
        const hop = Math.abs(Math.sin(k * Math.PI * 3 + i)) * (1 - k) * 2.4;
        p.mesh.position.set(p.from.x + (p.x - p.from.x) * ease(k), PIECE_H / 2 + hop + (p.from.y - PIECE_H / 2) * (1 - k), p.from.z + (p.z - p.from.z) * ease(k));
        p.mesh.rotation.set(0, p.from.a + (p.a - p.from.a + 6.283) * ease(k), 0);
      });
      hand.position.lerp(HOVER, clamp(dt * 6));
      if (k === 1) { phase = 'look'; t = 0; }
    } else if (phase === 'look') {
      words = 'La caméra cherche une pièce isolée';
      if (t > 0.8) {
        const free = pieces.filter((p) => !p.out && alone(p));
        target = free.find((p) => p.kind === 'triangle') ?? free[0] ?? null;
        phase = target && pieces.filter((p) => p.out).length < 4 ? 'pick' : 'shake';
        t = 0;
        if (phase === 'shake') scatter();
      }
    } else {
      words = 'Une pièce isolée : la pince la prend';
      const at = v3(target.x, TOP + 0.1, target.z);
      if (t < 1.4) { halo.visible = true; halo.position.set(target.x, 0.2, target.z); }
      if (t < 0.6) hand.position.lerpVectors(HOVER, v3(at.x, 8, at.z), ease(t / 0.6));
      else if (t < 1.1) hand.position.lerpVectors(v3(at.x, 8, at.z), at, ease((t - 0.6) / 0.5));
      else if (t < 1.4) hand.userData.close((t - 1.1) / 0.3);
      else if (t < 1.9) { target.out = true; hand.position.lerpVectors(at, v3(at.x, 8, at.z), ease((t - 1.4) / 0.5)); }
      else if (t < 2.7) hand.position.lerpVectors(v3(at.x, 8, at.z), BIN, ease((t - 1.9) / 0.8));
      else {
        hand.userData.close(0);
        target.mesh.visible = false;
        taken += 1;
        phase = 'look'; t = 0;
      }
      if (t >= 1.4 && phase === 'pick') target.mesh.position.set(hand.position.x, hand.position.y + 0.7, hand.position.z);
    }
    const line = `${words} · pièces prises : ${taken}`;
    if (say.textContent !== line) say.textContent = line;

    // the top view, as black shapes on a lit plate (30 px per cm)
    view.fillStyle = '#fff';
    view.fillRect(0, 0, 585, 450);
    pieces.forEach((p) => {
      if (p.out) return;
      const at = p.mesh.position;
      view.save();
      view.translate((at.x + W / 2) * 30, (at.z + D / 2) * 30);
      view.rotate(-p.mesh.rotation.y);
      view.beginPath();
      OUTLINES[p.kind].forEach(([x, y], i) => view[i ? 'lineTo' : 'moveTo'](x * 30, -y * 30));
      view.closePath();
      view.fillStyle = '#0b0b0b';
      view.fill();
      if (p === target && phase === 'pick') { view.strokeStyle = '#ef6a3a'; view.lineWidth = 8; view.stroke(); }
      view.restore();
    });
  };
}

// the same triangle drawn with as many pixels as today's cameras give, then as a camera on the plate alone would
function pixels(id, perCm) {
  const canvas = document.getElementById(id), g = canvas.getContext('2d');
  g.translate(canvas.width / 2, canvas.height / 2 + apexY * perCm / 6);
  g.rotate(0.35);
  g.beginPath();
  OUTLINES.triangle.forEach(([x, y], i) => g[i ? 'lineTo' : 'moveTo'](x * perCm, -y * perCm));
  g.fillStyle = '#14161a';
  g.fill();
}
pixels('px19', 19 / 3.1);
pixels('px92', 92 / 3.1);

stage(document.getElementById('bol-3d'), [-44, 46, -18], [-4, 1, -5], bowl);
stage(document.getElementById('plateau-3d'), [20, 30, 36], [4, 5, 0], feeder);
