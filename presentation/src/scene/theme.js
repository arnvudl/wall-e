// Black only, same as the robot interface.
const freeze = (o) => Object.freeze(o);

export const THEMES = freeze({
  dark: freeze({ name: 'dark', bg: '#07080a', floor: '#101216', grid: '#1f2329', belt: '#232830', beltStripe: '#3a414c', rail: '#3a4049',
    arm: '#ecebe7', armDark: '#26282c', romo: '#f2a41c', romoDark: '#c9ccd2', jaw: '#ef2b2d', accent: '#ef2b2d', eye: '#ff5a4d',
    bin: '#23272e', cell: '#2b3038', text: '#f2f2ee', mute: '#9a9a94' }),
});

export const themeByName = (name) => THEMES[name] ?? THEMES.dark;

const channel = (v) => { const c = v / 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
export function luminance(hex) {
  const n = parseInt(hex.slice(1), 16);
  return 0.2126 * channel((n >> 16) & 255) + 0.7152 * channel((n >> 8) & 255) + 0.0722 * channel(n & 255);
}
export function contrast(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}
