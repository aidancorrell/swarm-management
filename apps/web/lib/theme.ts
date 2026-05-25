export const THEMES = [
  { id: 'arcade',   name: 'Arcade',      icon: '🕹' },
  { id: 'studio',   name: 'Studio',      icon: '◯' },
  { id: 'washi',    name: 'Washi',       icon: '🎋' },
  { id: 'terminal', name: 'Terminal',    icon: '💻' },
  { id: 'tokyo',    name: 'Tokyo Drift', icon: '🌃' },
  { id: 'winter',   name: 'Winter',      icon: '❄' },
  { id: 'beach',    name: 'Beach',       icon: '🏖' },
  { id: 'forest',   name: 'Forest',      icon: '🌲' },
] as const;

export type ThemeId = typeof THEMES[number]['id'];
export const DEFAULT_THEME: ThemeId = 'arcade';

export function applyTheme(id: ThemeId) {
  document.documentElement.dataset.theme = id;
  localStorage.setItem('swarm_theme', id);
}

export function getSavedTheme(): ThemeId {
  if (typeof window === 'undefined') return DEFAULT_THEME;
  return (localStorage.getItem('swarm_theme') as ThemeId) ?? DEFAULT_THEME;
}
