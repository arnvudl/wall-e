// Le rouge signal #ef2b2d a été retiré du site (décision d'Arnaud du 08/12): il ne doit pas revenir dans src/.
import { describe, it, expect } from 'vitest';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';

const SRC = new URL('../src', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
const files = (d) => readdirSync(d).flatMap((n) => { const p = join(d, n); return statSync(p).isDirectory() ? files(p) : [p]; });
const RED = /ef2b2d|239\s*,\s*43\s*,\s*45|239\s+43\s+45/i;

describe('pas de rouge signal dans src/', () => {
  it('ni #ef2b2d ni 239,43,45', () => {
    const hits = files(SRC).filter((f) => /\.(js|css|html|json|svg)$/.test(f)).filter((f) => RED.test(readFileSync(f, 'utf8')));
    expect(hits).toEqual([]);
  });
});
