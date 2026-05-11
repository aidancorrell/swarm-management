/**
 * Tiny API client.
 *
 * Phase 0 surface area:
 *   - streamAgentRun(agentId, prompt) — POST /agents/{id}/run, yields chunks
 *   - listAgents() — GET /agents, returns the loaded roster
 */

export const API_URL =
  (typeof process !== "undefined" && process.env.NEXT_PUBLIC_API_URL) ||
  "http://localhost:8000";

export interface AgentSummary {
  id: string;
  name: string;
  description: string;
  cost_tier: "cheap" | "standard" | "premium" | "local";
  tags: string[];
  model: { preferred: string; provider: string | null };
}

export async function listAgents(): Promise<AgentSummary[]> {
  const res = await fetch(`${API_URL}/agents`, { cache: "no-store" });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

export async function* streamAgentRun(
  agentId: string,
  prompt: string,
  options: { signal?: AbortSignal; maxTokens?: number } = {},
): AsyncGenerator<string, void, void> {
  const res = await fetch(`${API_URL}/agents/${agentId}/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ prompt, max_tokens: options.maxTokens ?? 8192 }),
    signal: options.signal,
  });

  if (!res.ok || !res.body) {
    const detail = await res.text().catch(() => "");
    throw new Error(`API ${res.status}: ${detail || res.statusText}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      yield decoder.decode(value, { stream: true });
    }
    const tail = decoder.decode();
    if (tail) yield tail;
  } finally {
    reader.releaseLock();
  }
}
