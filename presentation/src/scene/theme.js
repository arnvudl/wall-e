// Two colour sets. Black is the default (same as the robot interface); light is the variant for slides.
const freeze = (o) => Object.freeze(o);

export const THEMES = freeze({
  dark: freeze({ name: 'dark', bg: '#07080a', floor: '#101216', grid: '#1f2329', belt: '#232830', beltStripe: '#3a414c', rail: '#3a4049',
    arm: '#d9dde3', armDark: '#8d949e', romo: '#f3f4f6', romoDark: '#9aa1ab', jaw: '#ff6a1a', accent: '#ff6a1a', eye: '#6fd3ff',
    bin: '#23272e', cell: '#2b3038', text: '#f2f2ee', mute: '#9a9a94' }),
  light: freeze({ name: 'light', bg: '#f4f2ed', floor: '#e6e3dc', grid: '#cfcbc2', belt: '#bdb8ad', beltStripe: '#a8a396', rail: '#8c877b',
    arm: '#2b2f36', armDark: '#4b515b', romo: '#6b727d', romoDark: '#4b515b', jaw: '#e0500a', accent: '#d9480f', eye: '#0b7bb5',
    bin: '#cbc6ba', cell: '#d8d3c8', text: '#14161a', mute: '#555650' }),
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
