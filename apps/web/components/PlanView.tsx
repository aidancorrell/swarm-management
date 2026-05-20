"use client";

import { useState, useCallback } from "react";
import { cn } from "@/lib/utils";
import type { TaskNode, ValidatedPlanResponse, AgentInfo, CostEstimate } from "@/lib/api";
import { flattenAbilities } from "./SpiderGraph";

const COMPLEXITY_COLOR: Record<TaskNode["complexity"], string> = {
  small: "bg-emerald-100 text-emerald-800",
  medium: "bg-amber-100 text-amber-800",
  large: "bg-rose-100 text-rose-800",
};

type Mode = "auto" | "manual";

/**
 * Simple heuristic: warn when the reassigned agent has low ability for the
 * task type implied by the task title keywords.
 */
function hasMismatchWarning(task: TaskNode, agent: AgentInfo | undefined): boolean {
  if (!agent) return false;
  const title = task.title.toLowerCase();
  const abilities = agent.abilities;

  // Flatten all scores so we can check cross-group keys.
  const flat = flattenAbilities(abilities);

  const checks: Array<{ keywords: string[]; abilityKey: string }> = [
    { keywords: ["test", "testing", "spec"], abilityKey: "testing" },
    { keywords: ["backend", "api", "server"], abilityKey: "api_design" },
    { keywords: ["frontend", "ui", "component"], abilityKey: "ui" },
  ];

  for (const { keywords, abilityKey } of checks) {
    if (keywords.some((kw) => title.includes(kw))) {
      const score = flat[abilityKey] ?? 0;
      if (score < 40) return true;
    }
  }
  return false;
}

const KNOWN_PROVIDERS = ["anthropic", "openai", "google", "ollama"] as const;

