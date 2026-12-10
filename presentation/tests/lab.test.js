// The things a visitor can play with: their numbers are the robot's, and the page stays readable without the script.
import { describe, expect, it } from 'vitest';
import { existsSync, readFileSync } from 'node:fs';
import { familyOfHue, queueRun, translate, curveVerdict } from '../src/site/lab-logic.js';

const read = (f) => readFileSync(f, 'utf8');
const data = JSON.parse(read('src/site/lab-data.json'));
const page = (k) => read(`technique-${k}.html`);

describe('calculations', () => {
  it('colour families follow the robot: hues 14, 28, 82, 0 with 9 around', () => {
    expect([14, 28, 82, 176].map(familyOfHue)).toEqual(['orange', 'jaune', 'vert', 'rouge']);
    expect(familyOfHue(50)).toBe('inconnue');
  });
  it('the translator in the browser gives the same angles as the Python one', () => {
    for (const { at, angles } of data.translator.check) translate(data.translator, ...at).forEach((v, i) => expect(v).toBeCloseTo(angles[i], 3));
  });
  it('the arm only waits when the answer is slower than the orders left (35 of 50, at 30 per second)', () => {
    expect(queueRun(442)).toMatchObject({ askAt: 500, left: 35, wait: 0 });
    expect(queueRun(1500).wait).toBeCloseTo(1500 - 35000 / 30, 0);
  });
  it('the test loss of the first run is best at step 2000', () => {
    const run = data.train.runs[0];
    expect(curveVerdict(run.eval, 2000)).toBe('meilleur');
    expect(curveVerdict(run.eval, 400)).toBe('apprend');
    expect(curveVerdict(run.eval, 7200)).toBe('coeur');
  });
});

describe('the data come from the logs and the real photo', () => {
  it('training: two runs and seven compared models', () => {
    expect(data.train.runs.map((r) => r.loss.length)).toEqual([72, 50]);
    expect(data.train.runs[0].eval).toHaveLength(18);
    expect(data.train.models).toHaveLength(7);
    expect(Math.min(...data.train.models.map((m) => m.loss))).toBe(0.2061);
  });
  it('the yellow hexagon is read as an orange circle on that photo, and the page says so', () => {
    const hexa = data.pieces.find((p) => p.truth === 'hexagone jaune');
    expect(hexa.seen).toBe('cercle orange');
    expect(page('c')).toMatch(/hexagone jaune[\s\S]{0,300}cercle orange/);
  });
});

describe('no old looping diagram, something to play with', () => {
  it.each([...'cdefghijklm'])('module %s', (k) => {
    expect(page(k)).not.toContain('data-diagram');
    expect(page(k)).toMatch(/data-lab="|<details/);
  });
  it('the filter player names every filter and its pictures exist', () => {
    const names = [...page('c').matchAll(/data-name="([^"]+)"/g)].map((m) => m[1]);
    expect(names.length).toBeGreaterThanOrEqual(9);
    for (const [, src] of page('c').matchAll(/src="\.\/(steps\/[^"]+)"/g)) expect(existsSync(`public/${src}`), src).toBe(true);
  });
  it('order: data, then training, then the gesture', () => {
    expect(page('d')).toContain('D · Le jeu de données');
    expect(page('e')).toContain('E · L’entraînement');
    expect(page('f')).toContain('F · De la position au geste');
  });
  it('texts of the technique pages are centred', () => expect(read('src/site/site.css')).toMatch(/\.vis \.wrap \{[^}]*text-align: center/));
});
