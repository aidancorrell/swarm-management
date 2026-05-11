/**
 * Tiny API client.
 *
 * Surface:
 *   - listAgents() — GET /agents
 *   - streamAgentRun(agentId, prompt) — POST /agents/{id}/run, yields chunks
 *   - validatePlan(rawDag) — POST /plans/validate, returns waves +
 *     unknown agent assignments (or throws on shape errors)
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

export interface TaskNode {
  id: string;
  title: string;
  description: string;
  agent_id: string;
  depends_on: string[];
  deliverables: string[];
  complexity: "small" | "medium" | "large";
}

export interface ValidatedPlan {
  tasks: TaskNode[];
  waves: string[][];
  unknown_agents: string[];
}

export class PlanValidationError extends Error {
  details: unknown;
  constructor(message: string, details: unknown) {
    super(message);
    this.details = details;
  }
}

export async function validatePlan(rawDag: unknown): Promise<ValidatedPlan> {
  const res = await fetch(`${API_URL}/plans/validate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(rawDag),
  });
  if (res.status === 422) {
    const detail = await res.json().catch(() => null);
    throw new PlanValidationError("Plan failed validation", detail);
  }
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
