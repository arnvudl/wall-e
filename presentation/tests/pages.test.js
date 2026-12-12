import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

const modules = [...'alfbchigedjmk'].map((k) => `technique-${k}.html`);      // one page per module, in the order of the real work (12/12)
const core = ['index.html', 'projet.html', 'technique.html', 'equipe.html'];
const pages = [...core, ...modules];
const read = (f) => readFileSync(f, 'utf8');
const technique = () => ['technique.html', ...modules].map(read).join(' ');

describe('the three pages', () => {
  it.each(pages)('%s has a language, a title, a description, one h1 and a skip link', (f) => {
    const html = read(f);
    expect(html).toMatch(/<html lang="fr"/);
    expect(html).toMatch(/<title>[^<]{10,}<\/title>/);
    expect(html).toMatch(/<meta name="description" content="[^"]{40,}"/);
    expect((html.match(/<h1[ >]/g) ?? []).length).toBe(1);
    expect(html).toContain('class="skip"');
    expect(html).toContain('id="contenu"');
  });

  it.each(pages)('%s links the other two pages', (f) => {
    const html = read(f);
    for (const p of core) expect(html).toContain(`href="./${p}"`);
  });

  it('every in-page anchor has a target', () => {
    for (const f of pages) {
      const html = read(f);
      for (const [, id] of html.matchAll(/href="#([^"]+)"/g)) expect(html, `${f} #${id}`).toContain(`id="${id}"`);
    }
  });

  it('loads no external script, font or stylesheet (works offline)', () => {
    for (const f of pages) expect(/<(script|link)[^>]+(src|href)="https?:/.test(read(f)), f).toBe(false);
  });

  it('external links open safely; the team page links the two people and their sites', () => {
    const links = (f) => [...read(f).matchAll(/<a [^>]*href="(https?:[^"]+)"[^>]*>/g)];
    expect(links('equipe.html').map((m) => m[1]).sort()).toEqual([
      'https://techbusiness.be/', 'https://www.linkedin.com/in/arnaudleroyit/', 'https://www.linkedin.com/in/tdelhez/', 'https://www.onyl.be/',
    ]);
    for (const f of pages) for (const [tag] of links(f)) expect(tag, f).toMatch(/target="_blank" rel="noopener noreferrer"/);
    for (const f of ['index.html', 'projet.html']) expect(links(f).length, f).toBe(0);
  });

  it('the team page presents two students, not a company', () => {
    const html = read('equipe.html');
    expect(html).toContain('Étudiant en IA');
    expect(/SRL|studio web|Digital Studio|société|entreprise/i.test(html)).toBe(false);
  });

  it('the project page offers a way to the technical page', () => {
    expect(read('projet.html')).toContain('href="./technique.html"');
    expect(read('projet.html')).toContain('Plus en détail');
  });

  it('the technical page covers the whole chain from the environment to Romo, with sources', () => {
    const html = technique();
    for (const word of ['environnement', 'sténopé', 'backproject_to_plane', 'Fourier', 'formes_v2', 'flow matching', '442 ms', 'ramp_merge', 'ZONE_OK', 'point rouge', 'ArUco', 'arxiv.org/abs/2506.01844']) {
      expect(html.toLowerCase(), word).toContain(word.toLowerCase());
    }
    expect(html).toContain('Aucun taux de réussite n’est encore mesuré');
  });

  it('the project page shows the Blender render of the cell, not the old low-poly scene', () => {
    const html = read('projet.html');
    expect(html).toMatch(/<img class="render" src="\.\/parcours\/s6\.webp"[^>]+alt="[^"]{40,}"/);
    expect(html).not.toContain('data-stage');
    expect(html).not.toContain('<canvas');
  });

  it('the technique hub offers the thirteen modules as a grid, each a page of its own with a way to the neighbours', () => {
    const hub = read('technique.html');
    for (const m of modules) expect(hub).toContain(`href="./${m}"`);
    expect(hub).not.toContain('data-replay');
    modules.forEach((m, i) => {
      const html = read(m);
      expect(html, m).toContain('href="./technique.html"');
      if (i < modules.length - 1) expect(html, m).toContain(`href="./${modules[i + 1]}"`);
      if (i > 0) expect(html, m).toContain(`href="./${modules[i - 1]}"`);
    });
  });

  it('the project page and the pages of the technique keep no sticky summary bar', () => {
    expect(readFileSync('src/site/site.css', 'utf8')).not.toMatch(/\.toc\s*\{[^}]*sticky/);
  });

  it('claims no success rate (the project has not measured one)', () => {
    for (const f of ['index.html', 'projet.html', 'equipe.html']) expect(/\b\d+\s?%/.test(read(f)), f).toBe(false);
    expect(/taux de réussite (de|est de|atteint)\s*\d/i.test(technique())).toBe(false);
  });

  it('shows the real state: prototype, nothing measured on the arm', () => {
    expect(read('projet.html')).toContain('Aucun taux de réussite n’est encore mesuré');
    expect(read('index.html')).toContain('Aucun taux de réussite n’est encore mesuré');
    expect(read('index.html')).not.toContain('Démonstrateur · nous le réglons');
    expect(read('index.html')).not.toContain('Dessin : La Création');
  });
});

describe('animated diagrams', () => {
  it.each(pages)('%s: every diagram loop lasts at most 6 s', (f) => {
    const html = read(f);
    for (const [tag] of html.matchAll(/<[a-z]+[^>]*\bdata-at="[^"]*"[^>]*>/g)) {
      const at = Number(/data-at="([\d.]+)"/.exec(tag)[1]);
      const dur = Number(/data-dur="([\d.]+)"/.exec(tag)?.[1] ?? 0.5);
      expect(at + dur, tag).toBeLessThanOrEqual(6);
    }
  });
});
