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
  it.each([...'cdefghijkl'])('module %s', (k) => {
    expect(page(k)).not.toContain('data-diagram');
    expect(page(k)).toMatch(/data-lab="|<details/);
  });
  it('the filter player names every filter and its pictures exist', () => {
    const names = [...page('c').matchAll(/data-name="([^"]+)"/g)].map((m) => m[1]);
    expect(names.length).toBeGreaterThanOrEqual(9);
    for (const [, src] of page('c').matchAll(/src="\.\/(steps\/[^"]+)"/g)) expect(existsSync(`public/${src}`), src).toBe(true);
  });
  it('order of the real work: choose the model before recording, train, test, Romo, then the triangle (12/12)', () => {
    expect(page('a')).toContain('01 · L’environnement');
    expect(page('l')).toContain('02 · Le choix du modèle et les enregistrements');
    expect(page('f')).toContain('03 · L’entraînement');
    expect(page('d')).toContain('10 · La communication avec Romo');
    expect(page('m')).toContain('12 · Le triangle');
    expect(page('k')).toContain('13 · Références');
    const l = page('l');
    expect(l.indexOf('1 · Choisir le modèle')).toBeLessThan(l.indexOf('2 · Enregistrer'));
  });
  it('pages 02 and 03 keep the repo figures, and do not show the funnel idea', () => {
    const lf = page('l') + page('f');
    for (const fig of ['326', '294', '32', '64', '63', '39', '1 h 49', '1 h 13', '51 352', 'ACT', 'figé', 'Tim', 'Runpod', 'weight_decay=0.01']) expect(lf, fig).toContain(fig);
    expect(lf).not.toMatch(/entonnoir/i);
  });
  it('page 12 shows the feeders as still drawings and says nothing is built', () => {
    const m = page('m');
    expect(m.match(/class="dg m-iso"/g)).toHaveLength(2);
    expect(m).not.toContain('data-lab');
    expect(m).toContain('Rien de tout cela n’est construit ni testé');
  });
  it('every pager and hub link points to an existing page', () => {
    for (const k of 'abcdefghijklm') for (const [, h] of page(k).matchAll(/href="\.\/(technique[^"#]*\.html)"/g)) expect(existsSync(h), `${k} -> ${h}`).toBe(true);
    for (const [, h] of read('technique.html').matchAll(/href="\.\/(technique-[^"#]*\.html)"/g)) expect(existsSync(h), h).toBe(true);
  });
  it('technique pages read like an article: a centred column, text aligned left', () => expect(read('src/site/site.css')).toMatch(/\.vis \.wrap \{[^}]*text-align: left/));
  it('pages 02 and 03 explain how to read their figures', () => expect(((page('l') + page('f')).match(/class="lire"/g) || []).length).toBeGreaterThanOrEqual(4));
});
