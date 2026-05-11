"use client";

import { cn } from "@/lib/utils";
import type { JobRun, TaskRun, TaskStatus } from "@/lib/api";

const STATUS_COLOR: Record<TaskStatus, string> = {
  pending: "bg-slate-100 text-slate-600",
  running: "bg-blue-100 text-blue-700",
  completed: "bg-emerald-100 text-emerald-800",
  failed: "bg-rose-100 text-rose-800",
  skipped: "bg-amber-100 text-amber-800",
};

export function JobView({
  job,
  running,
  error,
}: {
  job: JobRun | null;
  running: boolean;
  error: string | null;
}) {
  if (running) {
    return (
      <section className="rounded-md border border-slate-200 bg-white p-4">
        <div className="text-sm font-medium text-slate-700">
          Running job…
        </div>
        <p className="mt-1 text-xs text-slate-500">
          Phase 1 B1 is synchronous — this will block until every task is done.
          Streaming progress lands in B2.
        </p>
      </section>
    );
  }

  if (error) {
    return (
      <div className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-700">
        {error}
      </div>
    );
  }

  if (!job) return null;

  const taskList: TaskRun[] = Object.values(job.tasks);

  return (
    <section className="space-y-4">
      <header className="space-y-0.5">
        <h2 className="text-sm font-medium text-slate-700">
          Job {job.status} — {taskList.length} task
          {taskList.length === 1 ? "" : "s"}
        </h2>
        <p className="text-xs text-slate-400">
          <code>{job.job_id}</code>
          {job.workspace && (
            <>
              {" "}
              · workspace <code>{job.workspace}</code>
            </>
          )}
        </p>
      </header>

      <ul className="space-y-3">
        {taskList.map((t) => (
          <li
            key={t.task_id}
            className="rounded-md border border-slate-200 bg-white p-3 text-sm"
          >
            <header className="flex items-center justify-between gap-2">
              <div>
                <code className="font-mono text-xs text-slate-500">
                  {t.task_id}
                </code>
                <span className="ml-2 text-xs text-slate-500">
                  ({t.agent_id})
                </span>
              </div>
              <span
                className={cn(
                  "rounded-full px-2 py-0.5 text-xs font-medium",
                  STATUS_COLOR[t.status],
                )}
              >
                {t.status}
              </span>
            </header>

            {t.error && (
              <p className="mt-2 text-xs text-rose-700">{t.error}</p>
            )}

            {t.tool_calls.length > 0 && (
              <details className="mt-2 text-xs">
                <summary className="cursor-pointer text-slate-600">
                  {t.tool_calls.length} tool call
                  {t.tool_calls.length === 1 ? "" : "s"} · {t.iterations} turn
                  {t.iterations === 1 ? "" : "s"}
                </summary>
                <ul className="mt-2 space-y-1 pl-3">
                  {t.tool_calls.map((tc, i) => (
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

            {t.output && (
              <details className="mt-2 text-xs">
                <summary className="cursor-pointer text-slate-600">
                  Agent output
                </summary>
                <pre className="mt-2 whitespace-pre-wrap break-words rounded bg-slate-50 p-2 text-slate-700">
                  {t.output}
                </pre>
              </details>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
