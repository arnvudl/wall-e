// Page B: what the three cameras see. The 3D view must be the real camera, and every number comes from the real session.
import { describe, expect, it } from 'vitest';
import { existsSync, readFileSync } from 'node:fs';
import { PerspectiveCamera, Vector3 } from 'three';
import { project, backproject, povPose, heightError, stageState } from '../src/site/vision-geometry.js';

const data = JSON.parse(readFileSync('src/site/vision-data.json', 'utf8'));
const html = readFileSync('technique-b.html', 'utf8');
const VIEWS = ['dessus', 'paysage', 'pc'];

describe('camera model', () => {
  it.each(VIEWS)('%s: the stored pose reprojects the ArUco corners seen in the photo', (view) => {
    const seen = data.markers.filter((m) => m.view === view);
    expect(seen.length).toBeGreaterThan(0);
    for (const m of seen) m.world.forEach((p, i) => {
      const [u, v] = project(data.cameras[view], p);
      expect(Math.hypot(u - m.pixels[i][0], v - m.pixels[i][1])).toBeLessThan(2);
    });
  });

  it.each(VIEWS)('%s: backproject is the inverse of project on the top face of a piece', (view) => {
    const p = [0.1, -0.15, 0.0135];
    const back = backproject(data.cameras[view], project(data.cameras[view], p), 0.0135);
    back.forEach((x, i) => expect(x).toBeCloseTo(p[i], 5));
  });

  it.each(VIEWS)('%s: the Three.js camera shows the same picture as the pinhole model', (view) => {
    const cam = data.cameras[view];
    const { matrix, fov } = povPose(cam);
    const three = new PerspectiveCamera(fov, 640 / 360, 0.01, 10);
    three.matrixAutoUpdate = false;
    three.matrix.set(...matrix);
    three.updateMatrixWorld(true);
    three.matrixWorldInverse.copy(three.matrixWorld).invert();
    for (const p of [[0, 0, 0], [0.2, -0.2, 0.0135], [0.5, -0.36, 0]]) {
      const ndc = new Vector3(...p).project(three);
      const [u, v] = project({ ...cam, k1: 0 }, p);
      expect((ndc.x + 1) * 320).toBeCloseTo(u, 1);
      expect((1 - ndc.y) * 180).toBeCloseTo(v, 1);
    }
  });

  it('forgetting the height of a piece costs little from above and a lot from the side', () => {
    const c = data.pieces[0].centre;
    expect(heightError(data.cameras.dessus, c)).toBeLessThan(4);
    expect(heightError(data.cameras.paysage, c)).toBeGreaterThan(15);
  });
});

describe('data of the real session', () => {
  it('four pieces found, each confirmed above the threshold, nothing on an empty spot', () => {
    expect(data.pieces).toHaveLength(4);
    for (const p of data.pieces) expect(p.sidePixels).toBeGreaterThanOrEqual(data.crosscheck.threshold);
    expect(data.crosscheck.emptySpot.pixels).toBeLessThan(data.crosscheck.threshold);
  });
  it('re-fitting on the markers beats the stored calibration', () => {
    for (const v of ['dessus', 'pc']) expect(data.recal[v].after).toBeLessThan(data.recal[v].before / 5);
  });
});

describe('the page', () => {
  it('offers the free view and the eyes of the three cameras, with a real photo behind', () => {
    for (const v of ['libre', ...VIEWS]) expect(html).toContain(`data-view="${v}"`);
    expect(html).toContain('data-fade');
    expect(html).toContain('src="./src/site/vision.js"');
  });
  it('keeps the exact words', () => {
    for (const w of ['sténopé', 'distorsion radiale', 'backproject_to_plane', 'rayon-plan', 'triangulation', 'ArUco']) expect(html).toContain(w);
  });
  it('every picture it names exists and has a text alternative', () => {
    const imgs = [...html.matchAll(/<img\b[^>]*>/g)].map(([t]) => t);
    expect(imgs.length).toBeGreaterThanOrEqual(8);
    for (const tag of imgs) {
      expect(tag).toMatch(/alt="/);
      expect(existsSync(`public/${/src="\.\/([^"]+)"/.exec(tag)[1]}`), tag).toBe(true);
    }
  });
  it('is a slide, not speaker notes', () => {
    expect(html).not.toMatch(/à l[’']oral/i);
  });
});

describe('the viewer never shows a broken state', () => {
  it('free view: the 3D alone, no slider, no photo on top', () => {
    expect(stageState('libre', true)).toMatchObject({ photo: null, slider: false });
  });
  it.each(VIEWS)('%s: the real photo, with the slider to compare it to the 3D', (view) => {
    expect(stageState(view, true)).toMatchObject({ photo: view, slider: true });
  });
  it.each(['libre', ...VIEWS])('%s without 3D: a photo, no slider that fades into nothing, and it says why', (view) => {
    const s = stageState(view, false);
    expect(VIEWS).toContain(s.photo);
    expect(s.slider).toBe(false);
    expect(s.hint).toMatch(/3D/);
  });
});

describe('a reader on their own understands', () => {
  it('says what a pixel is, what the slider does and which setting the top camera keeps', () => {
    expect(html).toMatch(/curseur/);
    expect(html).toMatch(/caméra du dessus garde/);
    expect(readFileSync('technique-a.html', 'utf8')).not.toContain('Chaque caméra se recale');
  });
});

describe('one subject per page: B says where the piece is, C says which one', () => {
  const c = readFileSync('technique-c.html', 'utf8');
  it('B no longer tells the detection, and points to C', () => {
    expect(html).not.toMatch(/vis-steps|vis-pixels|\/px-/);
    expect(html).toContain('href="./technique-c.html"');
    expect(html).toContain('Où est la pièce');
  });
  it('C shows the four pieces as the camera receives them', () => {
    expect(c).toContain('Quelle pièce');
    expect(c).toContain('Chaque petit carré est un pixel');
    for (const k of ['orange', 'hexa', 'etoile', 'triangle']) expect(c).toContain(`./vision/px-${k}.png`);
  });
});
