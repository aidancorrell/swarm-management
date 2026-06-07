"use client";

/**
 * Single-job artifact page (D6).
 *
 * Lives at `/app/jobs/<id>`. Gives every JobRun a shareable URL.
 * Works equally for greenfield runs (download zip is primary outcome),
 * existing-repo runs (PR link), and webhook-spawned runs.
 */

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { JobView } from "@/components/JobView";
import { Skeleton } from "@/components/Skeleton";
import { useToast } from "@/components/Toast";
import { Button, Card, StatusBadge } from "@/components/ui";
import {
  type AgentInfo,
  type JobRun,
  downloadJobUrl,
  fetchAgents,
  getJob,
  retryTask,
  streamJobEvents,
} from "@/lib/api";

const TERMINAL = new Set(["completed", "failed", "cancelled"]);

export default function JobPage({ params }: { params: { id: string } }) {
  const { id: jobId } = params;
  const toast = useToast();
  const [job, setJob] = useState<JobRun | null>(null);
  const [agents, setAgents] = useState<AgentInfo[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const streamRef = useRef<AbortController | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [initial, allAgents] = await Promise.all([
          getJob(jobId),
          fetchAgents().catch(() => [] as AgentInfo[]),
        ]);
        if (cancelled) return;
        setJob(initial);
        setAgents(allAgents);
      } catch (e) {
        if (cancelled) return;
        setError(e instanceof Error ? e.message : String(e));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [jobId]);

  useEffect(() => {
    if (!job || TERMINAL.has(job.status)) return;
    const controller = new AbortController();
    streamRef.current = controller;
    (async () => {
      try {
        for await (const snapshot of streamJobEvents(jobId, {
          signal: controller.signal,
        })) {
          setJob(snapshot);
          if (TERMINAL.has(snapshot.status)) break;
        }
      } catch (e) {
        if ((e as Error).name === "AbortError") return;
        setError(e instanceof Error ? e.message : String(e));
      }
    })();
    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [job?.job_id, jobId]);

  async function onTaskRetry(taskId: string, opts: Parameters<typeof retryTask>[2]) {
    try {
      await retryTask(jobId, taskId, opts);
      toast.success(`Retry queued for task ${taskId}.`);
    } catch (e) {
      toast.error(`Retry failed: ${e instanceof Error ? e.message : String(e)}`);
    }
  }

  if (loading) {
    return (
      <main className="mx-auto min-h-screen w-full max-w-5xl px-6 py-10">
        <ArtifactHeader jobId={jobId} job={null} />
        <Skeleton className="mt-8 h-64 w-full" />
      </main>
    );
  }

  if (error || !job) {
    return (
      <main className="mx-auto min-h-screen w-full max-w-5xl px-6 py-10">
        <ArtifactHeader jobId={jobId} job={null} />
        <Card tone="raised" className="mt-8 border-[var(--ds-danger)]">
          <p className="mb-1 text-[var(--ds-text-sm)] font-semibold text-[var(--ds-danger)]">
            Could not load job.
          </p>
          <p className="text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
            {error ?? "unknown error"}
          </p>
        </Card>
      </main>
    );
  }

  return (
    <main className="mx-auto min-h-screen w-full max-w-5xl px-6 py-10">
      <ArtifactHeader jobId={jobId} job={job} />
      <div className="mt-8">
        <JobView
          job={job}
          running={!TERMINAL.has(job.status)}
          error={job.error}
          agents={agents}
          onTaskRetry={onTaskRetry}
        />
      </div>
    </main>
  );
}

// ---------------------------------------------------------------------------

function ArtifactHeader({ jobId, job }: { jobId: string; job: JobRun | null }) {
  const status = job?.status ?? "loading";
  const hasPr = Boolean(job?.pr_url);
  const isTerminal = job ? TERMINAL.has(job.status) : false;
  const isGreenfield = !hasPr && isTerminal;
  const workspacePath = job?.workspace ?? null;
  const toast = useToast();

  async function copyPath() {
    if (!workspacePath) return;
    try {
      await navigator.clipboard.writeText(workspacePath);
      toast.success("Workspace path copied.");
    } catch {
      toast.error("Couldn't copy — your browser blocked clipboard access.");
    }
  }

  return (
    <header className="flex flex-col gap-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <div className="mb-2 flex items-center gap-1.5 font-mono text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
            <Link href="/app" className="hover:text-[var(--ds-text-secondary)] transition-colors">
              app
            </Link>
            <span>/</span>
            <Link href="/app/jobs" className="hover:text-[var(--ds-text-secondary)] transition-colors">
              jobs
            </Link>
            <span>/</span>
            <span className="text-[var(--ds-text-secondary)]">{jobId.slice(0, 12)}</span>
          </div>
          <h1 className="text-[var(--ds-text-xl)] font-semibold tracking-[-0.025em]">
            Job{" "}
            <span className="ds-tabular font-mono text-[var(--ds-text-secondary)]">
              {jobId}
            </span>
          </h1>
          {job ? (
            <div className="mt-2 flex flex-wrap items-center gap-2 text-[var(--ds-text-sm)] text-[var(--ds-text-secondary)]">
              {job.plan_id !== "(pending)" ? (
                <span>
                  plan{" "}
                  <span className="font-mono text-[var(--ds-text-tertiary)]">
                    {job.plan_id}
                  </span>
                </span>
              ) : null}
              {job.plan_id !== "(pending)" ? <span className="text-[var(--ds-text-tertiary)]">·</span> : null}
              <StatusBadge status={status} />
              {isGreenfield ? (
                <>
                  <span className="text-[var(--ds-text-tertiary)]">·</span>
                  <span className="text-[var(--ds-text-tertiary)]">
                    greenfield run
                  </span>
                </>
              ) : null}
            </div>
          ) : null}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {hasPr && job?.pr_url ? (
            <a href={job.pr_url} target="_blank" rel="noopener noreferrer">
              <Button variant="secondary">View PR ↗</Button>
            </a>
          ) : null}
          {isTerminal ? (
            <a
              href={downloadJobUrl(jobId)}
              title="Zip download — handy for sharing, not needed for self-host"
            >
              <Button variant="outline">Download .zip</Button>
            </a>
          ) : null}
        </div>
      </div>

      {workspacePath ? (
        <Card tone="raised" pad="sm" className="flex flex-wrap items-center gap-3">
          <span className="text-[var(--ds-text-xs)] font-medium uppercase tracking-[0.08em] text-[var(--ds-text-tertiary)]">
            workspace
          </span>
          <code className="ds-tabular flex-1 break-all font-mono text-[var(--ds-text-sm)] text-[var(--ds-text)]">
            {workspacePath}
          </code>
          <Button size="sm" variant="ghost" onClick={copyPath}>
            Copy path
          </Button>
        </Card>
      ) : null}
    </header>
  );
}
