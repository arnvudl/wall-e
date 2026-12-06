import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';

const walk = (dir) => readdirSync(dir).flatMap((f) => (statSync(join(dir, f)).isDirectory() ? walk(join(dir, f)) : [join(dir, f)]));
const strip = (s) => s.replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|[^:])\/\/.*$/gm, '$1');
const scene = walk('src/scene').map((f) => [f, strip(readFileSync(f, 'utf8'))]);

describe('scene hygiene (Remotion renders frames in parallel and out of order)', () => {
  it.each(['Math.random', 'Date.now', 'performance.now', 'new Date', 'THREE.Clock', 'AnimationMixer', 'requestAnimationFrame', 'setTimeout', 'setInterval'])(
    'src/scene never uses %s', (word) => {
      for (const [file, code] of scene) expect(code.includes(word), `${file} uses ${word}`).toBe(false);
    },
  );
  it('the scene makes no network request and loads nothing external', () => {
    for (const [file, code] of scene) {
      expect(/\bfetch\s*\(|XMLHttpRequest|WebSocket|https?:\/\//.test(code), file).toBe(false);
    }
  });
  it('the pure maths files do not even import Three.js', () => {
    for (const [file, code] of scene.filter(([f]) => /(state|kinematics|timeline|theme)\.js$/.test(f))) expect(code.includes("from 'three'"), file).toBe(false);
  });
});
