// Studio is the default: clean editorial aesthetic that reads as
// professional to enterprise visitors. Arcade and friends stay as
// opt-in skins users can switch to from the settings panel.
export const THEMES = [
  { id: 'studio',   name: 'Studio',      icon: '◯' },
  { id: 'arcade',   name: 'Arcade',      icon: '🕹' },
  { id: 'washi',    name: 'Washi',       icon: '🎋' },
  { id: 'terminal', name: 'Terminal',    icon: '💻' },
  { id: 'tokyo',    name: 'Tokyo Drift', icon: '🌃' },
  { id: 'winter',   name: 'Winter',      icon: '❄' },
  { id: 'beach',    name: 'Beach',       icon: '🏖' },
  { id: 'forest',   name: 'Forest',      icon: '🌲' },
] as const;

export type ThemeId = typeof THEMES[number]['id'];
export const DEFAULT_THEME: ThemeId = 'studio';

export function applyTheme(id: ThemeId) {
  document.documentElement.dataset.theme = id;
  localStorage.setItem('swarm_theme', id);
}

export function getSavedTheme(): ThemeId {
  if (typeof window === 'undefined') return DEFAULT_THEME;
  return (localStorage.getItem('swarm_theme') as ThemeId) ?? DEFAULT_THEME;
}
