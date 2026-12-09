import { existsSync, readFileSync, statSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { ZONES, buildGesture, twinToArm } from '../src/site/hero-motion.js';

const src = readFileSync('src/site/hero3d.js', 'utf8');

describe('hero: real mat, real light, one gripper', () => {
  it('the star and the exchange square come from the twin and the recording, and the replayed arm reaches both', () => {
    expect(ZONES.star[0]).toBeCloseTo(0.1958, 3); expect(ZONES.star[1]).toBeCloseTo(-0.1115, 3);   // event of tick 2887 of the recording
    expect(ZONES.exchange[0]).toBeCloseTo(0.148, 3); expect(ZONES.exchange[1]).toBeCloseTo(0.2356, 3);
    expect(twinToArm([0.2702, 0.0353]).map((v) => Math.abs(v))).toEqual([0, 0].map((v) => expect.closeTo(v, 6)));   // the base of the arm is the origin
    expect(buildGesture(0).frames.length).toBeGreaterThan(100);
  });
  it('the mat texture is the photo of the twin, not a drawn grid', () => {
    expect(existsSync('public/cell/tapis.png')).toBe(true);
    expect(src).toContain("cell/tapis.png");
    expect(src).not.toContain('matCanvasTexture');
  });
  it('the light is a CC0 HDRI with its notice, small enough, with a fallback', () => {
    expect(statSync('public/env/studio_small_09_1k.hdr').size).toBeLessThan(2_000_000);
    expect(readFileSync('public/env/NOTICE.txt', 'utf8')).toMatch(/CC0/);
    expect(src).toContain('HDRLoader'); expect(src).toContain('RoomEnvironment');
  });
  it('the stock fixed jaw is hidden so that only the V gripper of the team shows', () => {
    expect(src).toMatch(/STOCK_JAW = 'gripper_link_v1'/);
    expect(src).toMatch(/o\.name === STOCK_JAW/);
  });
});

describe('opening picture and team page', () => {
  it('the opening is the whole fresco cut out, 50/50: the map exists and the gap is its middle column', () => {
    const adam = readFileSync('src/site/adam.js', 'utf8');
    expect(existsSync('public/art/adam-map.png')).toBe(true);
    expect(adam).toContain('art/adam-map.png'); expect(adam).toContain('gapCol = cols / 2');
    expect(existsSync('public/art/hands-map.png')).toBe(false);
  });
  it('the team page no longer asks Tim to review, tells what each one brought, and the portraits turn to colour on hover', () => {
    const html = readFileSync('equipe.html', 'utf8'); const css = readFileSync('src/site/site.css', 'utf8');
    expect(html).not.toContain('À relire par Tim');
    expect((html.match(/<h3>Dans ce projet<\/h3>/g) ?? []).length).toBe(2);
    expect(css).toMatch(/\.who:hover \.portrait[^{]*\{\s*filter:\s*none/);
  });
  it('the cursor steers the tool tip (not a look-at): a cursor on the right reaches further than one on the left', async () => {
    const { mousePose } = await import('../src/site/hero-motion.js'); const { forward } = await import('../src/scene/so101-real.js');
    expect(forward(mousePose(1, 0)).tip[0]).toBeGreaterThan(forward(mousePose(-1, 0)).tip[0] + 0.08);
    expect(forward(mousePose(0, -1)).tip[2]).toBeGreaterThan(forward(mousePose(0, 1)).tip[2] + 0.1);
  });
});

describe('gripper, clamp and texts after the photos and the recording of 2026-12-08', () => {
  const glbNodes = () => { const b = readFileSync('public/pince-v90.glb'); const len = b.readUInt32LE(12); return JSON.parse(b.subarray(20, 20 + len).toString()).nodes.map((n) => n.name); };
  it('the gripper has its screws (two per plate, four on the hub) and the moving plate has its square hole', () => {
    expect(glbNodes()).toEqual(expect.arrayContaining(['support_fixe', 'support_mobile', 'embout_fixe', 'embout_mobile', 'vis_embout_fixe', 'vis_embout_mobile', 'vis_support_mobile']));
    expect(src).toMatch(/M\.inox/); expect(src).toMatch(/jawG\.rotation\.y/);               // the moving jaw turns with the recorded jaw angle
    expect(existsSync('tools/make-pince-v2.mjs')).toBe(true); expect(existsSync('tools/assets/pince-v90-base.glb')).toBe(true);
  });
  it('the clamp is black with a round red knob and a red pad', () => {
    expect(src).toMatch(/clamp: std\(0x0f0f12/); expect(src).toMatch(/redPad: std\(0x8f1d18/);
    expect(src).toMatch(/M\.redPad, 0\.014, 0\.077, 0\.0125/);                             // the knob, on the side of the handle
  });
  it('says nearly three hundred demonstrations (294 episodes), not more than three hundred', () => {
    for (const f of ['index.html', 'equipe.html']) { const t = readFileSync(f, 'utf8'); expect(t, f).toContain('près de trois cents démonstrations'); expect(t, f).not.toContain('plus de trois cents'); }
  });
  it('Romo is 50 cm from the base of the SO-101 in the render script, on the table', () => {
    const py = readFileSync('tools/render-cell.py', 'utf8'); const m = py.match(/ROMO_AT = json\.loads\(ENV\('ROMO_AT', '\[([-\d.]+), ([-\d.]+)\]'\)\)/);
    expect(m).not.toBeNull(); expect(Math.hypot(Number(m[1]) - 0.2702, Number(m[2]) - 0.0353)).toBeCloseTo(0.5, 2);
    expect(py).toContain("'socle-romo'");
  });
});

describe('hero: Romo in the 3D scene, on his cart', () => {
  it('his place in the scene is the one of the render: 50 cm from the base of the SO-101', () => {
    const m = src.match(/const ROMO_AT = \[([-\d.]+), ([-\d.]+)\];/); expect(m).not.toBeNull();
    expect(Math.hypot(Number(m[1]) - 0.2702, Number(m[2]) - 0.0353)).toBeCloseTo(0.5, 2);
    const py = readFileSync('tools/render-cell.py', 'utf8'); expect(py).toContain(`'[${m[1]}, ${m[2]}]'`);
  });
  it('the arm and the cart are light files, fetched only when step 6 is near', () => {
    expect(statSync('public/romo.glb').size).toBeLessThan(250_000); expect(statSync('public/romo-chariot.glb').size).toBeLessThan(220_000);
    const load = Number(src.match(/const ROMO_LOAD_AT = ([\d.]+);/)[1]); const from = Number(src.match(/const ROMO_DROP = \{ from: ([\d.]+)/)[1]); expect(load).toBeGreaterThan(0.3); expect(load).toBeLessThan(from - 0.1);   // lazy, but finished well before he comes down
    expect(src).toMatch(/if \(p > ROMO_LOAD_AT && !romoLoading\) loadRomo\(\)/);
    expect(src.split('so101.glb')[1].split(']);')[0]).not.toContain('romo');   // not part of the first load
  });
  it('Romo comes down from above the screen, tied to the scroll, with a soft landing and no pop', () => {
    expect(src).toContain('romo.group.position.y = ROMO_DROP.height * (1 - d) ** 3');             // ease-out cubic, same curve when scrolling up
    expect(src).not.toContain('romo.group.position.x');   // vertical descent, from above; the timing (during the camera move to step 6) keeps it beside the table
    expect(src).toContain('const T = { x0: -0.14, x1: 0.60, y0: -0.46, y1: 0.09 }');                 // the table of the photos, not too big
    expect(src).toContain('romo.group.visible = d > 0.0005');
    expect(src).not.toMatch(/baseOpacity\.set\(m, show\)/);                                        // no fade-in: he travels, he does not appear
    const h = Number(src.match(/height: ([\d.]+)/)[1]); expect(h).toBeGreaterThan(1.2);        // starts well above the top of the frame
  });
  it('the cart in the render has four swivel casters and the render script can export it', () => {
    const py = readFileSync('tools/render-cell.py', 'utf8');
    expect(py).toContain("chariot-pneu{k}"); expect(py).toContain("chariot-jante{k}"); expect(py).toContain("chariot-tete{k}"); expect(py).toContain("box('table-pied'"); expect(py).toContain("chariot-fourche"); expect(py).toContain("for k, (px, py) in enumerate(corners)");
    expect(py).toContain("CART_GLB");
  });
  it('the bin of the render follows our photos: pale card, flared walls, round hole in the floor, no flaps', () => {
    const py = readFileSync('tools/render-cell.py', 'utf8'); expect(py).toContain("'trou'"); expect(py).toContain('LEAN'); expect(py).not.toContain('boite-rabat');
    expect(py).not.toContain("box('boite-fond', bx['x'], bx['y'], 0, w, cardboard)");
  });
  it('the scroll hint leaves the picture after the opening and sits in a corner, never on the mat', () => {
    expect(src).toMatch(/hint\.style\.opacity = \(1 - smooth\(0\.045, 0\.075, p\)\)/);
    expect(readFileSync('src/site/site.css', 'utf8')).toMatch(/\.robot \.hint \{[^}]*top: clamp/);
  });
});
