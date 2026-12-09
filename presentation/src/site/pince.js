// A4 — the designed gripper (FreeCAD parts of the team, V90 tips, 25 mm) as an exploded view you can turn.
// Shown on its own: it is not placed on the arm model (see GATE1.md). The model is public/pince-v90.glb (tools/make-pince.mjs).
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';

const PARTS = [                                  // glTF node, colour, offset of the exploded state (metres, assembly frame: x forward, z jaw opening)
  { id: 'support_fixe', color: 0x6e7178, away: [0, 0, -0.05] },
  { id: 'embout_fixe', color: 0xbb531b, away: [0.055, 0, -0.025] },
  { id: 'support_mobile', color: 0xaeb2b9, away: [0, 0, 0.05] },
  { id: 'embout_mobile', color: 0xdf6220, away: [0.055, 0, 0.045] },
];

export function mountPince(root) {
  const canvas = root.querySelector('canvas');
  const btn = root.querySelector('[data-explode]');
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'low-power' }); } catch { root.classList.add('no-webgl'); return { dispose() {} }; }
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  const scene = new THREE.Scene();
  scene.add(new THREE.HemisphereLight(0xffffff, 0x20222a, 2.1));
  const key = new THREE.DirectionalLight(0xffffff, 2.2); key.position.set(0.4, 0.8, 0.6); scene.add(key);
  const camera = new THREE.PerspectiveCamera(32, 1, 0.01, 5);
  const pivot = new THREE.Group(); scene.add(pivot);
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const k = { e: reduce ? 1 : 0 };                                            // 0 assembled, 1 exploded
  let yaw = -0.5, pitch = 0.35, raf = 0, visible = false, dragging = false;
  const items = [];

  const size = () => { const w = canvas.clientWidth || 640; const h = canvas.clientHeight || 420; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); };
  const draw = () => {
    raf = 0;
    items.forEach(({ node, base, away }) => node.position.set(base[0] + away[0] * k.e, base[1] + away[1] * k.e, base[2] + away[2] * k.e));
    pivot.rotation.set(pitch, yaw, 0, 'YXZ');
    camera.position.set(0, 0.0, 0.47); camera.lookAt(0, 0, 0);
    renderer.render(scene, camera);
  };
  const ask = () => { if (!raf && visible) raf = requestAnimationFrame(draw); };

  new GLTFLoader().loadAsync(String(new URL('pince-v90.glb', document.baseURI))).then((gltf) => {
    const box = new THREE.Box3(); const all = new THREE.Group();
    PARTS.forEach((p) => {
      const node = gltf.scene.getObjectByName(p.id).clone();
      node.traverse((o) => { if (o.isMesh) { o.material = new THREE.MeshStandardMaterial({ color: p.color, roughness: 0.5, metalness: 0.05 }); o.geometry.computeVertexNormals(); } });
      all.add(node); items.push({ node, base: [0, 0, 0], away: p.away });
    });
    box.setFromObject(all);
    const c = box.getCenter(new THREE.Vector3());
    all.position.set(-c.x, -c.y, -c.z);
    const holder = new THREE.Group(); holder.add(all); holder.rotation.x = -Math.PI / 2;        // assembly z (jaw opening) points up on screen
    pivot.add(holder);
    size(); ask();
    root.classList.add('ready');
  });

  const ro = new ResizeObserver(() => { size(); ask(); }); ro.observe(canvas);
  new IntersectionObserver((e) => { visible = e[0].isIntersecting; ask(); }, { threshold: 0.1 }).observe(canvas);
  canvas.addEventListener('pointerdown', (ev) => { dragging = true; canvas.setPointerCapture(ev.pointerId); });
  canvas.addEventListener('pointerup', () => { dragging = false; });
  canvas.addEventListener('pointermove', (ev) => { if (!dragging) return; yaw += ev.movementX * 0.008; pitch = Math.max(-1.2, Math.min(1.2, pitch + ev.movementY * 0.008)); ask(); });
  canvas.addEventListener('keydown', (ev) => { const d = { ArrowLeft: [-0.12, 0], ArrowRight: [0.12, 0], ArrowUp: [0, -0.12], ArrowDown: [0, 0.12] }[ev.key]; if (d) { ev.preventDefault(); yaw += d[0]; pitch = Math.max(-1.2, Math.min(1.2, pitch + d[1])); ask(); } });
  // on the home page the gripper is driven by the scroll: it comes apart, turns, and the legend names the parts one after the other
  const scrub = root.hasAttribute('data-scrub') && !reduce;
  if (scrub) {
    const track = root.querySelector('.pince-track') || root; const parts = [...root.querySelectorAll('[data-part]')];
    ScrollTrigger.create({ trigger: track, start: 'top top', end: 'bottom bottom', scrub: 0.5, onUpdate: (st) => {
      const p = st.progress; const e = Math.min(1, Math.max(0, (p - 0.08) / 0.5));
      k.e = e * e * (3 - 2 * e); yaw = -0.5 + p * 1.7; pitch = 0.35 - 0.2 * Math.sin(p * Math.PI);
      parts.forEach((el, i) => el.classList.toggle('on', p > 0.3 + i * 0.12)); ask();
    } });
    btn?.setAttribute('hidden', '');
  }
  const go = (to) => { btn?.setAttribute('aria-pressed', String(to === 1)); if (btn) btn.textContent = to === 1 ? 'Assembler' : 'Éclater'; root.dataset.state = to === 1 ? 'exploded' : 'assembled'; gsap.to(k, { e: to, duration: reduce ? 0 : 1.1, ease: 'power2.inOut', onUpdate: ask }); };
  btn?.addEventListener('click', () => go(k.e < 0.5 ? 1 : 0));
  if (!reduce && !scrub) setTimeout(() => go(1), 900);
  return { dispose() { ro.disconnect(); renderer.dispose(); } };
}
