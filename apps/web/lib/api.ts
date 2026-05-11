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

export interface PlanMeta {
  plan_id: string;
  validated_at: string;
  spec_hash: string | null;
  planner_model: string | null;
}

export interface Plan {
  dag: { tasks: TaskNode[] };
  meta: PlanMeta;
}

export interface ValidatedPlanResponse {
  plan: Plan;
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

export async function validatePlan(
  dag: unknown,
  options: { spec?: string; plannerModel?: string } = {},
): Promise<ValidatedPlanResponse> {
  const res = await fetch(`${API_URL}/plans/validate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      dag,
      spec: options.spec ?? null,
      planner_model: options.plannerModel ?? null,
    }),
  });
  if (res.status === 422) {
    const detail = await res.json().catch(() => null);
    throw new PlanValidationError("Plan failed validation", detail);
  }
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

export type TaskStatus =
  | "pending"
  | "running"
  | "completed"
  | "failed"
  | "skipped";

export type JobStatus =
  | "pending"
  | "running"
  | "completed"
  | "failed"
  | "cancelled";

export interface ToolCallRecord {
  name: string;
  input: Record<string, unknown>;
  output: string;
  error: string | null;
  duration_ms: number;
}

export interface TaskRun {
  task_id: string;
  agent_id: string;
  status: TaskStatus;
  started_at: string | null;
  finished_at: string | null;
  output: string;
  error: string | null;
  iterations: number;
  tool_calls: ToolCallRecord[];
}

export interface JobRun {
  job_id: string;
  plan_id: string;
  status: JobStatus;
  started_at: string;
  finished_at: string | null;
  tasks: Record<string, TaskRun>;
  workspace: string | null;
  error: string | null;
}

export async function runJob(plan: Plan, spec: string): Promise<JobRun> {
  const res = await fetch(`${API_URL}/jobs/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ plan, spec }),
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => "");
    throw new Error(`API ${res.status}: ${detail || res.statusText}`);
  }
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
