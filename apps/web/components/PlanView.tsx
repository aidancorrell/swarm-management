"use client";

import { cn } from "@/lib/utils";
import type { TaskNode, ValidatedPlanResponse } from "@/lib/api";

const COMPLEXITY_COLOR: Record<TaskNode["complexity"], string> = {
  small: "bg-emerald-100 text-emerald-800",
  medium: "bg-amber-100 text-amber-800",
  large: "bg-rose-100 text-rose-800",
};

export function PlanView({
  streaming,
  raw,
  plan,
  error,
  onExecute,
  executing,
}: {
  streaming: boolean;
  raw: string;
  plan: ValidatedPlanResponse | null;
  error: string | null;
  onExecute?: () => void;
  executing?: boolean;
}) {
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
        {blockedByUnknown && (
          <span className="text-xs text-amber-700">
            {plan.unknown_agents.length} task
            {plan.unknown_agents.length === 1 ? "" : "s"} assigned to unknown
            agents
          </span>
        )}
      </header>

      {onExecute && (
        <div>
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
          {blockedByUnknown && (
            <p className="mt-2 text-xs text-amber-700">
              Tasks with unknown agents will fail; their dependents will be
              skipped. Only <code>scaffolder</code> is implemented in Stage
              B1 — the rest of the roster lands in B3.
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
                      <span
                        className={cn(
                          "rounded-md px-2 py-0.5 font-mono",
                          unknown
                            ? "bg-amber-100 text-amber-800"
                            : "bg-slate-100 text-slate-700",
                        )}
                        title={unknown ? "Agent not in loaded registry" : undefined}
                      >
                        {t.agent_id}
                        {unknown && " ⚠"}
                      </span>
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
