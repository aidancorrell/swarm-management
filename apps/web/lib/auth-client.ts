/**
 * Client-side helpers for fetching + caching the swarm API token and
 * tracking the active workspace.
 *
 * The token is minted server-side by /api/auth/swarm-token from the
 * Auth.js session. It's short-lived (1h) and re-fetched as needed.
 *
 * In solo mode (backend AUTH_SECRET unset), the token is unnecessary —
 * the API accepts unauthenticated requests. The helpers below silently
 * return null in that case and the API client falls through cleanly.
 */

let cached: { token: string; expiresAt: number } | null = null;

const WORKSPACE_ID_KEY = "swarm_workspace_id";

export async function getSwarmApiToken(): Promise<string | null> {
  if (typeof window === "undefined") return null;
  if (cached && cached.expiresAt > Date.now() + 30_000) return cached.token;

  try {
    const res = await fetch("/api/auth/swarm-token");
    if (res.status === 401) {
      cached = null;
      return null;
    }
    if (!res.ok) return null;
    const body = (await res.json()) as { token: string; expires_in: number };
    cached = {
      token: body.token,
      expiresAt: Date.now() + body.expires_in * 1000,
    };
    return body.token;
  } catch {
    return null;
  }
}

export function clearSwarmApiToken(): void {
  cached = null;
}

export function getActiveWorkspaceId(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(WORKSPACE_ID_KEY);
}

export function setActiveWorkspaceId(id: string): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(WORKSPACE_ID_KEY, id);
}

export function clearActiveWorkspaceId(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem(WORKSPACE_ID_KEY);
}
