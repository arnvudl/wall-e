// The one entry point: the page player and, later, Remotion call exactly this. No loop of its own.
import * as THREE from 'three';
import { frame } from './state.js';
import { buildCell } from './build.js';
import { themeByName } from './theme.js';
import { loadRealSo101 } from './real-so101.js';

const clampShift = (f) => (Number.isFinite(f) ? Math.min(0.4, Math.max(0, f)) : 0);

export class WebGLUnavailable extends Error {
  constructor(cause) { super('WebGL indisponible'); this.name = 'WebGLUnavailable'; this.cause = cause; }
}

/**
 * @param {HTMLCanvasElement} canvas
 * @param {{theme?: 'dark'|'light', pixelRatio?: number, width?: number, height?: number}} [options]
 * @returns {{ready: Promise<void>, render: (t:number)=>object, resize: (w:number,h:number)=>void, setTheme: (name:string)=>void, dispose: ()=>void}}
 */
export function createPresentation(canvas, options = {}) {
  let theme = themeByName(options.theme);
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'low-power' });
  } catch (error) {
    throw new WebGLUnavailable(error);
  }
  renderer.setPixelRatio(Math.min(options.pixelRatio ?? 1, 2));
  renderer.shadowMap.enabled = true;

  const cell = buildCell(theme);
  const camera = new THREE.PerspectiveCamera(36, 1, 0.1, 80);
  let lastT = 0;
  let lost = false;
  let shift = 0;                                                                         // fraction of the width the picture is pushed right (room for text)
  let size = [options.width ?? (canvas.clientWidth || 800), options.height ?? (canvas.clientHeight || 450)];

  const onLost = (e) => { e.preventDefault(); lost = true; };
  const onRestored = () => { lost = false; draw(lastT); };
  canvas.addEventListener('webglcontextlost', onLost);
  canvas.addEventListener('webglcontextrestored', onRestored);

  function fit() {
    const [w, h] = size;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.fov = camera.aspect < 1 ? 50 : camera.aspect < 1.4 ? 42 : 34;                // portrait / iPad: wider view
    if (shift) camera.setViewOffset(w, h, -w * shift, 0, w, h); else camera.clearViewOffset();
    camera.updateProjectionMatrix();
  }
  fit();

  function draw(t) {
    const state = frame(t, { camera: options.camera });
    cell.apply(state);
    const k = camera.aspect < 1 ? 0.3 : camera.aspect < 1.4 ? 0.3 : 0;
    const target = options.view?.target ?? state.camera.target;
    const f = 1;                                             // very wide frame: come closer
    const base = options.view?.pos ?? state.camera.pos;
    const [px, py, pz] = options.view || options.camera === 'cinematic' ? base : [base[0] + k * 1.2, base[1] + k * 1.6, base[2] + k * 2.4];
    camera.position.set(target[0] + (px - target[0]) * f, target[1] + (py - target[1]) * f, target[2] + (pz - target[2]) * f);
    camera.lookAt(target[0], target[1], target[2]);
    if (!lost) renderer.render(cell.scene, camera);
    return state;
  }

  const modelUrl = options.so101Url ?? (typeof document !== 'undefined' ? new URL('so101.glb', document.baseURI) : null);
  // The real model is optional: if the file is missing or broken, the simplified arm stays and the page still works.
  const ready = modelUrl
    ? loadRealSo101(modelUrl, cell.realMaterials()).then((ctrl) => { cell.useRealSo101(ctrl); draw(lastT); }).catch(() => {})
    : Promise.resolve();

  return {
    ready,
    render(t) { lastT = t; return draw(t); },
    resize(w, h) { size = [Math.max(1, Math.floor(w)), Math.max(1, Math.floor(h))]; fit(); draw(lastT); },
    setShift(fraction) { shift = clampShift(fraction); fit(); draw(lastT); },
    setTheme(name) { theme = themeByName(name); cell.setTheme(theme); draw(lastT); },
    dispose() {
      canvas.removeEventListener('webglcontextlost', onLost);
      canvas.removeEventListener('webglcontextrestored', onRestored);
      cell.dispose();
      renderer.dispose();
    },
  };
}
