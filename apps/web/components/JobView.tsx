"use client";

import { useState } from "react";
import { downloadJobUrl } from "@/lib/api";
import type {
  AgentInfo,
  JobRun,
  RetryTaskOptions,
  TaskRun,
  TaskStatus,
} from "@/lib/api";
import { SpiderGraph, flattenAbilities } from "./SpiderGraph";
import { AgentSprite, type SpriteState } from "./AgentSprite";
import { agentColor } from "@/lib/agent-colors";
import {
  Badge,
  Button,
  Card,
  Progress,
  Spinner,
  StatusBadge,
} from "@/components/ui";

const AGENT_ABILITIES: Record<string, Record<string, number>> = {
  scaffolder:      { python:80, typescript:80, go:70, rust:70, build_config:90, api_design:60, scaffolding:95, implementation:30 },
  "backend-coder": { python:95, typescript:75, api_design:90, database:85, auth:80, security:65, implementation:95, debugging:70 },
  "frontend-coder":{ typescript:95, ui:95, implementation:90, testing:55, python:20, auth:40, debugging:65, build_config:50 },
  tester:          { python:90, typescript:80, testing:95, debugging:75, database:55, api_design:50, security:50, build_config:60 },
  reviewer:        { python:90, typescript:85, security:85, auth:75, api_design:80, database:70, debugging:80, documentation:80 },
};

function taskStateToSprite(status: TaskStatus): SpriteState {
  if (status === "running")   return "working";
  if (status === "completed") return "done";
  if (status === "failed")    return "failed";
  if (status === "skipped")   return "failed";
  return "idle";
}

