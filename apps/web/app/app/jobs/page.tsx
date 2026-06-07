"use client";

/**
 * Job index — list of every JobRun in the active workspace, with a
 * shareable link to each artifact page.
 */

import Link from "next/link";
import { useEffect, useState } from "react";

import { Skeleton } from "@/components/Skeleton";
import { Button, Card, StatusBadge } from "@/components/ui";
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
    <main className="mx-auto min-h-screen w-full max-w-5xl px-6 py-12">
      <div className="mb-10 flex items-end justify-between gap-4 flex-wrap">
        <div>
          <Link
            href="/app"
            className="mb-2 inline-block font-mono text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)] hover:text-[var(--ds-text-secondary)] transition-colors"
          >
            ← app
          </Link>
          <h1 className="text-[var(--ds-text-xl)] font-semibold tracking-[-0.025em]">
            Jobs
          </h1>
          <p className="mt-1 text-[var(--ds-text-sm)] text-[var(--ds-text-secondary)]">
            Every run in the active workspace.
          </p>
        </div>
        <Link href="/app">
          <Button>+ New job</Button>
        </Link>
      </div>

      {error ? (
        <Card tone="raised" className="border-[var(--ds-danger)] text-[var(--ds-danger)]">
          {error}
        </Card>
      ) : jobs === null ? (
        <div className="space-y-2">
          <Skeleton className="h-14 w-full" />
          <Skeleton className="h-14 w-full" />
          <Skeleton className="h-14 w-full" />
        </div>
      ) : jobs.length === 0 ? (
        <Card tone="flat" pad="lg" className="text-center">
          <p className="text-[var(--ds-text-md)] font-medium">No jobs yet</p>
          <p className="mt-1 text-[var(--ds-text-sm)] text-[var(--ds-text-tertiary)]">
            Start one from{" "}
            <Link
              href="/app"
              className="text-[var(--ds-accent)] underline underline-offset-2"
            >
              /app
            </Link>
            .
          </p>
        </Card>
      ) : (
        <Card tone="flat" pad="none" className="overflow-hidden">
          <ul className="divide-y divide-[var(--ds-border-subtle)]">
            {jobs.map((job) => (
              <li key={job.job_id}>
                <Link
                  href={`/app/jobs/${job.job_id}`}
                  className="flex items-center justify-between gap-4 px-5 py-4 transition-colors hover:bg-[var(--ds-surface-3)]"
                >
                  <div className="min-w-0">
                    <p className="ds-tabular truncate font-mono text-[var(--ds-text-sm)] text-[var(--ds-text)]">
                      {job.job_id}
                    </p>
                    <p className="mt-1 truncate text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
                      {job.plan_id} ·{" "}
                      {new Date(job.started_at).toLocaleString()}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-3">
                    {job.pr_url ? (
                      <span className="text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
                        PR ↗
                      </span>
                    ) : null}
                    <StatusBadge status={job.status} />
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </main>
  );
}
