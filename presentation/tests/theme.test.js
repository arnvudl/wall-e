import { describe, expect, it } from 'vitest';
import { THEMES, contrast, themeByName } from '../src/scene/theme.js';

describe('themes', () => {
  it.each(Object.keys(THEMES))('%s: text reads on the background (>= 4.5:1)', (name) => {
    expect(contrast(THEMES[name].text, THEMES[name].bg)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(THEMES[name].mute, THEMES[name].bg)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(THEMES[name].accent, THEMES[name].bg)).toBeGreaterThanOrEqual(3);
  });
  it('black is the default and themes are frozen', () => {
    expect(themeByName('nope')).toBe(THEMES.dark);
    expect(Object.isFrozen(THEMES.dark)).toBe(true);
  });
});
