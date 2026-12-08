import { describe, it, expect } from 'vitest';
import { readFileSync, readdirSync, statSync, existsSync } from 'node:fs';
import { loadOrder, nearest, FILM } from '../src/site/film.js';

describe('the Blender film of the cell, played by the scroll', () => {
  const files = existsSync('public/cell/film') ? readdirSync('public/cell/film').filter((f) => f.endsWith('.webp')).sort() : [];
  it('is there, complete and light: 120 numbered pictures, 8 MB at most', () => {
    expect(files.length).toBe(FILM.frames);
    files.forEach((f, i) => expect(f).toBe(`f-${String(i).padStart(3, '0')}.webp`));
    const total = files.reduce((s, f) => s + statSync(`public/cell/film/${f}`).size, 0);
    expect(total).toBeLessThanOrEqual(8_000_000);
    expect(total).toBeGreaterThan(1_000_000);                                  // not empty pictures
    files.forEach((f) => expect(statSync(`public/cell/film/${f}`).size).toBeGreaterThan(5000));
  });
  it('pictures are 1920 x 810 (21:9)', () => {
    const b = readFileSync(`public/cell/film/${files[0]}`);
    expect(b.subarray(0, 4).toString()).toBe('RIFF'); expect(b.subarray(8, 12).toString()).toBe('WEBP');
    const chunk = b.subarray(12, 16).toString();
    const w = chunk === 'VP8 ' ? b.readUInt16LE(26) & 0x3fff : chunk === 'VP8L' ? (b.readUInt32LE(21) & 0x3fff) + 1 : (b.readUIntLE(24, 3) + 1);
    const h = chunk === 'VP8 ' ? b.readUInt16LE(28) & 0x3fff : chunk === 'VP8L' ? ((b.readUInt32LE(21) >> 14) & 0x3fff) + 1 : (b.readUIntLE(27, 3) + 1);
    expect([w, h]).toEqual([FILM.width, FILM.height]);
  });
  it('loads coarse to fine: first and last, then every 16th ... and each picture once', () => {
    const o = loadOrder(120);
    expect(o.slice(0, 2)).toEqual([0, 119]); expect(o.length).toBe(120); expect(new Set(o).size).toBe(120);
    expect(o.slice(2, 8)).toEqual([16, 32, 48, 64, 80, 96]);
  });
  it('always draws the closest picture already loaded, so nothing is blank', () => {
    const have = new Array(120).fill(null); have[0] = 1; have[40] = 1; have[119] = 1;
    expect(nearest(have, 0)).toBe(0); expect(nearest(have, 15)).toBe(0); expect(nearest(have, 25)).toBe(40); expect(nearest(have, 100)).toBe(119);
    expect(nearest(new Array(10).fill(null), 3)).toBe(-1);
  });
  it('the page keeps the still picture as the fallback and carries the Blender mention', () => {
    const html = readFileSync('index.html', 'utf8'); const src = readFileSync('src/site/film.js', 'utf8'); const css = readFileSync('src/site/site.css', 'utf8');
    expect(html).toMatch(/data-film[^>]*data-frames="120"/); expect(html).toContain('./cell/cellule-rendu.jpg');
    expect(src).toContain('Rendu Blender Cycles');
    expect(src).toContain('prefers-reduced-motion: reduce'); expect(src).toContain('saveData');       // the still picture stays: reduced motion, saving data, slow connection
    expect(src).toContain('FILM.ready');                                                              // slow loading: the still picture stays
    expect(src).toContain('ScrollTrigger'); expect(css).toContain('.film.film-live');
  });
});
