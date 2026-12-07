// "Notre histoire" as an S timeline: geometry, texts kept as they were, tokens, reduced motion.
import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { nodesFor, snakePath, lengthAtY, NODE_X } from '../src/site/story-path.js';
const read = (f) => readFileSync(new URL(`../${f}`, import.meta.url), 'utf8');

describe('S geometry', () => {
  const nodes = nodesFor(2400, [300, 800, 1300, 1800, 2300, 2800]);
  it('alternates left and right, and each node sits on the outer side of the middle', () => {
    nodes.forEach(([x], i) => expect(x).toBe(2400 * NODE_X[i % 2]));
    expect(nodes[0][0]).toBeLessThan(1200); expect(nodes[1][0]).toBeGreaterThan(1200);
    expect(NODE_X[1] - NODE_X[0]).toBeGreaterThan(0.35);                // the S crosses the middle of the screen: no empty centre
  });
  it('is one path, from the top to the last node, through every node', () => {
    const d = snakePath(nodes);
    expect(d.startsWith('M 744 0')).toBe(true); expect(d.endsWith('1656 2800')).toBe(true);               // ends on the last node, not further down
    expect((d.match(/ C /g) ?? []).length).toBe(5);
    for (const [x, y] of nodes) expect(d).toContain(`${x.toFixed(1).replace(/\.0$/, '')} ${y}`);
  });
  it('finds the length of path that reaches a given height (the line only goes down)', () => {
    const pointAt = (l) => ({ y: l / 2 });                              // a line that goes down by one unit for every two units of length
    expect(lengthAtY(pointAt, 2000, 300)).toBeCloseTo(600, 0);
  });
});

describe('S section of the home page', () => {
  const index = read('index.html'); const css = read('src/site/site.css'); const tokens = read('src/site/tokens.css'); const main = read('src/site/main.js'); const story = read('src/site/story.js');
  const titles = ['Un matériel modeste', 'Un premier modèle décevant', 'Un entraînement à régler', 'Des caméras qui bougent', 'Des pièces à 2 ou 3 mm près', 'Une pince lourde'];
  it('keeps the six steps and their texts, only redistributed', () => {
    const block = index.slice(index.indexOf('class="story"'), index.indexOf('id="decider"'));
    expect((block.match(/<article>/g) ?? []).length).toBe(6);
    titles.forEach((t) => expect(block).toContain(`<h3>${t}</h3>`));
    expect(block).toContain('Un tapis quadrillé, des marqueurs ArUco dans les angles et une caméra au-dessus.');
    expect(block).toContain('Notre idée : plonger davantage quand le bras s’éloigne de sa base.');
  });
  it('draws the line with ScrollTrigger, in the colour and thickness of the style variables', () => {
    expect(story).toContain('gsap/ScrollTrigger');
    expect(tokens).toMatch(/--route-color:\s*var\(--salmon\)/); expect(tokens).toMatch(/--route-width:\s*1\.5px/);
    expect(css).toMatch(/\.story svg \.route \{[^}]*stroke: var\(--route-color\)[^}]*stroke-width: var\(--route-width\)/);
  });
  it('with reduced motion the S is drawn whole and every step is shown', () => {
    expect(main).toMatch(/mountStory\(story, \{ reduced \}\)/);
    expect(story).toMatch(/if \(reduced\) \{ state\.len = total; render\(\);/);
    expect(story).toMatch(/seen = reduced \|\|/); expect(story).toMatch(/done = reduced \|\|/);
  });
  it('shows a step before the line reaches it and its answer when it arrives; alternates left and right', () => {
    expect(story).toMatch(/nodeLen\[i\] - innerHeight \* 0\.22/); expect(story).toMatch(/nodeLen\[i\] - 6/);
    expect(css).toMatch(/\.story\.live article:nth-of-type\(odd\) \{ grid-column: 1; \}/); expect(css).toMatch(/\.story\.live article:nth-of-type\(even\) \{ grid-column: 3; \}/);
  });
});
