/**
 * API client for the swarm backend.
 *
 * Phase 1 B2 adds:
 *   - startJob() / streamJobEvents()  — async job start + SSE progress
 *   - getJob()                        — poll current job state
 *   - downloadJobUrl()                — URL for zip download
 *
 * The legacy runJob() (blocking) is kept for reference but the UI now uses
 * the async path.
 */

import { getActiveWorkspaceId, getSwarmApiToken } from "./auth-client";

export const API_URL =
  (typeof process !== "undefined" && process.env.NEXT_PUBLIC_API_URL) ||
  "http://localhost:8000";

/**
 * Build request headers for an API call.
 *
 * Auth order (first match wins):
 *  1. JWT minted from the Auth.js session via /api/auth/swarm-token
 *     (multi-tenant mode — when AUTH_SECRET is set on the backend).
 *  2. localStorage `swarm_api_key` (legacy single-key path, kept for
 *     self-host / CI usage).
 *  3. No auth header — solo mode, backend accepts anyway.
 *
 * Async because token-minting may need a network round-trip on first
 * call after sign-in. Every call site is awaited.
 */
async function apiHeaders(extra?: Record<string, string>): Promise<Record<string, string>> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...extra,
  };

  const jwt = await getSwarmApiToken();
  if (jwt) {
    headers["Authorization"] = `Bearer ${jwt}`;
  } else if (typeof window !== "undefined") {
    const legacyKey = localStorage.getItem("swarm_api_key");
    if (legacyKey) headers["X-API-Key"] = legacyKey;
  }

  const wsId = getActiveWorkspaceId();
  if (wsId) headers["X-Workspace-Id"] = wsId;

  return headers;
}

// ---------------------------------------------------------------------------
// Agents
// ---------------------------------------------------------------------------

export interface AgentSummary {
  id: string;
  name: string;
  description: string;
  cost_tier: "cheap" | "standard" | "premium" | "local";
  tags: string[];
  model: { preferred: string; provider: string | null };
}

