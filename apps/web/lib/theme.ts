// The 8-theme pixel system has been retired in favor of the single
// earth-toned design system (.ds-root + design-system.css). The
// exports remain as a thin compat layer so /app/settings continues
// to render a one-item theme picker; switching is a no-op now.
export const THEMES = [
  { id: 'swarm', name: 'swarm', icon: '◆' },
] as const;

export type ThemeId = typeof THEMES[number]['id'];
export const DEFAULT_THEME: ThemeId = 'swarm';

export function applyTheme(_id: ThemeId) {
  // No-op: single theme. Kept for API compatibility.
}

export function getSavedTheme(): ThemeId {
  return DEFAULT_THEME;
}
