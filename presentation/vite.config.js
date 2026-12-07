import { resolve } from 'node:path';
import { defineConfig } from 'vite';

export default defineConfig({
  base: './',
  build: {
    rollupOptions: {
      input: {
        index: resolve(import.meta.dirname, 'index.html'),
        projet: resolve(import.meta.dirname, 'projet.html'),
        technique: resolve(import.meta.dirname, 'technique.html'),
        equipe: resolve(import.meta.dirname, 'equipe.html'),
        ...Object.fromEntries('abcdefghijklm'.split('').map((k) => [`technique-${k}`, resolve(import.meta.dirname, `technique-${k}.html`)])),
      },
    },
  },
});
