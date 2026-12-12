// Modules C to M must be understood by a reader who has only the site: a visual, plain intros, numbers that match the robot code.
import { describe, expect, it } from 'vitest';
import { existsSync, readFileSync } from 'node:fs';

const read = (f) => readFileSync(f, 'utf8');
const page = (k) => read(`technique-${k}.html`);
const text = (k) => page(k).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
const code = (f) => read(`../robot_control/${f}`);
const MODULES = [...'cdefghijklm'];

describe.each(MODULES)('module %s', (k) => {
  const html = page(k);
  const sections = [...html.matchAll(/<section class="block(?! sub)[\s\S]*?<\/section>/g)].map(([s]) => s);
  it('goes on after the summary with sections that each say in plain words what they show', () => {
    expect(sections.length).toBeGreaterThanOrEqual(2);
    for (const s of sections) expect(s).toMatch(/<h2[\s\S]*?<p class="(?:vis-intro|env-lead)">[^<]{40,}/);
  });
  it('shows something to look at or to play with', () => {
    expect(sections.join('')).toMatch(/class="(mod-|vis-big|vis-steps)/);
  });
  it('names only pictures that exist, each with a text alternative', () => {
    for (const [tag] of html.matchAll(/<img\b[^>]*>/g)) {
      expect(tag).toMatch(/alt="/);
      expect(existsSync(`public/${/src="\.\/([^"]+)"/.exec(tag)[1]}`), tag).toBe(true);
    }
  });
  it('is a slide, not speaker notes', () => expect(html).not.toMatch(/à l[’']oral/i));
});

describe('technical words come with their meaning', () => {
  it.each([
    ['c', /HSV[^.]{0,80}teinte/], ['c', /Fourier[^.]{0,160}(bosses|pointes)/], ['l', /polynôme[^.]{0,120}formule/],
    ['l', /flow matching[^.]{0,160}bruit/], ['g', /ramp_merge[^.]{0,160}/], ['d', /TCP[^.]{0,100}réseau/],
    ['j', /Wilson[^.]{0,160}(hasard|essais)/],
  ])('%s explains %s', (k, re) => expect(text(k)).toMatch(re));
});

describe('numbers match the robot code', () => {
  it('detection: hues and shape thresholds', () => {
    expect(code('target/conformity.py')).toContain('HUES = {"orange": 14.0, "jaune": 28.0, "vert": 82.0, "rouge": 0.0}');
    expect(text('c')).toMatch(/orange 14.*jaune 28.*vert 82.*rouge 0/);
  });
  it('grasp: the "held" rule', () => {
    expect(code('twin/grasps.py')).toContain('(5.0, 20.0), 10.0, 0.5');
    expect(code('target/trial.py')).toMatch(/HOLD_TICKS = 6\b/);
    expect(text('h')).toMatch(/entre 5 et 20/);
  });
  it('real time: a new packet is asked at 70 %', () => {
    expect(code('modes/async_inference.py')).toContain('QUEUE_THRESHOLD = 0.7');
    expect(text('g')).toContain('70 %');
  });
});

describe('the grasp curves are a real session', () => {
  const data = JSON.parse(read('src/site/modules-data.json'));
  it('one miss ends nearly closed, one hold stays open on the piece', () => {
    const [miss, held] = ['raté', 'tenu'].map((k) => data.tries.find((t) => t.kind === k));
    expect(miss.opening.at(-1)).toBeLessThan(3);
    expect(held.opening.at(-1)).toBeGreaterThan(5);
    expect(held.opening.at(-1)).toBeLessThan(20);
  });
  it('are drawn on the page', () => expect(page('h').match(/<polyline class="mod-open"/g)).toHaveLength(2));
});

describe('the hub', () => {
  it('describes each module with more than a first sentence', () => {
    const cards = [...read('technique.html').matchAll(/<p>([^<]*)<\/p>/g)].map((m) => m[1]);
    for (const c of cards) expect(c).not.toBe('Le programme sait où est la pièce.');
  });
});