export function PlanView({
  streaming,
  raw,
  plan,
  error,
  agents,
  estimate,
  providerOverrides = {},
  onProviderOverrideChange,
  onPlanChange,
  onExecute,
  executing,
}: {
  streaming: boolean;
  raw: string;
  plan: ValidatedPlanResponse | null;
  error: string | null;
  agents?: AgentInfo[];
  estimate?: CostEstimate | null;
  providerOverrides?: Record<string, string>;
  onProviderOverrideChange?: (overrides: Record<string, string>) => void;
  onPlanChange?: (plan: ValidatedPlanResponse) => void;
  onExecute?: () => void;
  executing?: boolean;
}) {
  const [mode, setMode] = useState<Mode>("auto");

  // Local task overrides: taskId → agentId (only populated in manual mode).
  const [agentOverrides, setAgentOverrides] = useState<Record<string, string>>({});

  const handleAgentChange = useCallback(
    (taskId: string, newAgentId: string) => {
      setAgentOverrides((prev) => {
        const next = { ...prev, [taskId]: newAgentId };
        // If the original agent is re-selected, remove the override.
        if (plan) {
          const original = plan.plan.dag.tasks.find((t) => t.id === taskId)?.agent_id;
          if (original === newAgentId) {
            // eslint-disable-next-line @typescript-eslint/no-unused-vars
            const { [taskId]: _, ...rest } = next;
            return rest;
          }
        }
        return next;
      });

      if (plan && onPlanChange) {
        const updatedTasks = plan.plan.dag.tasks.map((t) =>
          t.id === taskId ? { ...t, agent_id: newAgentId } : t,
        );
        onPlanChange({
          ...plan,
          plan: {
            ...plan.plan,
            dag: { tasks: updatedTasks },
          },
        });
      }
    },
    [plan, onPlanChange],
  );

  if (streaming) {
    return (
      <section className="rounded-md border border-slate-200 bg-white p-4">
        <div className="mb-2 text-sm font-medium text-slate-700">
          Planner streaming…
        </div>
        <pre className="max-h-96 overflow-auto whitespace-pre-wrap break-words rounded bg-slate-50 p-3 font-mono text-xs text-slate-700">
          {raw || "…"}
        </pre>
      </section>
    );
  }

  if (error) {
    return (
      <section className="space-y-3">
        <div className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
        {raw && (
          <details className="rounded-md border border-slate-200 bg-white p-4 text-xs">
            <summary className="cursor-pointer text-sm font-medium text-slate-700">
              Raw planner output
            </summary>
            <pre className="mt-2 max-h-96 overflow-auto whitespace-pre-wrap break-words rounded bg-slate-50 p-3 font-mono text-slate-700">
              {raw}
            </pre>
          </details>
        )}
      </section>
    );
  }

  if (!plan) return null;

  const tasks = plan.plan.dag.tasks;
  const taskById = new Map<string, TaskNode>(tasks.map((t) => [t.id, t]));
  const meta = plan.plan.meta;
  const blockedByUnknown = plan.unknown_agents.length > 0;

  // Build agent lookup map for manual mode.
  const agentById = new Map<string, AgentInfo>(
    (agents ?? []).map((a) => [a.id, a]),
  );

  return (
    <section className="space-y-4">
      <header className="flex items-baseline justify-between">
        <div className="space-y-0.5">
          <h2 className="text-sm font-medium text-slate-700">
            Plan — {tasks.length} tasks in {plan.waves.length} wave
            {plan.waves.length === 1 ? "" : "s"}
          </h2>
          <p className="text-xs text-slate-400">
            <code>{meta.plan_id}</code> · validated{" "}
            {new Date(meta.validated_at).toLocaleTimeString()}
            {meta.planner_model && <> · model {meta.planner_model}</>}
          </p>
        </div>

        <div className="flex items-center gap-3">
          {blockedByUnknown && (
            <span className="text-xs text-amber-700">
              {plan.unknown_agents.length} task
              {plan.unknown_agents.length === 1 ? "" : "s"} assigned to unknown
              agents
            </span>
          )}

          {/* Mode toggle */}
          <div className="flex rounded-md border border-slate-200 text-xs">
            {(["auto", "manual"] as Mode[]).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => {
                  setMode(m);
                  // Reset overrides when switching back to auto.
                  if (m === "auto") setAgentOverrides({});
                }}
                className={cn(
                  "px-3 py-1 capitalize",
                  mode === m
                    ? "bg-slate-900 text-white"
                    : "text-slate-600 hover:bg-slate-50",
                )}
              >
                {m}
              </button>
            ))}
          </div>
        </div>
      </header>

      {onExecute && (
        <div className="space-y-2">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={onExecute}
              disabled={executing}
              className={cn(
                "rounded-md bg-accent px-4 py-2 text-sm font-medium text-white",
                "disabled:cursor-not-allowed disabled:opacity-50",
              )}
            >
              {executing ? "Running…" : "Execute plan"}
            </button>
            {estimate && !executing && (
              <span
                className="rounded-md bg-slate-100 px-3 py-1.5 text-xs text-slate-600"
                title={estimate.note}
              >
                ~${estimate.total_cost_usd.toFixed(3)} est. ·{" "}
                {(estimate.total_input_tokens / 1000).toFixed(0)}k in /{" "}
                {(estimate.total_output_tokens / 1000).toFixed(0)}k out tokens
              </span>
            )}
          </div>
          {blockedByUnknown && (
            <p className="text-xs text-amber-700">
              Tasks with unknown agents will fail; their dependents will be
              skipped.
            </p>
          )}
          {mode === "manual" && Object.keys(agentOverrides).length > 0 && (
            <p className="text-xs text-indigo-700">
              {Object.keys(agentOverrides).length} task
              {Object.keys(agentOverrides).length === 1 ? "" : "s"} reassigned
              manually.
            </p>
          )}
        </div>
      )}

      <ol className="space-y-4">
        {plan.waves.map((waveIds, idx) => (
          <li key={idx} className="space-y-2">
            <div className="text-xs uppercase tracking-wide text-slate-500">
              Wave {idx + 1}
            </div>
            <div className="grid gap-2 sm:grid-cols-2">
              {waveIds.map((tid) => {
                const t = taskById.get(tid);
                if (!t) return null;
                const unknown = plan.unknown_agents.includes(t.id);
                const effectiveAgentId = agentOverrides[t.id] ?? t.agent_id;
                const assignedAgent = agentById.get(effectiveAgentId);
                const mismatch =
                  mode === "manual" &&
                  t.id in agentOverrides &&
                  hasMismatchWarning(
                    { ...t, agent_id: effectiveAgentId },
                    assignedAgent,
                  );

                return (
                  <article
                    key={t.id}
                    className={cn(
                      "rounded-md border bg-white p-3 text-sm shadow-sm",
                      unknown ? "border-amber-300" : "border-slate-200",
                    )}
                  >
                    <header className="mb-1 flex items-center justify-between gap-2">
                      <code className="font-mono text-xs text-slate-500">
                        {t.id}
                      </code>
                      <span
                        className={cn(
                          "rounded-full px-2 py-0.5 text-xs font-medium",
                          COMPLEXITY_COLOR[t.complexity],
                        )}
                      >
                        {t.complexity}
                      </span>
                    </header>
                    <h3 className="font-medium text-slate-900">{t.title}</h3>
                    <p className="mt-1 text-xs text-slate-600">{t.description}</p>
                    <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
                      {mode === "manual" && agents && agents.length > 0 ? (
                        <div className="flex items-center gap-1.5">
                          <select
                            value={effectiveAgentId}
                            onChange={(e) =>
                              handleAgentChange(t.id, e.target.value)
                            }
                            className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-mono text-xs text-slate-700 focus:border-indigo-400 focus:outline-none"
                          >
                            {!agents.find((a) => a.id === t.agent_id) && (
                              <option value={t.agent_id}>{t.agent_id}</option>
                            )}
                            {agents.map((a) => (
                              <option key={a.id} value={a.id}>
                                {a.id}
                              </option>
                            ))}
                          </select>
                          <select
                            value={providerOverrides[effectiveAgentId] ?? ""}
                            onChange={(e) => {
                              const v = e.target.value;
                              const next = { ...providerOverrides };
                              if (v) next[effectiveAgentId] = v;
                              else delete next[effectiveAgentId];
                              onProviderOverrideChange?.(next);
                            }}
                            className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 text-xs text-slate-600 focus:border-indigo-400 focus:outline-none"
                            title="Provider override"
                          >
                            <option value="">default</option>
                            {KNOWN_PROVIDERS.map((p) => (
                              <option key={p} value={p}>{p}</option>
                            ))}
                          </select>
                          {mismatch && (
                            <span
                              title="This agent may have low ability for this task type"
                              className="text-amber-500"
                            >
                              ⚠
                            </span>
                          )}
                        </div>
                      ) : (
                        <span
                          className={cn(
                            "rounded-md px-2 py-0.5 font-mono",
                            unknown
                              ? "bg-amber-100 text-amber-800"
                              : "bg-slate-100 text-slate-700",
                          )}
                          title={
                            unknown ? "Agent not in loaded registry" : undefined
                          }
                        >
                          {t.agent_id}
                          {unknown && " ⚠"}
                        </span>
                      )}
                      {t.depends_on.length > 0 && (
                        <span className="text-slate-500">
                          ← {t.depends_on.join(", ")}
                        </span>
                      )}
                    </div>
                    {t.deliverables.length > 0 && (
                      <ul className="mt-2 list-disc pl-5 text-xs text-slate-600">
                        {t.deliverables.map((d) => (
                          <li key={d}>
                            <code>{d}</code>
                          </li>
                        ))}
                      </ul>
                    )}
                  </article>
                );
              })}
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
