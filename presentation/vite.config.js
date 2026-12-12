import { resolve } from 'node:path';
import { defineConfig } from 'vite';

export default defineConfig({
  base: './',
  // The Romo/SO-101 tests parse GLB files and take ~1.5 s idle; the 5 s default can be crossed on a loaded machine.
  test: { testTimeout: 30000, hookTimeout: 30000 },
  build: {
    rollupOptions: {
      input: {
        index: resolve(import.meta.dirname, 'index.html'),
        projet: resolve(import.meta.dirname, 'projet.html'),
        technique: resolve(import.meta.dirname, 'technique.html'),
        equipe: resolve(import.meta.dirname, 'equipe.html'),
        'alimentation-3d': resolve(import.meta.dirname, 'alimentation-3d.html'),
        ...Object.fromEntries('abcdefghijklm'.split('').map((k) => [`technique-${k}`, resolve(import.meta.dirname, `technique-${k}.html`)])),
      },
    },
  },
});
