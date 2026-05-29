"use client";

/**
 * Job index — list of every JobRun in the active workspace, with a
 * shareable link to each artifact page.
 */

import Link from "next/link";
import { useEffect, useState } from "react";

import { Skeleton } from "@/components/Skeleton";
import { type JobRun, listJobs } from "@/lib/api";

export default function JobsIndexPage() {
  const [jobs, setJobs] = useState<JobRun[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listJobs()
      .then(setJobs)
      .catch((e) => setError(e instanceof Error ? e.message : String(e)));
  }, []);

  return (
    <main className="min-h-screen max-w-4xl mx-auto px-6 py-10">
      <div className="flex items-center justify-between mb-8">
        <div>
          <div className="text-xs opacity-60 font-mono mb-1">
            <Link href="/app" className="hover:opacity-100">
              ← app
            </Link>
          </div>
          <h1 className="text-2xl font-semibold">Jobs</h1>
        </div>
        <Link
          href="/app"
          className="px-3 py-1.5 border border-current text-sm hover:bg-[var(--accent,#000)] hover:text-[var(--bg-deep,#fff)] transition-colors"
        >
          + New mission
        </Link>
      </div>

      {error ? (
        <div className="border border-red-500 p-4 text-sm">{error}</div>
      ) : jobs === null ? (
        <Skeleton className="h-32 w-full" />
      ) : jobs.length === 0 ? (
        <p className="text-sm opacity-70">
          No jobs yet. Start one from{" "}
          <Link href="/app" className="underline">
            /app
          </Link>
          .
        </p>
      ) : (
        <ul className="border border-current divide-y divide-current">
          {jobs.map((job) => (
            <li key={job.job_id}>
              <Link
                href={`/app/jobs/${job.job_id}`}
                className="flex items-center justify-between px-4 py-3 hover:bg-[var(--bg-card,#f0f0f0)] transition-colors"
              >
                <div>
                  <p className="font-mono text-sm">{job.job_id}</p>
                  <p className="text-xs opacity-60 mt-0.5">
                    {job.plan_id} · {new Date(job.started_at).toLocaleString()}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  {job.pr_url && (
                    <span className="text-xs opacity-60">PR ↗</span>
                  )}
                  <StatusPill status={job.status} />
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}

function StatusPill({ status }: { status: string }) {
  const tone =
    status === "completed"
      ? "border-green-600 text-green-600"
      : status === "failed"
        ? "border-red-600 text-red-600"
        : status === "running"
          ? "border-amber-600 text-amber-600"
          : "border-current opacity-70";
  return (
    <span
      className={`text-xs uppercase font-mono px-2 py-0.5 border ${tone}`}
    >
      {status}
    </span>
  );
}