export async function listAgents(): Promise<AgentSummary[]> {
  const res = await fetch(`${API_URL}/agents`, { cache: "no-store", headers: await apiHeaders() });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

/** Full agent definition as returned by GET /agents (detailed shape). */
export interface AgentAbilities {
  languages?: Record<string, number>;
  domains?: Record<string, number>;
  task_types?: Record<string, number>;
  [k: string]: Record<string, number> | undefined;
}

export interface AgentInfo {
  id: string;
  name: string;
  description: string;
  cost_tier: "cheap" | "standard" | "premium" | "local";
  tags: string[];
  model: { preferred: string; provider: string | null; fallback: string[] };
  abilities: AgentAbilities;
  version: string;
}

export async function fetchAgents(): Promise<AgentInfo[]> {
  const res = await fetch(`${API_URL}/agents`, { cache: "no-store", headers: await apiHeaders() });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

// ---------------------------------------------------------------------------
// Plans
// ---------------------------------------------------------------------------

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
    headers: await apiHeaders(),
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

// ---------------------------------------------------------------------------
// Jobs — shared types
// ---------------------------------------------------------------------------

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
  current_action: string | null;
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
  pr_url: string | null;
}

// ---------------------------------------------------------------------------
// Jobs — async (Phase 1 B2)
// ---------------------------------------------------------------------------

export interface StartJobOptions {
  repoId?: string;
  openPr?: boolean;
  prTitle?: string;
  /** Absolute path the orchestrator should write into. When set,
   *  takes precedence over JOBS_DIR/<job_id>. Greenfield self-host
   *  users typically set this to where they want the project to land. */
  targetDir?: string;
  agentProviderOverrides?: Record<string, string>;
  agentModelOverrides?: Record<string, string>;
}

export async function startJob(
  plan: Plan,
  spec: string,
  options: StartJobOptions = {},
): Promise<{ job_id: string; plan_id: string }> {
  const res = await fetch(`${API_URL}/jobs`, {
    method: "POST",
    headers: await apiHeaders(),
    body: JSON.stringify({
      plan,
      spec,
      agent_provider_overrides: options.agentProviderOverrides ?? {},
      agent_model_overrides: options.agentModelOverrides ?? {},
      repo_id: options.repoId ?? null,
      open_pr: options.openPr ?? false,
      pr_title: options.prTitle ?? null,
      target_dir: options.targetDir ?? null,
    }),
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => "");
    throw new Error(`API ${res.status}: ${detail || res.statusText}`);
  }
  return res.json();
}

export async function getJob(jobId: string): Promise<JobRun> {
  const res = await fetch(`${API_URL}/jobs/${jobId}`, { headers: await apiHeaders() });
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}

export async function* streamJobEvents(
  jobId: string,
  options: { signal?: AbortSignal } = {},
): AsyncGenerator<JobRun, void, void> {
  const res = await fetch(`${API_URL}/jobs/${jobId}/events`, {
    headers: await apiHeaders({ Accept: "text/event-stream" }),
    signal: options.signal,
  });
  if (!res.ok || !res.body) {
    throw new Error(`API ${res.status}: ${await res.text().catch(() => "")}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      // SSE events are separated by double newlines.
      const parts = buffer.split("\n\n");
      buffer = parts.pop() ?? "";
      for (const part of parts) {
        for (const line of part.split("\n")) {
          if (line.startsWith("data: ")) {
            const raw = line.slice(6).trim();
            if (raw) yield JSON.parse(raw) as JobRun;
          }
        }
      }
    }
    // Flush remaining buffer.
    const tail = decoder.decode();
    if (tail) buffer += tail;
    for (const line of buffer.split("\n")) {
      if (line.startsWith("data: ")) {
        const raw = line.slice(6).trim();
        if (raw) yield JSON.parse(raw) as JobRun;
      }
    }
  } finally {
    reader.releaseLock();
  }
}

export function downloadJobUrl(jobId: string): string {
  return `${API_URL}/jobs/${jobId}/download`;
}

export async function getJobSpec(jobId: string): Promise<string | null> {
  const res = await fetch(`${API_URL}/jobs/${jobId}/spec`, {
    headers: await apiHeaders(),
  });
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.text();
}

export async function getJobPlan(jobId: string): Promise<Plan | null> {
  const res = await fetch(`${API_URL}/jobs/${jobId}/plan`, {
    headers: await apiHeaders(),
  });
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}

// ---------------------------------------------------------------------------
// Task retry
// ---------------------------------------------------------------------------

export interface RetryTaskOptions {
  newAgentId?: string;
  includeError?: boolean;
  providerOverride?: string;
  modelOverride?: string;
}

export async function retryTask(
  jobId: string,
  taskId: string,
  opts: RetryTaskOptions = {},
): Promise<{ job_id: string; task_id: string }> {
  const res = await fetch(`${API_URL}/jobs/${jobId}/tasks/${taskId}/retry`, {
    method: "POST",
    headers: await apiHeaders(),
    body: JSON.stringify({
      new_agent_id: opts.newAgentId ?? null,
      include_error: opts.includeError ?? true,
      provider_override: opts.providerOverride ?? null,
      model_override: opts.modelOverride ?? null,
    }),
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => "");
    throw new Error(`API ${res.status}: ${detail || res.statusText}`);
  }
  return res.json();
}

export async function listJobs(): Promise<JobRun[]> {
  const res = await fetch(`${API_URL}/jobs`, { cache: "no-store", headers: await apiHeaders() });
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}

// ---------------------------------------------------------------------------
// Repos (Phase 3)
// ---------------------------------------------------------------------------

export interface RepoInfo {
  id: string;
  name: string;
  path: string;
  url: string | null;
  status: "pending" | "ingesting" | "ready" | "failed";
  error: string | null;
  symbol_count: number;
  chunk_count: number;
  created_at: string;
  updated_at: string;
}

export async function listRepos(): Promise<RepoInfo[]> {
  const res = await fetch(`${API_URL}/repos`, { cache: "no-store", headers: await apiHeaders() });
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}

export async function ingestRepo(
  path: string,
  options: { embed?: boolean } = {},
): Promise<RepoInfo> {
  const res = await fetch(`${API_URL}/repos`, {
    method: "POST",
    headers: await apiHeaders(),
    body: JSON.stringify({ path, embed: options.embed ?? false }),
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

export async function embedRepo(repoId: string): Promise<{ embedded: number }> {
  const res = await fetch(`${API_URL}/repos/${repoId}/embed`, {
    method: "POST",
    headers: await apiHeaders(),
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

// ---------------------------------------------------------------------------
// Cost estimation (Phase 2 P2.D)
// ---------------------------------------------------------------------------

export interface TaskEstimate {
  task_id: string;
  agent_id: string;
  model: string;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
}

export interface CostEstimate {
  tasks: TaskEstimate[];
  total_input_tokens: number;
  total_output_tokens: number;
  total_cost_usd: number;
  currency: string;
  note: string;
}

export async function estimateCost(
  plan: Plan,
  maxTokensPerTask = 8192,
): Promise<CostEstimate> {
  const res = await fetch(`${API_URL}/estimate`, {
    method: "POST",
    headers: await apiHeaders(),
    body: JSON.stringify({ plan, max_tokens_per_task: maxTokensPerTask }),
  });
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}

// ---------------------------------------------------------------------------
// Community Registry (Phase 4 P4.B / P4.D)
// ---------------------------------------------------------------------------

export interface RegistryAgent {
  id: string;
  name: string;
  description: string;
  version: string;
  author: string;
  tags: string[];
  cost_tier: string;
  yaml_url?: string;
  prompt_urls?: Record<string, string>;
}

export interface RegistryIndex {
  version: string;
  agents: RegistryAgent[];
}

export async function fetchRegistry(): Promise<RegistryIndex> {
  const res = await fetch(`${API_URL}/registry`, { cache: "no-store", headers: await apiHeaders() });
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}

export async function installAgent(agentId: string): Promise<AgentInfo> {
  const res = await fetch(`${API_URL}/registry/install`, {
    method: "POST",
    headers: await apiHeaders(),
    body: JSON.stringify({ agent_id: agentId }),
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

// ---------------------------------------------------------------------------
// Jobs — legacy synchronous endpoint (kept for reference)
// ---------------------------------------------------------------------------

export async function runJob(plan: Plan, spec: string): Promise<JobRun> {
  const res = await fetch(`${API_URL}/jobs/run`, {
    method: "POST",
    headers: await apiHeaders(),
    body: JSON.stringify({ plan, spec }),
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => "");
    throw new Error(`API ${res.status}: ${detail || res.statusText}`);
  }
  return res.json();
}

// ---------------------------------------------------------------------------
// Identity + workspaces (Phase A1)
// ---------------------------------------------------------------------------

export interface MeResponse {
  user_id: string;
  github_login: string | null;
  name: string | null;
  email: string | null;
  avatar_url: string | null;
  active_workspace_id: string;
  active_org_id: string;
  role: string;
  is_solo: boolean;
}

export interface WorkspaceInfo {
  id: string;
  org_id: string;
  name: string;
  role: string;
  created_at: string;
}

export async function fetchMe(): Promise<MeResponse | null> {
  const res = await fetch(`${API_URL}/me`, {
    cache: "no-store",
    headers: await apiHeaders(),
  });
  if (res.status === 401) return null;
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}

export async function fetchWorkspaces(): Promise<WorkspaceInfo[]> {
  const res = await fetch(`${API_URL}/workspaces`, {
    cache: "no-store",
    headers: await apiHeaders(),
  });
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}

// ---------------------------------------------------------------------------
// Secrets (Phase A3) — write-only API surface
// ---------------------------------------------------------------------------

export async function listSecretNames(): Promise<string[]> {
  const res = await fetch(`${API_URL}/secrets`, {
    cache: "no-store",
    headers: await apiHeaders(),
  });
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}

export async function putSecret(name: string, value: string): Promise<void> {
  const res = await fetch(`${API_URL}/secrets`, {
    method: "POST",
    headers: await apiHeaders(),
    body: JSON.stringify({ name, value }),
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
}

export async function deleteSecret(name: string): Promise<void> {
  const res = await fetch(`${API_URL}/secrets/${encodeURIComponent(name)}`, {
    method: "DELETE",
    headers: await apiHeaders(),
  });
  if (!res.ok) throw new Error(`API ${res.status}`);
}

// ---------------------------------------------------------------------------
// Agent streaming (architecture → spec, plan)
// ---------------------------------------------------------------------------

export async function* streamAgentRun(
  agentId: string,
  prompt: string,
  options: { signal?: AbortSignal; maxTokens?: number } = {},
): AsyncGenerator<string, void, void> {
  const res = await fetch(`${API_URL}/agents/${agentId}/run`, {
    method: "POST",
    headers: await apiHeaders(),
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
