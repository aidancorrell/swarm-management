"use client";

/**
 * Single-job artifact page (D6).
 *
 * Lives at `/app/jobs/<id>`. Gives every JobRun a shareable URL —
 * the critical UX gap from the original assessment ("treat a job
 * like a recognizable artifact, not a section on the home page").
 *
 * Works equally for:
 * - Greenfield runs (no repo connected): the download-workspace zip
 *   is the primary outcome.
 * - Existing-repo runs (repo + open_pr): the PR link is the primary
 *   outcome, the workspace zip is the secondary.
 * - Webhook-spawned runs (@swarm mention): same as greenfield/repo
 *   depending on what the installation maps to.
 */

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { JobView } from "@/components/JobView";
import { Skeleton } from "@/components/Skeleton";
import { useToast } from "@/components/Toast";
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

  // Initial fetch + agent metadata for the spider graph.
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

  // Live-stream updates until the job reaches a terminal state.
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
    // We intentionally only re-open the stream when the job transitions
    // from null → existing; subsequent state changes flow through the
    // existing iterator.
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
      <main className="min-h-screen max-w-4xl mx-auto px-6 py-10">
        <ArtifactHeader jobId={jobId} job={null} />
        <Skeleton className="h-64 w-full mt-6" />
      </main>
    );
  }

  if (error || !job) {
    return (
      <main className="min-h-screen max-w-4xl mx-auto px-6 py-10">
        <ArtifactHeader jobId={jobId} job={null} />
        <div className="mt-8 border border-red-500 p-4">
          <p className="text-sm font-semibold mb-1">Could not load job.</p>
          <p className="text-xs opacity-70">{error ?? "unknown error"}</p>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen max-w-5xl mx-auto px-6 py-10">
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
    <header className="flex flex-col gap-4">
      <div className="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <div className="flex items-center gap-3 mb-1 text-xs opacity-60 font-mono">
            <Link href="/app" className="hover:opacity-100">
              ← app
            </Link>
            <span>/</span>
            <Link href="/app/jobs" className="hover:opacity-100">
              jobs
            </Link>
            <span>/</span>
            <span>{jobId.slice(0, 12)}</span>
          </div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Job <span className="font-mono opacity-70">{jobId}</span>
          </h1>
          {job && (
            <p className="text-sm opacity-70 mt-1">
              {job.plan_id !== "(pending)" ? `plan ${job.plan_id} · ` : ""}
              <StatusBadge status={status} />
              {isGreenfield ? " · greenfield run" : ""}
            </p>
          )}
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          {hasPr && job?.pr_url && (
            <a
              href={job.pr_url}
              target="_blank"
              rel="noopener noreferrer"
              className="px-3 py-1.5 border border-current text-sm hover:bg-[var(--accent,#000)] hover:text-[var(--bg-deep,#fff)] transition-colors"
            >
              View PR ↗
            </a>
          )}
          {isTerminal && (
            <a
              href={downloadJobUrl(jobId)}
              className="px-3 py-1.5 border border-current text-sm hover:bg-[var(--accent,#000)] hover:text-[var(--bg-deep,#fff)] transition-colors"
              title="Zip download — handy for sharing, not needed for self-host"
            >
              Download .zip
            </a>
          )}
        </div>
      </div>

      {/* Where the files actually live. The single biggest UX clarification
          for self-host: agents write directly to disk, no download required. */}
      {workspacePath && (
        <div className="border border-current p-3 flex items-center gap-3 flex-wrap text-sm">
          <span className="opacity-60 uppercase text-xs">workspace</span>
          <code className="flex-1 font-mono break-all">{workspacePath}</code>
          <button
            type="button"
            onClick={copyPath}
            className="text-xs px-2 py-1 border border-current opacity-70 hover:opacity-100"
          >
            Copy path
          </button>
        </div>
      )}
    </header>
  );
}

function StatusBadge({ status }: { status: string }) {
  const color =
    status === "completed"
      ? "text-green-600"
      : status === "failed"
        ? "text-red-600"
        : status === "running"
          ? "text-amber-600"
          : "opacity-70";
  return <span className={`uppercase font-mono ${color}`}>{status}</span>;
}
