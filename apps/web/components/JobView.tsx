"use client";

import { cn } from "@/lib/utils";
import { downloadJobUrl } from "@/lib/api";
import type { AgentInfo, JobRun, TaskRun, TaskStatus } from "@/lib/api";
import { SpiderGraph, flattenAbilities } from "./SpiderGraph";

const STATUS_COLOR: Record<TaskStatus, string> = {
  pending: "bg-slate-100 text-slate-600",
  running: "bg-blue-100 text-blue-700",
  completed: "bg-emerald-100 text-emerald-800",
  failed: "bg-rose-100 text-rose-800",
  skipped: "bg-amber-100 text-amber-800",
};

// Per-agent hues for the spidergraph so each card is visually distinct.
const AGENT_COLORS: Record<string, string> = {
  scaffolder: "#0ea5e9",
  "backend-coder": "#6366f1",
  "frontend-coder": "#ec4899",
  tester: "#10b981",
  reviewer: "#f59e0b",
  architect: "#8b5cf6",
  planner: "#64748b",
};

/**
 * Ability data for built-in agents — used for the spidergraph overlay.
 * Kept here (not fetched) to avoid an extra API round-trip during job view.
 * Update when agent YAMLs change.
 */
const AGENT_ABILITIES: Record<string, Record<string, number>> = {
  scaffolder: {
    python: 80,
    typescript: 80,
    go: 70,
    rust: 70,
    build_config: 90,
    api_design: 60,
    scaffolding: 95,
    implementation: 30,
  },
  "backend-coder": {
    python: 95,
    typescript: 75,
    api_design: 90,
    database: 85,
    auth: 80,
    security: 65,
    implementation: 95,
    debugging: 70,
  },
  "frontend-coder": {
    typescript: 95,
    ui: 95,
    implementation: 90,
    testing: 55,
    python: 20,
    auth: 40,
    debugging: 65,
    build_config: 50,
  },
  tester: {
    python: 90,
    typescript: 80,
    testing: 95,
    debugging: 75,
    database: 55,
    api_design: 50,
    security: 50,
    build_config: 60,
  },
  reviewer: {
    python: 90,
    typescript: 85,
    security: 85,
    auth: 75,
    api_design: 80,
    database: 70,
    debugging: 80,
    documentation: 80,
  },
};

