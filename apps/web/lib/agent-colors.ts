/**
 * Helpers for per-agent color tokens.
 * Each agent gets a CSS variable `--agent-{id}` defined per theme in globals.css.
 * Unknown agents fall back to a muted indigo.
 */

export const FALLBACK_AGENT_COLOR = "#c8765a"; // clay (brand)

export function agentColor(id: string): string {
  return `var(--agent-${id}, ${FALLBACK_AGENT_COLOR})`;
}

export function agentColorMix(id: string, percent: number): string {
  return `color-mix(in srgb, var(--agent-${id}, ${FALLBACK_AGENT_COLOR}) ${percent}%, transparent)`;
}
