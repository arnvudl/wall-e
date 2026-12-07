// Three.js side: builds the cell once, then `apply(state)` moves it. No clock, no randomness, no accumulation.
import * as THREE from 'three';
import { BELT_END, BELT_START, CELL, KINDS, KIND_COLOR, PICK_X, ROMO, SO101, TRASH, TRAY } from './timeline.js';

const POOL = 7;                        // pieces visible at once, per kind
const PIECE = 0.5;                    // drawn bigger than life so it reads from afar

function pieceGeometry(kind) {
  const shape = new THREE.Shape();
  const r = PIECE / 2;
  if (kind === 'star') {
    for (let i = 0; i < 10; i += 1) {
      const a = Math.PI / 2 + (i * Math.PI) / 5;
      const rad = i % 2 === 0 ? r * 1.15 : r * 0.5;
      shape[i === 0 ? 'moveTo' : 'lineTo'](Math.cos(a) * rad, Math.sin(a) * rad);
    }
  } else if (kind === 'triangle') {
    for (let i = 0; i < 3; i += 1) {
      const a = Math.PI / 2 + (i * 2 * Math.PI) / 3;
      shape[i === 0 ? 'moveTo' : 'lineTo'](Math.cos(a) * r * 1.2, Math.sin(a) * r * 1.2);
    }
  } else if (kind === 'hexagon') {
    for (let i = 0; i < 6; i += 1) shape[i === 0 ? 'moveTo' : 'lineTo'](Math.cos((i * Math.PI) / 3) * r * 1.05, Math.sin((i * Math.PI) / 3) * r * 1.05);
  } else {
    shape.absarc(0, 0, r, 0, Math.PI * 2, false);
  }
  const geo = new THREE.ExtrudeGeometry(shape, { depth: 0.12, bevelEnabled: false, curveSegments: 20 });
  geo.rotateX(-Math.PI / 2);                                  // flat on the belt, thickness along +y
  geo.translate(0, -0.06, 0);
  return geo;
}

function beltTexture(theme) {
  const c = document.createElement('canvas');
  c.width = 128; c.height = 128;
  const g = c.getContext('2d');
  g.fillStyle = theme.belt; g.fillRect(0, 0, 128, 128);
  g.fillStyle = theme.beltStripe; g.fillRect(0, 0, 10, 128);
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = THREE.RepeatWrapping; tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set((BELT_END - BELT_START) / 0.6, 1);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function labelTexture(text) {
  const c = document.createElement('canvas');
  c.width = 512; c.height = 96;
  const g = c.getContext('2d');
  g.font = '600 38px Consolas, "Cascadia Mono", ui-monospace, monospace';
  g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillStyle = 'rgba(0,0,0,0.72)';
  const w = Math.min(500, g.measureText(text).width + 36);
  g.fillRect(256 - w / 2, 12, w, 72);
  g.fillStyle = '#ffffff'; g.fillText(text, 256, 49);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function box(w, h, d, material) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), material);
  m.castShadow = true; m.receiveShadow = true;
  return m;
}

function makeArm(spec, mats, { thick, jawLen, jawW }) {
  const root = new THREE.Group();
  root.position.set(spec.base[0], 0, spec.base[1]);
  const pedestal = new THREE.Mesh(new THREE.CylinderGeometry(0.46 * thick, 0.56 * thick, spec.shoulderH * 0.85, 32), mats.dark);
  pedestal.position.y = spec.shoulderH * 0.425; pedestal.castShadow = true; pedestal.receiveShadow = true;
  root.add(pedestal);
  const turret = new THREE.Group();                           // turns with the pan angle
  turret.position.y = spec.shoulderH;
  root.add(turret);
  const joint = (r) => { const m = new THREE.Mesh(new THREE.SphereGeometry(r, 24, 16), mats.dark); m.castShadow = true; turret.add(m); return m; };
  const shoulder = joint(0.27 * thick);
  const elbow = joint(0.22 * thick);
  const upper = box(1, 0.3 * thick, 0.3 * thick, mats.body); turret.add(upper);
  const fore = box(1, 0.25 * thick, 0.25 * thick, mats.body); turret.add(fore);
  const wrist = new THREE.Mesh(new THREE.CylinderGeometry(0.15 * thick, 0.15 * thick, 0.3, 20), mats.dark); wrist.castShadow = true; turret.add(wrist);
  const palm = box(0.34 * thick, 0.24, 0.34 * thick, mats.dark); turret.add(palm);
  const jawA = box(0.12 * jawW, jawLen, 0.18 * jawW, mats.jaw); turret.add(jawA);
  const jawB = box(0.12 * jawW, jawLen, 0.18 * jawW, mats.jaw); turret.add(jawB);

  const seg = (mesh, x0, y0, x1, y1) => {
    mesh.position.set((x0 + x1) / 2, (y0 + y1) / 2, 0);
    mesh.rotation.z = Math.atan2(y1 - y0, x1 - x0);
    mesh.scale.x = Math.hypot(x1 - x0, y1 - y0);
  };
  return {
    root,
    update(pose) {
      turret.rotation.y = pose.pan;
      const ex = spec.l1 * Math.cos(pose.a1);
      const ey = spec.l1 * Math.sin(pose.a1);
      const wx = ex + spec.l2 * Math.cos(pose.a2);
      const wy = ey + spec.l2 * Math.sin(pose.a2);
      elbow.position.set(ex, ey, 0);
      seg(upper, 0, 0, ex, ey);
      seg(fore, ex, ey, wx, wy);
      wrist.position.set(wx, wy, 0);
      palm.position.set(wx, wy - 0.2, 0);
      const open = 0.14 * jawW + 0.3 * pose.grip;             // half the distance between the jaws
      const top = wy - 0.32;
      for (const [jaw, side] of [[jawA, 1], [jawB, -1]]) jaw.position.set(wx, top - jawLen / 2, side * open);
    },
  };
}