export function JobView({
  job,
  running,
  error,
  agents = [],
}: {
  job: JobRun | null;
  running: boolean;
  error: string | null;
  agents?: AgentInfo[];
}) {
  if (running && !job) {
    return (
      <section className="rounded-md border border-slate-200 bg-white p-4">
        <div className="flex items-center gap-2">
          <span className="inline-block h-3 w-3 animate-pulse rounded-full bg-blue-400" />
          <span className="text-sm font-medium text-slate-700">
            Starting job…
          </span>
        </div>
      </section>
    );
  }

  if (error && !job) {
    return (
      <div className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-700">
        {error}
      </div>
    );
  }

  if (!job) return null;

  // Build a lookup from agentId → AgentInfo for live ability data.
  const agentInfoById = new Map<string, AgentInfo>(agents.map((a) => [a.id, a]));

  const taskList: TaskRun[] = Object.values(job.tasks);
  const deployedAgentIds = [...new Set(taskList.map((t) => t.agent_id))];

  const completedCount = taskList.filter((t) => t.status === "completed").length;
  const total = taskList.length;

  return (
    <section className="space-y-5">
      {/* Header */}
      <header className="flex items-start justify-between gap-4">
        <div className="space-y-0.5">
          <h2 className="text-sm font-medium text-slate-700">
            Job{" "}
            <span
              className={cn(
                "rounded-full px-2 py-0.5 text-xs font-medium",
                job.status === "completed"
                  ? "bg-emerald-100 text-emerald-800"
                  : job.status === "failed"
                    ? "bg-rose-100 text-rose-800"
                    : "bg-blue-100 text-blue-700",
              )}
            >
              {job.status}
            </span>
          </h2>
          <p className="text-xs text-slate-400">
            <code>{job.job_id}</code>
            {job.workspace && (
              <>
                {" "}
                · workspace <code className="break-all">{job.workspace}</code>
              </>
            )}
          </p>
          {/* Progress bar */}
          {total > 0 && (
            <div className="mt-1 h-1.5 w-48 overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full rounded-full bg-emerald-400 transition-all duration-500"
                style={{ width: `${(completedCount / total) * 100}%` }}
              />
            </div>
          )}
        </div>

        {/* Download button — only when done */}
        {job.status === "completed" && job.job_id && (
          <a
            href={downloadJobUrl(job.job_id)}
            download
            className="shrink-0 rounded-md border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            ↓ Download zip
          </a>
        )}
      </header>

      {/* Spidergraph row — agents deployed in this job */}
      {deployedAgentIds.length > 0 && (
        <div>
          <h3 className="mb-2 text-xs font-medium uppercase tracking-wide text-slate-400">
            Deployed agents
          </h3>
          <div className="flex flex-wrap gap-4">
            {deployedAgentIds.map((agentId) => {
              // Prefer live agent data from the API; fall back to hardcoded.
              const liveAgent = agentInfoById.get(agentId);
              const abilities = liveAgent
                ? flattenAbilities(liveAgent.abilities)
                : AGENT_ABILITIES[agentId];
              if (!abilities || Object.keys(abilities).length < 3) return null;
              const color = AGENT_COLORS[agentId] ?? "#6366f1";
              const agentTasks = taskList.filter((t) => t.agent_id === agentId);
              const anyRunning = agentTasks.some((t) => t.status === "running");
              const modelName = liveAgent?.model.preferred ?? null;
              return (
                <div
                  key={agentId}
                  className={cn(
                    "rounded-lg border border-slate-100 bg-white p-3 text-center",
                    anyRunning && "ring-2 ring-blue-300",
                  )}
                >
                  <SpiderGraph
                    abilities={abilities}
                    size={140}
                    color={color}
                  />
                  <p className="mt-1 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                    {agentId}
                  </p>
                  {modelName && (
                    <p className="text-[9px] text-slate-400">{modelName}</p>
                  )}
                  <p className="text-[10px] text-slate-400">
                    {agentTasks.filter((t) => t.status === "completed").length}/
                    {agentTasks.length} task
                    {agentTasks.length !== 1 ? "s" : ""}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Task list */}
      <div>
        <h3 className="mb-2 text-xs font-medium uppercase tracking-wide text-slate-400">
          Tasks
        </h3>
        <ul className="space-y-3">
          {taskList.map((t) => (
            <TaskCard key={t.task_id} task={t} />
          ))}
        </ul>
      </div>
    </section>
  );
}

function TaskCard({ task }: { task: TaskRun }) {
  return (
    <li className="rounded-md border border-slate-200 bg-white p-3 text-sm">
      <header className="flex items-center justify-between gap-2">
        <div>
          <code className="font-mono text-xs text-slate-500">
            {task.task_id}
          </code>
          <span className="ml-2 text-xs text-slate-500">
            ({task.agent_id})
          </span>
        </div>
        <span
          className={cn(
            "rounded-full px-2 py-0.5 text-xs font-medium",
            STATUS_COLOR[task.status],
          )}
        >
          {task.status === "running" ? (
            <span className="flex items-center gap-1">
              <span className="inline-block h-1.5 w-1.5 animate-pulse rounded-full bg-blue-500" />
              running
            </span>
          ) : (
            task.status
          )}
        </span>
      </header>

      {task.error && (
        <p className="mt-2 text-xs text-rose-700">{task.error}</p>
      )}

      {task.tool_calls.length > 0 && (
        <details className="mt-2 text-xs">
          <summary className="cursor-pointer text-slate-600">
            {task.tool_calls.length} tool call
            {task.tool_calls.length === 1 ? "" : "s"} · {task.iterations} turn
            {task.iterations === 1 ? "" : "s"}
          </summary>
          <ul className="mt-2 space-y-1 pl-3">
            {task.tool_calls.map((tc, i) => (
              <li key={i} className="font-mono text-slate-700">
                <code>{tc.name}</code>
                {tc.error ? (
                  <span className="ml-2 text-rose-700">⚠ {tc.error}</span>
                ) : (
                  <span className="ml-2 text-slate-500">
                    {tc.duration_ms}ms
                  </span>
                )}
              </li>
            ))}
          </ul>
        </details>
      )}

      {task.output && (
        <details className="mt-2 text-xs">
          <summary className="cursor-pointer text-slate-600">
            Agent output
          </summary>
          <pre className="mt-2 whitespace-pre-wrap break-words rounded bg-slate-50 p-2 text-slate-700">
            {task.output}
          </pre>
        </details>
      )}
    </li>
  );
}
