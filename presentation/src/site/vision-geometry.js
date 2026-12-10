// Pinhole camera with one radial term, same model as robot_control/twin/camera.py. Pure maths.
// World: metres, origin at ArUco 0, x right, y up on the top view, z up. A camera is { f, k1, R (world->camera rows), C (centre) }.
export const WIDTH = 640;
export const HEIGHT = 360;
export const TOP_Z = 0.0135;                                      // top face of a piece

const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

export function project(cam, p) {
  const d = [p[0] - cam.C[0], p[1] - cam.C[1], p[2] - cam.C[2]];
  const z = dot(cam.R[2], d);
  const x = dot(cam.R[0], d) / z;
  const y = dot(cam.R[1], d) / z;
  const k = 1 + cam.k1 * (x * x + y * y);
  return [cam.f * x * k + WIDTH / 2, cam.f * y * k + HEIGHT / 2];
}

/** Where the ray of a pixel meets the horizontal plane at height z (backproject_to_plane). */
export function backproject(cam, [u, v], z) {
  const x0 = (u - WIDTH / 2) / cam.f;
  const y0 = (v - HEIGHT / 2) / cam.f;
  let x = x0;
  let y = y0;
  for (let i = 0; i < 10; i += 1) {                               // undo the distortion by fixed-point iteration
    const k = 1 + cam.k1 * (x * x + y * y);
    x = x0 / k;
    y = y0 / k;
  }
  const dir = [0, 1, 2].map((i) => x * cam.R[0][i] + y * cam.R[1][i] + cam.R[2][i]);
  const t = (z - cam.C[2]) / dir[2];
  return dir.map((d, i) => cam.C[i] + t * d);
}

/** Row-major world matrix and vertical field of view of the Three.js camera that sees what this camera sees. */
export function povPose({ R, C, f }) {
  const [right, down, forward] = R;
  const matrix = [
    right[0], -down[0], -forward[0], C[0],
    right[1], -down[1], -forward[1], C[1],
    right[2], -down[2], -forward[2], C[2],
    0, 0, 0, 1,
  ];
  return { matrix, fov: (2 * Math.atan(HEIGHT / 2 / f) * 180) / Math.PI };
}

/** Millimetres of error if the ray through the top of a piece is cut on the mat (z = 0) instead of at 13.5 mm. */
export function heightError(cam, [x, y]) {
  const wrong = backproject(cam, project(cam, [x, y, TOP_Z]), 0);
  return Math.hypot(wrong[0] - x, wrong[1] - y) * 1000;
}

/** What the viewer shows for a viewpoint. Without 3D there is nothing to blend a photo with. */
export function stageState(view, has3d) {
  if (!has3d) return { photo: view === 'libre' ? 'dessus' : view, slider: false, hint: 'La 3D ne démarre pas sur ce navigateur : voici les vraies photos' };
  if (view === 'libre') return { photo: null, slider: false, hint: 'Faites tourner la cellule à la souris' };
  return { photo: view, slider: true, hint: 'Poussez le curseur vers « 3D » pour comparer' };
}