export function buildCell(theme) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(theme.bg);
  scene.fog = new THREE.Fog(theme.bg, 20, 38);                 // melts the horizon of the floor
  const mats = {};
  const mat = (key, color, extra = {}) => { mats[key] = new THREE.MeshStandardMaterial({ color, roughness: 0.55, metalness: 0.15, ...extra }); return mats[key]; };
  mat('floor', theme.floor, { roughness: 0.95, metalness: 0 });
  mat('rail', theme.rail); mat('bin', theme.bin); mat('cell', theme.cell, { roughness: 0.8 });
  mat('so101', theme.arm); mat('so101Dark', theme.armDark); mat('so101Jaw', theme.jaw, { roughness: 0.4 });
  for (const [k, c] of [['realBody', theme.arm], ['realDark', theme.armDark], ['realJaw', theme.jaw]]) mat(k, c, { flatShading: true });
  for (const [k, c] of [['realRomo', theme.romo], ['realRomoDark', theme.romoDark], ['realRomoJaw', theme.armDark]]) mat(k, c, { flatShading: true });
  mat('romo', theme.romo); mat('romoDark', theme.romoDark); mat('romoJaw', theme.armDark);
  mat('accent', theme.accent, { emissive: theme.accent, emissiveIntensity: 0.6 });
  mat('eye', theme.eye, { emissive: theme.eye, emissiveIntensity: 1.2 });
  mat('pole', theme.rail);
  mats.beltTop = new THREE.MeshStandardMaterial({ map: beltTexture(theme), roughness: 0.9, metalness: 0 });

  const hemi = new THREE.HemisphereLight(0xffffff, 0x445066, 1.15); scene.add(hemi);
  const sun = new THREE.DirectionalLight(0xffffff, 2.1);
  sun.position.set(-5, 11, 9); sun.castShadow = true;
  sun.shadow.mapSize.set(1024, 1024);
  Object.assign(sun.shadow.camera, { left: -9, right: 9, top: 9, bottom: -9, near: 1, far: 30 });
  sun.shadow.bias = -0.0004;
  scene.add(sun);
  const rim = new THREE.PointLight(new THREE.Color(theme.accent), 0, 8, 1.6); rim.position.set(PICK_X, 2.2, 0.4); scene.add(rim);

  const floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), mats.floor);
  floor.rotation.x = -Math.PI / 2; floor.position.y = -0.2; floor.receiveShadow = true; scene.add(floor);
  const grid = new THREE.GridHelper(40, 40, theme.grid, theme.grid); grid.position.y = -0.19; grid.material.transparent = true; grid.material.opacity = 0.55; scene.add(grid);

  // belt
  const L = BELT_END - BELT_START;
  const cx = (BELT_START + BELT_END) / 2;
  const top = new THREE.Mesh(new THREE.PlaneGeometry(L, 1.8), mats.beltTop);
  top.rotation.x = -Math.PI / 2; top.position.set(cx, 0.001, 0); top.receiveShadow = true; scene.add(top);
  const body = box(L, 0.3, 1.9, mats.rail); body.position.set(cx, -0.16, 0); scene.add(body);
  for (const z of [-0.95, 0.95]) { const r = box(L, 0.16, 0.08, mats.rail); r.position.set(cx, 0.05, z); scene.add(r); }
  for (const x of [BELT_START + 0.5, cx, BELT_END - 0.5]) for (const z of [-0.75, 0.75]) { const l = box(0.12, 0.3, 0.12, mats.rail); l.position.set(x, -0.35, z); scene.add(l); }
  const hopper = box(0.5, 0.8, 1.9, mats.rail); hopper.position.set(BELT_START - 0.25, 0.25, 0); scene.add(hopper);

  // exchange square, bin, tray
  const cell = box(1.15, 0.06, 1.15, mats.cell); cell.position.set(CELL[0], 0.03, CELL[2]); scene.add(cell);
  for (const [dx, dz] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) { const m = box(0.12, 0.07, 0.12, mats.accent); m.position.set(CELL[0] + dx * 0.55, 0.035, CELL[2] + dz * 0.55); scene.add(m); }
  const bin = new THREE.Mesh(new THREE.CylinderGeometry(0.62, 0.5, 0.9, 32, 1, true), mats.bin); bin.material.side = THREE.DoubleSide;
  bin.position.set(TRASH[0], 0.25, TRASH[2]); bin.castShadow = true; scene.add(bin);
  const binFloor = new THREE.Mesh(new THREE.CircleGeometry(0.5, 24), mats.bin); binFloor.rotation.x = -Math.PI / 2; binFloor.position.set(TRASH[0], -0.2, TRASH[2]); scene.add(binFloor);
  const tray = box(1.2, 0.08, 0.9, mats.cell); tray.position.set(TRAY[0], 0.04, TRAY[2]); scene.add(tray);

  // camera mast over the pick point
  const pole = box(0.1, 3.6, 0.1, mats.pole); pole.position.set(PICK_X + 0.1, 1.6, -1.25); scene.add(pole);
  const arm = box(0.1, 0.1, 1.35, mats.pole); arm.position.set(PICK_X + 0.1, 3.35, -0.6); scene.add(arm);
  const cam = box(0.55, 0.3, 0.45, mats.so101Dark); cam.position.set(PICK_X, 3.3, 0); scene.add(cam);
  const lens = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.12, 0.1, 20), mats.eye); lens.position.set(PICK_X, 3.12, 0); scene.add(lens);
  const cone = new THREE.Mesh(new THREE.ConeGeometry(1.35, 3.1, 40, 1, true), new THREE.MeshBasicMaterial({ color: theme.eye, transparent: true, opacity: 0, depthWrite: false, side: THREE.DoubleSide }));
  cone.position.set(PICK_X, 1.55, 0); scene.add(cone);

  // arms
  const so = makeArm(SO101, { body: mats.so101, dark: mats.so101Dark, jaw: mats.so101Jaw }, { thick: 1, jawLen: 0.5, jawW: 1.15 });   // enlarged jaws, like the real printed ones
  const romo = makeArm(ROMO, { body: mats.romo, dark: mats.romoDark, jaw: mats.romoJaw }, { thick: 1.15, jawLen: 0.5, jawW: 1.3 });
  scene.add(so.root, romo.root);
  let realRomo = null;
  let real = null;                                                       // the real SO-101 replaces the simplified one once loaded

  // pieces
  const pools = {};
  for (const kind of KINDS) {
    const geo = pieceGeometry(kind);
    pools[kind] = Array.from({ length: POOL }, () => {
      const m = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: KIND_COLOR[kind], roughness: 0.45, metalness: 0.05 }));
      m.castShadow = true; m.receiveShadow = true; m.visible = false; scene.add(m); return m;
    });
  }

  // search zone (the "film" scan)
  const scan = new THREE.Group(); scan.position.set(PICK_X, 0.03, 0); scene.add(scan);
  const scanMat = new THREE.MeshBasicMaterial({ color: theme.eye, transparent: true, opacity: 0, depthWrite: false });
  const frameMats = [scanMat];
  const bar = (w, d) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, 0.02, d), scanMat); return m; };
  const zoneW = 3.4;
  const zone = new THREE.Group(); scan.add(zone);
  for (const z of [-0.9, 0.9]) { const b = bar(zoneW, 0.03); b.position.z = z; zone.add(b); }
  for (const x of [-zoneW / 2, zoneW / 2]) { const b = bar(0.03, 1.8); b.position.x = x; zone.add(b); }
  for (let i = 1; i < 8; i += 1) { const b = bar(0.012, 1.8); b.position.x = -zoneW / 2 + (zoneW / 8) * i; zone.add(b); }
  for (let i = 1; i < 4; i += 1) { const b = bar(zoneW, 0.012); b.position.z = -0.9 + (1.8 / 4) * i; zone.add(b); }
  const sweepMat = new THREE.MeshBasicMaterial({ color: theme.eye, transparent: true, opacity: 0, depthWrite: false });
  const sweep = new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.03, 1.8), sweepMat); scan.add(sweep);
  const brackets = new THREE.Group(); scan.add(brackets);
  const bracketMat = new THREE.MeshBasicMaterial({ color: theme.accent, transparent: true, opacity: 0, depthWrite: false });
  for (const [sx, sz] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
    const a = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.04, 0.04), bracketMat); a.position.set(sx * 0.9, 0, sz * 1.0); brackets.add(a);
    const b = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.04, 0.2), bracketMat); b.position.set(sx * 1.0, 0, sz * 0.9); brackets.add(b);
    a.userData.s = [sx, sz, 0.9, 1.0]; b.userData.s = [sx, sz, 1.0, 0.9];
  }
  const label = new THREE.Sprite(new THREE.SpriteMaterial({ transparent: true, depthWrite: false, opacity: 0 }));
  label.scale.set(2.4, 0.45, 1); label.position.set(PICK_X, 1.05, 0); scene.add(label);
  let labelText = '';

  const tmp = new THREE.Color();
  return {
    scene, mats,
    apply(state) {
      mats.beltTop.map.offset.x = -state.belt.travel / 0.6;
      const used = Object.fromEntries(KINDS.map((k) => [k, 0]));
      for (const kind of KINDS) for (const m of pools[kind]) m.visible = false;
      for (const p of state.pieces) {
        const m = pools[p.kind][used[p.kind]]; used[p.kind] += 1;
        if (!m) continue;
        m.visible = true; m.position.set(p.pos[0], p.pos[1], p.pos[2]); m.rotation.y = p.rotY; m.scale.setScalar(p.scale);
        m.material.color.set(p.conform ? KIND_COLOR[p.kind] : tmp.set(KIND_COLOR[p.kind]).lerp(new THREE.Color('#222'), 0.35));
      }
      if (real) real.update(state.so101); else so.update(state.so101);
      if (realRomo) realRomo.update(state.romo); else romo.update(state.romo);
      const s = state.scan;
      scanMat.opacity = s.opacity * 0.55; sweepMat.opacity = s.opacity * (s.sweep > 0 && s.sweep < 1 ? 0.9 : 0);
      sweep.position.x = -zoneW / 2 + zoneW * s.sweep;
      bracketMat.opacity = s.opacity;
      bracketMat.color.set(s.locked ? theme.accent : theme.eye);
      for (const b of brackets.children) { const [sx, sz, ax, az] = b.userData.s; b.position.set(sx * ax * s.size * 0.72, 0, sz * az * s.size * 0.72); }
      cone.material.opacity = s.opacity * 0.07; rim.intensity = s.opacity * (s.locked ? 7 : 2);
      if (s.label !== labelText) { labelText = s.label; label.material.map?.dispose(); label.material.map = s.label ? labelTexture(s.label) : null; label.material.needsUpdate = true; }
      label.material.opacity = s.label ? s.opacity : 0;
      const cp = state.camera.pos; const dist = Math.hypot(cp[0] - PICK_X, cp[1] - 1.05, cp[2]);
      const k = Math.min(1, Math.max(0.22, dist / 14));         // smaller label when the camera is close
      label.scale.set(2.4 * k, 0.45 * k, 1);
      void frameMats;
    },
    realMaterials: () => ({ body: mats.realBody, dark: mats.realDark, jaw: mats.realJaw }),
    realRomoMaterials: () => ({ body: mats.realRomo, dark: mats.realRomoDark, jaw: mats.realRomoJaw }),
    useRealRomo(ctrl) { realRomo = ctrl; scene.remove(romo.root); scene.add(ctrl.root); },
    useRealSo101(ctrl) { real = ctrl; scene.remove(so.root); scene.add(ctrl.root); },
    setTheme(t) {
      scene.background.set(t.bg); scene.fog.color.set(t.bg);
      const set = (key, c) => mats[key].color.set(c);
      set('floor', t.floor); set('rail', t.rail); set('bin', t.bin); set('cell', t.cell); set('so101', t.arm); set('so101Dark', t.armDark); set('so101Jaw', t.jaw); set('realBody', t.arm); set('realDark', t.armDark); set('realJaw', t.jaw);
      set('romo', t.romo); set('romoDark', t.romoDark); set('romoJaw', t.armDark); set('realRomo', t.romo); set('realRomoDark', t.romoDark); set('realRomoJaw', t.armDark); set('pole', t.rail);
      mats.accent.color.set(t.accent); mats.accent.emissive.set(t.accent); mats.eye.color.set(t.eye); mats.eye.emissive.set(t.eye);
      grid.material.color.set(t.grid); scanMat.color.set(t.eye); sweepMat.color.set(t.eye); cone.material.color.set(t.eye); rim.color.set(t.accent);
      mats.beltTop.map.dispose(); mats.beltTop.map = beltTexture(t); mats.beltTop.needsUpdate = true;
    },
    dispose() {
      scene.traverse((o) => {
        o.geometry?.dispose?.();
        for (const m of [].concat(o.material ?? [])) { m.map?.dispose?.(); m.dispose?.(); }
      });
    },
  };
}