export function JobView({
  job,
  running,
  error,
  agents = [],
  onTaskRetry,
}: {
  job: JobRun | null;
  running: boolean;
  error: string | null;
  agents?: AgentInfo[];
  onTaskRetry?: (taskId: string, opts: RetryTaskOptions) => Promise<void>;
}) {
  // ── Starting state ─────────────────────────────────────────
  if (running && !job) {
    return (
      <Card tone="raised" pad="lg" className="text-center">
        <div className="flex items-center justify-center gap-3">
          <Spinner size={16} />
          <span className="text-[var(--ds-text-sm)] text-[var(--ds-text-secondary)]">
            Spinning up — gathering the agents…
          </span>
        </div>
      </Card>
    );
  }

  // ── Pre-job error ──────────────────────────────────────────
  if (error && !job) {
    return (
      <Card tone="raised" className="border-[var(--ds-danger)]">
        <p className="text-[var(--ds-text-sm)] font-medium text-[var(--ds-danger)]">
          Couldn&apos;t start the job
        </p>
        <p className="mt-1 text-[var(--ds-text-sm)] text-[var(--ds-text-secondary)]">
          {error}
        </p>
      </Card>
    );
  }

  if (!job) return null;

  const agentInfoById = new Map<string, AgentInfo>(agents.map((a) => [a.id, a]));
  const taskList: TaskRun[] = Object.values(job.tasks);
  const deployedAgentIds = [...new Set(taskList.map((t) => t.agent_id))];
  const completedCount = taskList.filter((t) => t.status === "completed").length;
  const total = taskList.length;
  const pct = total > 0 ? completedCount / total : 0;

  return (
    <section className="space-y-6">
      {/* ── Job header ────────────────────────────────────── */}
      <Card tone="raised" pad="none" className="overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--ds-border-subtle)] px-5 py-4">
          <div className="min-w-0">
            <h3 className="text-[var(--ds-text-md)] font-semibold tracking-[-0.02em] text-[var(--ds-text)]">
              Job progress
            </h3>
            <p className="mt-0.5 ds-tabular truncate font-mono text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
              {job.job_id}
            </p>
          </div>
          <StatusBadge status={job.status} />
        </div>

        <div className="space-y-4 px-5 py-4">
          <div className="flex items-center gap-4">
            <Progress value={pct} className="max-w-md" />
            <span className="ds-tabular shrink-0 text-[var(--ds-text-sm)] text-[var(--ds-text-secondary)]">
              {completedCount} / {total} done
            </span>
          </div>

          {job.workspace ? (
            <p className="flex flex-wrap items-baseline gap-x-2 gap-y-1 text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
              <span className="uppercase tracking-[0.08em]">workspace</span>
              <code className="ds-tabular break-all font-mono text-[var(--ds-text-secondary)]">
                {job.workspace}
              </code>
            </p>
          ) : null}

          {(job.pr_url || job.status === "completed") ? (
            <div className="flex flex-wrap items-center gap-2">
              {job.pr_url ? (
                <a href={job.pr_url} target="_blank" rel="noopener noreferrer">
                  <Button>View PR ↗</Button>
                </a>
              ) : null}
              {job.status === "completed" && job.job_id ? (
                <a href={downloadJobUrl(job.job_id)} download>
                  <Button variant="outline">Download .zip</Button>
                </a>
              ) : null}
            </div>
          ) : null}
        </div>
      </Card>

      {/* ── Deployed agents ──────────────────────────────── */}
      {deployedAgentIds.length > 0 ? (
        <div className="space-y-3">
          <SectionEyebrow>The team</SectionEyebrow>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {deployedAgentIds.map((agentId) => {
              const liveAgent = agentInfoById.get(agentId);
              const abilities = liveAgent
                ? flattenAbilities(liveAgent.abilities)
                : AGENT_ABILITIES[agentId];
              const color = agentColor(agentId);
              const agentTasks = taskList.filter((t) => t.agent_id === agentId);
              const runningTask = agentTasks.find((t) => t.status === "running");
              const anyRunning = !!runningTask;
              const anyFailed = agentTasks.some((t) => t.status === "failed");
              const allDone = agentTasks.every((t) => t.status === "completed");
              const spriteState = anyRunning
                ? "working"
                : anyFailed
                  ? "failed"
                  : allDone
                    ? "done"
                    : "idle";
              const currentAction = runningTask?.current_action ?? null;

              return (
                <AgentCard
                  key={agentId}
                  agentId={agentId}
                  spriteState={spriteState}
                  currentAction={currentAction}
                  abilities={abilities}
                  color={color}
                  tasks={agentTasks}
                  modelName={liveAgent?.model.preferred ?? null}
                  isActive={anyRunning}
                />
              );
            })}
          </div>
        </div>
      ) : null}

      {/* ── Task list ────────────────────────────────────── */}
      <div className="space-y-3">
        <SectionEyebrow>Tasks</SectionEyebrow>
        <Card tone="flat" pad="none">
          <ul className="divide-y divide-[var(--ds-border-subtle)]">
            {taskList.map((t) => (
              <TaskRow
                key={t.task_id}
                task={t}
                agents={agents}
                onRetry={onTaskRetry}
                jobRunning={running}
              />
            ))}
          </ul>
        </Card>
      </div>
    </section>
  );
}

// ───────────────────────────────────────────────────────────────────

function SectionEyebrow({ children }: { children: React.ReactNode }) {
  return (
    <p className="text-[var(--ds-text-xs)] font-medium uppercase tracking-[0.16em] text-[var(--ds-accent)]">
      {children}
    </p>
  );
}

