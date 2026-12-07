// A small V gripper (the one the team designed) that follows the cursor like a puppy while the visitor reads "Notre histoire":
// a spring that is a little slow and overshoots, the beak turns towards where it goes, and the jaws open when it moves fast or when
// it is over a text. Only with a real pointer and without reduced motion; it draws nothing at rest.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

const PARTS = [{ id: 'support_fixe', color: 0xecebe7, jaw: 0 }, { id: 'embout_fixe', color: 0xef2b2d, jaw: 0 }, { id: 'support_mobile', color: 0xc9ccd2, jaw: 1 }, { id: 'embout_mobile', color: 0xff6b5e, jaw: 1 }];
const SIZE = 190; const SPRING = { k: 70, c: 9 };

export function mountPuppy(zone) {
  if (!matchMedia('(hover: hover) and (pointer: fine)').matches || matchMedia('(prefers-reduced-motion: reduce)').matches) return { dispose() {} };
  const canvas = document.createElement('canvas'); canvas.className = 'puppy'; canvas.setAttribute('aria-hidden', 'true'); canvas.width = canvas.height = SIZE * 1.5; document.body.append(canvas);
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'low-power' }); } catch { canvas.remove(); return { dispose() {} }; }
  renderer.setPixelRatio(1); renderer.setSize(SIZE * 1.5, SIZE * 1.5, false); renderer.setClearColor(0x000000, 0);
  const scene = new THREE.Scene();
  scene.add(new THREE.HemisphereLight(0xffffff, 0x20222a, 2.1)); const key = new THREE.DirectionalLight(0xffffff, 2.2); key.position.set(0.4, 0.8, 0.6); scene.add(key);
  const camera = new THREE.PerspectiveCamera(32, 1, 0.01, 5); camera.position.set(0, 0, 0.33);
  const pivot = new THREE.Group(); scene.add(pivot);
  const jaws = [];
  const pos = { x: innerWidth * 0.7, y: innerHeight * 0.5, vx: 0, vy: 0 }; const to = { x: pos.x, y: pos.y }; let angle = 0; let open = 0; let over = false;
  let raf = 0; let on = false; let last = 0; let still = 0; let ready = false;

  new GLTFLoader().loadAsync(String(new URL('pince-v90.glb', document.baseURI))).then((gltf) => {
    const all = new THREE.Group(); const box = new THREE.Box3();
    for (const p of PARTS) {
      const n = gltf.scene.getObjectByName(p.id).clone();
      n.traverse((o) => { if (o.isMesh) { o.material = new THREE.MeshStandardMaterial({ color: p.color, roughness: 0.5, metalness: 0.05 }); o.geometry.computeVertexNormals(); } });
      all.add(n); if (p.jaw) jaws.push(n);
    }
    box.setFromObject(all); const c = box.getCenter(new THREE.Vector3()); all.position.set(-c.x, -c.y, -c.z);
    const holder = new THREE.Group(); holder.add(all); holder.rotation.x = -Math.PI / 2; pivot.add(holder); ready = true; wake();
  }).catch(() => {});

  const draw = (now) => {
    raf = 0; const dt = Math.min(0.05, (now - (last || now)) / 1000); last = now;
    pos.vx += ((to.x - pos.x) * SPRING.k - pos.vx * SPRING.c) * dt; pos.vy += ((to.y - pos.y) * SPRING.k - pos.vy * SPRING.c) * dt;
    pos.x += pos.vx * dt; pos.y += pos.vy * dt;
    const speed = Math.hypot(pos.vx, pos.vy);
    if (speed > 60) { const a = Math.atan2(-pos.vy, pos.vx); let d = a - angle; d = Math.atan2(Math.sin(d), Math.cos(d)); angle += d * (1 - Math.exp(-dt * 6)); }
    open += ((over ? 0.9 : Math.min(1, speed / 900) * 0.8) - open) * (1 - Math.exp(-dt * 10));
    pivot.rotation.set(0.35, 0, angle, 'XYZ'); pivot.rotation.y = -0.45;
    for (const j of jaws) j.position.z = open * 0.012;
    canvas.style.transform = `translate(${(pos.x - SIZE / 2).toFixed(1)}px, ${(pos.y - SIZE / 2).toFixed(1)}px)`;
    if (ready) renderer.render(scene, camera);
    still = speed < 8 && Math.hypot(to.x - pos.x, to.y - pos.y) < 0.8 && open < 0.02 && !over ? still + 1 : 0;
    if (on && still < 3) raf = requestAnimationFrame(draw);
  };
  const wake = () => { still = 0; if (on && !raf) { last = performance.now() - 16; raf = requestAnimationFrame(draw); } };
  const move = (e) => { to.x = e.clientX + 46; to.y = e.clientY + 30; over = !!e.target.closest?.('.story article'); wake(); };
  addEventListener('pointermove', move, { passive: true });
  const io = new IntersectionObserver((e) => { on = e[0].isIntersecting; canvas.style.opacity = on ? '1' : '0'; if (on) wake(); }, { rootMargin: '-10% 0px' }); io.observe(zone);
  return { dispose() { io.disconnect(); removeEventListener('pointermove', move); renderer.dispose(); canvas.remove(); } };
}
