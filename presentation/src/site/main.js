const KEY = 'so101-theme';
const html = document.documentElement;
const read = () => { try { return localStorage.getItem(KEY); } catch { return null; } };
const theme = () => (html.dataset.theme === 'light' ? 'light' : 'dark');

html.dataset.theme = read() === 'light' ? 'light' : 'dark';           // black unless the visitor chose otherwise

const stageEls = [...document.querySelectorAll('[data-stage]')];
const stages = [];
if (stageEls.length) {                                                  // the team page has no scene: it never loads Three.js
  import('./player.js').then(({ mountStage }) => stageEls.forEach((el) => stages.push(mountStage(el, theme))));
}
const toggle = document.querySelector('[data-theme-toggle]');
const label = () => { if (toggle) { toggle.textContent = theme() === 'dark' ? 'Version claire' : 'Version noire'; toggle.setAttribute('aria-pressed', String(theme() === 'light')); } };
label();
toggle?.addEventListener('click', () => {
  html.dataset.theme = theme() === 'dark' ? 'light' : 'dark';
  try { localStorage.setItem(KEY, theme()); } catch { /* private mode: the choice just is not kept */ }
  stages.forEach((s) => s.setTheme(theme()));
  label();
});

const here = location.pathname.split('/').pop() || 'index.html';
document.querySelectorAll('.nav a').forEach((a) => { if (a.getAttribute('href').replace('./', '') === here) a.setAttribute('aria-current', 'page'); });