function AgentCard({
  agentId,
  spriteState,
  currentAction,
  abilities,
  color,
  tasks,
  modelName,
  isActive,
}: {
  agentId: string;
  spriteState: SpriteState;
  currentAction: string | null;
  abilities: Record<string, number> | undefined;
  color: string;
  tasks: TaskRun[];
  modelName: string | null;
  isActive: boolean;
}) {
  const done = tasks.filter((t) => t.status === "completed").length;

  return (
    <Card
      tone="raised"
      pad="md"
      className="relative flex flex-col gap-3"
      style={{
        borderColor: isActive
          ? "color-mix(in srgb, " + color + " 60%, var(--ds-border-strong))"
          : "var(--ds-border-subtle)",
        boxShadow: isActive
          ? "0 0 0 1px " + color + "33, var(--ds-shadow)"
          : "var(--ds-shadow-sm)",
      }}
    >
      {/* Header — avatar + name + ratio */}
      <div className="flex items-start gap-3">
        <AgentSprite agentId={agentId} state={spriteState} size={40} />
        <div className="min-w-0 flex-1">
          <p
            className="truncate text-[var(--ds-text-sm)] font-semibold tracking-[-0.01em]"
            style={{ color: "var(--ds-text)" }}
          >
            {agentId}
          </p>
          {modelName ? (
            <p className="truncate font-mono text-[11px] text-[var(--ds-text-tertiary)]">
              {modelName}
            </p>
          ) : null}
        </div>
        <span className="ds-tabular shrink-0 text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
          {done}/{tasks.length}
        </span>
      </div>

      {/* Live action — speech bubble. Stable space so the card doesn't jump. */}
      <div style={{ minHeight: 36 }}>
        {currentAction ? (
          <div className="speech-bubble">{currentAction}</div>
        ) : null}
      </div>

      {/* Abilities spider */}
      {abilities && Object.keys(abilities).length >= 3 ? (
        <div className="flex justify-center">
          <SpiderGraph abilities={abilities} size={104} color={color} />
        </div>
      ) : null}
    </Card>
  );
}

// ───────────────────────────────────────────────────────────────────

function TaskRow({
  task,
  agents,
  onRetry,
  jobRunning,
}: {
  task: TaskRun;
  agents: AgentInfo[];
  onRetry?: (taskId: string, opts: RetryTaskOptions) => Promise<void>;
  jobRunning: boolean;
}) {
  const color = agentColor(task.agent_id);
  const isRetryable =
    !!onRetry &&
    !jobRunning &&
    (task.status === "failed" || task.status === "skipped");
  const [showRetry, setShowRetry] = useState(false);
  const [swapAgent, setSwapAgent] = useState("");
  const [includeError, setIncludeError] = useState(true);
  const [retrying, setRetrying] = useState(false);

  async function handleRetryClick() {
    if (!onRetry) return;
    setRetrying(true);
    try {
      await onRetry(task.task_id, {
        newAgentId: swapAgent || undefined,
        includeError,
      });
      setShowRetry(false);
    } finally {
      setRetrying(false);
    }
  }

  return (
    <li className="space-y-3 px-4 py-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-3">
          <AgentSprite
            agentId={task.agent_id}
            state={taskStateToSprite(task.status)}
            size={26}
          />
          <div className="min-w-0">
            <p
              className="ds-tabular truncate font-mono text-[var(--ds-text-sm)]"
              style={{ color }}
            >
              {task.task_id}
            </p>
            <p className="truncate text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
              {task.agent_id}
            </p>
          </div>
        </div>
        {task.status === "running" && task.current_action ? (
          <Badge tone="info" dot pulse>
            {task.current_action}
          </Badge>
        ) : (
          <StatusBadge status={task.status} />
        )}
      </div>

      {task.error ? (
        <div
          className="rounded-ds-sm border px-3 py-2 text-[var(--ds-text-sm)]"
          style={{
            background: "var(--ds-danger-soft)",
            borderColor: "color-mix(in srgb, var(--ds-danger) 30%, transparent)",
            color: "var(--ds-danger)",
          }}
        >
          {task.error}
        </div>
      ) : null}

      {/* Retry controls */}
      {isRetryable ? (
        <div className="space-y-2">
          {!showRetry ? (
            <Button size="sm" variant="secondary" onClick={() => setShowRetry(true)}>
              ↻ Retry
            </Button>
          ) : (
            <div
              className="space-y-3 rounded-ds-sm border p-3"
              style={{
                background: "var(--ds-surface-1)",
                borderColor: "var(--ds-border-subtle)",
              }}
            >
              <p className="text-[var(--ds-text-xs)] font-medium uppercase tracking-[0.1em] text-[var(--ds-accent)]">
                Retry options
              </p>

              <div className="flex flex-wrap items-center gap-2">
                <label
                  className="text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]"
                  htmlFor={`swap-${task.task_id}`}
                  style={{ minWidth: 84 }}
                >
                  Swap agent
                </label>
                <select
                  id={`swap-${task.task_id}`}
                  value={swapAgent}
                  onChange={(e) => setSwapAgent(e.target.value)}
                  style={{
                    flex: 1,
                    fontFamily: "var(--ds-font-sans)",
                    fontSize: 12,
                    background: "var(--ds-surface-2)",
                    color: swapAgent ? agentColor(swapAgent) : "var(--ds-text-secondary)",
                    border: "1px solid var(--ds-border)",
                    borderRadius: "var(--ds-radius-sm)",
                    padding: "5px 8px",
                    cursor: "pointer",
                  }}
                >
                  <option value="">keep {task.agent_id}</option>
                  {agents
                    .filter((a) => a.id !== task.agent_id)
                    .map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.id}
                      </option>
                    ))}
                </select>
              </div>

              <label className="flex cursor-pointer items-center gap-2 text-[var(--ds-text-xs)] text-[var(--ds-text-secondary)]">
                <input
                  type="checkbox"
                  checked={includeError}
                  onChange={(e) => setIncludeError(e.target.checked)}
                  style={{ accentColor: "var(--ds-accent)", width: 14, height: 14 }}
                />
                Include the previous error in the retry prompt
              </label>

              <div className="flex flex-wrap items-center gap-2">
                <Button size="sm" onClick={handleRetryClick} disabled={retrying}>
                  {retrying ? (
                    <>
                      <Spinner size={12} /> Retrying…
                    </>
                  ) : (
                    "↻ Run retry"
                  )}
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => setShowRetry(false)}
                  disabled={retrying}
                >
                  Cancel
                </Button>
              </div>
            </div>
          )}
        </div>
      ) : null}

      {task.tool_calls.length > 0 ? (
        <details className="text-[var(--ds-text-xs)]">
          <summary className="cursor-pointer text-[var(--ds-text-secondary)] hover:text-[var(--ds-text)]">
            {task.tool_calls.length} tool call
            {task.tool_calls.length !== 1 ? "s" : ""} · {task.iterations} turn
            {task.iterations !== 1 ? "s" : ""}
          </summary>
          <ul className="mt-2 space-y-1 border-l border-[var(--ds-border-subtle)] pl-3">
            {task.tool_calls.map((tc, i) => (
              <li
                key={i}
                className="ds-tabular font-mono text-[12px]"
                style={{ color: "var(--ds-text-tertiary)" }}
              >
                <span style={{ color: "var(--ds-info)" }}>{tc.name}</span>
                {tc.error ? (
                  <span style={{ color: "var(--ds-danger)" }}>
                    {" "}
                    · {tc.error}
                  </span>
                ) : (
                  <span> · {tc.duration_ms}ms</span>
                )}
              </li>
            ))}
          </ul>
        </details>
      ) : null}

      {task.output ? (
        <details className="text-[var(--ds-text-xs)]">
          <summary className="cursor-pointer text-[var(--ds-text-secondary)] hover:text-[var(--ds-text)]">
            Agent output
          </summary>
          <pre
            className="ds-tabular mt-2 max-h-72 overflow-auto whitespace-pre-wrap break-words rounded-ds-sm border p-3 font-mono text-[12px] leading-relaxed"
            style={{
              background: "var(--ds-surface-1)",
              borderColor: "var(--ds-border-subtle)",
              color: "var(--ds-text-secondary)",
            }}
          >
            {task.output}
          </pre>
        </details>
      ) : null}
    </li>
  );
}
