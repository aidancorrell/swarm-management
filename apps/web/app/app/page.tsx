"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { cn } from "@/lib/utils";
import { PromptForm } from "@/components/PromptForm";
import { RepoSelector } from "@/components/RepoSelector";
import { RegistryBrowser } from "@/components/RegistryBrowser";
import { WorkspaceSwitcher } from "@/components/WorkspaceSwitcher";
import { SpecEditor } from "@/components/SpecEditor";
import { PlanView } from "@/components/PlanView";
import { JobView } from "@/components/JobView";
import { StepperRail, type RailStep } from "@/components/StepperRail";
import { SectionShell } from "@/components/SectionShell";
import { useToast } from "@/components/Toast";
import {
  PlanValidationError,
  estimateCost,
  fetchAgents,
  ingestRepo,
  listJobs,
  listRepos,
  retryTask,
  startJob,
  streamAgentRun,
  streamJobEvents,
  validatePlan,
  type RetryTaskOptions,
  type AgentInfo,
  type CostEstimate,
  type JobRun,
  type RepoInfo,
  type ValidatedPlanResponse,
} from "@/lib/api";

type Step = "prompt" | "spec" | "plan" | "execute";
const STEP_IDS: Step[] = ["prompt", "spec", "plan", "execute"];

export default function Home() {
  const toast = useToast();
  const [step, setStep] = useState<Step>("prompt");
  const [activeSection, setActiveSection] = useState<Step>("prompt");
  const [spec, setSpec] = useState("");
  const [specStreaming, setSpecStreaming] = useState(false);
  const [planRaw, setPlanRaw] = useState("");
  const [planStreaming, setPlanStreaming] = useState(false);
  const [plan, setPlan] = useState<ValidatedPlanResponse | null>(null);
  const [job, setJob] = useState<JobRun | null>(null);
  const [jobRunning, setJobRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [agents, setAgents] = useState<AgentInfo[]>([]);
  const [estimate, setEstimate] = useState<CostEstimate | null>(null);
  const [history, setHistory] = useState<JobRun[]>([]);
  const [providerOverrides, setProviderOverrides] = useState<Record<string, string>>({});
  const [modelOverrides, setModelOverrides] = useState<Record<string, string>>({});
  const [repos, setRepos] = useState<RepoInfo[]>([]);
  const [selectedRepoId, setSelectedRepoId] = useState<string | null>(null);
  const [ingestingRepo, setIngestingRepo] = useState(false);
  const [openPr, setOpenPr] = useState(false);
  // Greenfield target directory: when no repo is connected, this is
  // where the orchestrator writes the scaffolded project. Empty string
  // falls back to JOBS_DIR/<job_id>.
  const [targetDir, setTargetDir] = useState("");
  const [showRegistry, setShowRegistry] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const scrolledOnStepRef = useRef<Set<Step>>(new Set());

  useEffect(() => {
    fetchAgents().then(setAgents).catch(() => {});
    listJobs().then(setHistory).catch(() => {});
    listRepos().then(setRepos).catch(() => {});
  }, []);

  // IntersectionObserver tracks which section is in view, drives the stepper.
  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((e) => e.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
        if (visible) {
          setActiveSection(visible.target.id as Step);
        }
      },
      { threshold: [0.35, 0.6] },
    );
    STEP_IDS.forEach((id) => {
      const el = document.getElementById(id);
      if (el) observer.observe(el);
    });
    return () => observer.disconnect();
  }, []);

  // Auto-scroll the user to the next section as state progresses.
  useEffect(() => {
    function scrollTo(id: Step) {
      if (scrolledOnStepRef.current.has(id)) return;
      scrolledOnStepRef.current.add(id);
      requestAnimationFrame(() => {
        document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    }
    if (specStreaming || spec.length > 0) scrollTo("spec");
  }, [specStreaming, spec]);
  useEffect(() => {
    if (planStreaming || plan) {
      if (!scrolledOnStepRef.current.has("plan")) {
        scrolledOnStepRef.current.add("plan");
        requestAnimationFrame(() => {
          document.getElementById("plan")?.scrollIntoView({ behavior: "smooth", block: "start" });
        });
      }
    }
  }, [planStreaming, plan]);
  useEffect(() => {
    if (jobRunning || job) {
      if (!scrolledOnStepRef.current.has("execute")) {
        scrolledOnStepRef.current.add("execute");
        requestAnimationFrame(() => {
          document.getElementById("execute")?.scrollIntoView({ behavior: "smooth", block: "start" });
        });
      }
    }
  }, [jobRunning, job]);

  const selectedRepo = repos.find((r) => r.id === selectedRepoId) ?? null;

  // Derived stage state — drives both lock state and stepper rail.
  const hasSpec = !specStreaming && spec.length > 0;
  const hasPlan = plan !== null && !planStreaming;
  const hasJob  = job !== null;
  const jobDone =
    job?.status === "completed" ||
    job?.status === "failed" ||
    job?.status === "cancelled";

  const railSteps: RailStep[] = [
    {
      id: "prompt",
      num: 1,
      label: "Prompt",
      ready: true,
      active: activeSection === "prompt",
      state: spec.length > 0 ? "done" : specStreaming ? "in-progress" : "pending",
    },
    {
      id: "spec",
      num: 2,
      label: "Spec",
      ready: spec.length > 0 || specStreaming,
      active: activeSection === "spec",
      state: hasPlan
        ? "done"
        : planStreaming
          ? "in-progress"
          : specStreaming
            ? "in-progress"
            : hasSpec
              ? "done"
              : "pending",
    },
    {
      id: "plan",
      num: 3,
      label: "Plan",
      ready: hasPlan || planStreaming,
      active: activeSection === "plan",
      state: hasJob
        ? "done"
        : planStreaming
          ? "in-progress"
          : hasPlan
            ? "done"
            : "pending",
    },
    {
      id: "execute",
      num: 4,
      label: "Execute",
      ready: hasJob || jobRunning,
      active: activeSection === "execute",
      state: jobDone
        ? job?.status === "failed"
          ? "failed"
          : "done"
        : jobRunning
          ? "in-progress"
          : "pending",
    },
  ];

  function jumpToSection(id: string) {
    document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function reset() {
    abortRef.current?.abort();
    abortRef.current = null;
    setStep("prompt");
    setSpec("");
    setSpecStreaming(false);
    setPlanRaw("");
    setPlanStreaming(false);
    setPlan(null);
    setJob(null);
    setJobRunning(false);
    setError(null);
    setEstimate(null);
    setProviderOverrides({});
    setModelOverrides({});
    setOpenPr(false);
    scrolledOnStepRef.current.clear();
    document.getElementById("prompt")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  async function handleIngest(path: string) {
    if (ingestingRepo) return;
    setIngestingRepo(true);
    try {
      const newRepo = await ingestRepo(path);
      setRepos((prev) => {
        const without = prev.filter((r) => r.id !== newRepo.id);
        return [...without, newRepo];
      });
      pollRef.current = setInterval(async () => {
        try {
          const updated = await listRepos();
          setRepos(updated);
          const repo = updated.find((r) => r.id === newRepo.id);
          if (repo && (repo.status === "ready" || repo.status === "failed")) {
            clearInterval(pollRef.current!);
            pollRef.current = null;
            setIngestingRepo(false);
          }
        } catch { /* ignore */ }
      }, 2000);
    } catch (err) {
      const msg = (err as Error).message;
      setError(msg);
      toast.error(`Ingest failed: ${msg}`);
      setIngestingRepo(false);
    }
  }

  async function runArchitect(prompt: string) {
    setError(null);
    setSpec("");
    setSpecStreaming(true);
    setStep("spec");
    scrolledOnStepRef.current.delete("spec"); // re-allow auto-scroll for a new spec

    const effectivePrompt = selectedRepoId
      ? `[REPO CONTEXT: repo_id=${selectedRepoId} — ingested codebase with ${selectedRepo?.symbol_count ?? 0} symbols]\n\n${prompt}`
      : prompt;

    const controller = new AbortController();
    abortRef.current = controller;
    try {
      for await (const chunk of streamAgentRun("architect", effectivePrompt, { signal: controller.signal })) {
        setSpec((prev) => prev + chunk);
      }
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        const msg = (err as Error).message;
        setError(msg);
        toast.error(`Architect failed: ${msg}`, {
          action: { label: "Retry", onAction: () => runArchitect(prompt) },
        });
      }
    } finally {
      setSpecStreaming(false);
      abortRef.current = null;
    }
  }

  async function runPlanner() {
    setError(null);
    setPlanRaw("");
    setPlan(null);
    setPlanStreaming(true);
    setStep("plan");
    scrolledOnStepRef.current.delete("plan");

    const controller = new AbortController();
    abortRef.current = controller;
    let buffer = "";
    try {
      for await (const chunk of streamAgentRun("planner", spec, { signal: controller.signal })) {
        buffer += chunk;
        setPlanRaw(buffer);
      }
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        const msg = (err as Error).message;
        setError(msg);
        toast.error(`Planner failed: ${msg}`, {
          action: { label: "Retry", onAction: runPlanner },
        });
      }
      setPlanStreaming(false);
      abortRef.current = null;
      return;
    }
    setPlanStreaming(false);
    abortRef.current = null;

    let parsed: unknown;
    try {
      parsed = JSON.parse(buffer);
    } catch {
      const msg = "Planner did not return valid JSON. Check the raw output below and re-run.";
      setError(msg);
      toast.error(msg);
      return;
    }
    try {
      const validated = await validatePlan(parsed, { spec, plannerModel: "claude-opus-4-7" });
      setPlan(validated);
      estimateCost(validated.plan).then(setEstimate).catch(() => {});
    } catch (err) {
      if (err instanceof PlanValidationError) {
        const msg = "Planner output failed validation. See the raw output below for details.";
        setError(msg);
        toast.error(msg);
      } else {
        const msg = (err as Error).message;
        setError(msg);
        toast.error(`Plan validation failed: ${msg}`);
      }
    }
  }

  async function handleTaskRetry(taskId: string, opts: RetryTaskOptions) {
    if (!job) return;
    setError(null);
    setJobRunning(true);

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await retryTask(job.job_id, taskId, opts);
      // Re-open SSE — the orchestrator will push fresh JobRun snapshots.
      for await (const snapshot of streamJobEvents(job.job_id, { signal: controller.signal })) {
        setJob(snapshot);
        if (
          snapshot.status === "completed" ||
          snapshot.status === "failed" ||
          snapshot.status === "cancelled"
        ) {
          listJobs().then(setHistory).catch(() => {});
          notifyJobTerminal(snapshot);
          break;
        }
      }
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        const msg = (err as Error).message;
        setError(msg);
        toast.error(`Retry failed: ${msg}`);
      }
    } finally {
      setJobRunning(false);
      abortRef.current = null;
    }
  }

  function notifyJobTerminal(snapshot: JobRun) {
    const jobUrl = `/app/jobs/${snapshot.job_id}`;
    if (snapshot.status === "completed") {
      toast.success("Job completed.", {
        action: { label: "Open job", onAction: () => window.open(jobUrl, "_self") },
      });
    } else if (snapshot.status === "failed") {
      toast.error("Job failed.", {
        action: { label: "Open job", onAction: () => window.open(jobUrl, "_self") },
      });
    }
  }

  async function executePlan() {
    if (!plan) return;
    setError(null);
    setJob(null);
    setJobRunning(true);
    setStep("execute");
    scrolledOnStepRef.current.delete("execute");

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const { job_id } = await startJob(plan.plan, spec, {
        agentProviderOverrides: providerOverrides,
        agentModelOverrides: modelOverrides,
        repoId: selectedRepoId ?? undefined,
        openPr,
        targetDir: targetDir || undefined,
      });

      for await (const snapshot of streamJobEvents(job_id, { signal: controller.signal })) {
        setJob(snapshot);
        if (snapshot.status === "completed" || snapshot.status === "failed" || snapshot.status === "cancelled") {
          listJobs().then(setHistory).catch(() => {});
          notifyJobTerminal(snapshot);
          break;
        }
      }
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        const msg = (err as Error).message;
        setError(msg);
        toast.error(`Execution failed: ${msg}`);
      }
    } finally {
      setJobRunning(false);
      abortRef.current = null;
    }
  }

  // ── Section status pills shown in section headers ──
  const promptStatus = specStreaming
    ? { label: "GENERATING", tone: "info" as const }
    : spec.length > 0
      ? { label: "DONE", tone: "success" as const }
      : undefined;
  const specStatus = specStreaming
    ? { label: "STREAMING", tone: "info" as const }
    : planStreaming
      ? { label: "PLANNING", tone: "info" as const }
      : hasPlan
        ? { label: "APPROVED", tone: "success" as const }
        : hasSpec
          ? { label: "READY", tone: "info" as const }
          : undefined;
  const planStatus = planStreaming
    ? { label: "STREAMING", tone: "info" as const }
    : jobRunning
      ? { label: "EXECUTING", tone: "info" as const }
      : hasJob
        ? { label: "APPROVED", tone: "success" as const }
        : hasPlan
          ? { label: "READY", tone: "info" as const }
          : undefined;
  const execStatus = jobRunning
    ? { label: "RUNNING", tone: "info" as const }
    : job?.status === "completed"
      ? { label: "COMPLETED", tone: "success" as const }
      : job?.status === "failed"
        ? { label: "FAILED", tone: "danger" as const }
        : hasPlan
          ? { label: "READY", tone: "info" as const }
          : undefined;

  return (
    <>
      {/* Top bar (sticky, always visible) */}
      <div className="sticky top-0 z-50 border-b border-[var(--ds-border-subtle)] bg-[color-mix(in_srgb,var(--ds-bg)_82%,transparent)] backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-5 py-3">
          <button
            type="button"
            onClick={() => jumpToSection("prompt")}
            className="flex items-center gap-2.5"
            title="Back to top"
          >
            <span className="grid h-7 w-7 place-items-center rounded-ds-sm bg-[var(--ds-accent)] text-[13px] font-bold text-[var(--ds-accent-text)]">
              s
            </span>
            <span className="text-[var(--ds-text-md)] font-semibold tracking-[-0.02em] text-[var(--ds-text)]">
              swarm
            </span>
          </button>
          <div className="flex items-center gap-2">
            {step !== "prompt" && (
              <button
                type="button"
                onClick={reset}
                className="inline-flex h-8 items-center rounded-ds-sm border border-[var(--ds-border)] bg-transparent px-3 text-[var(--ds-text-sm)] text-[var(--ds-text-secondary)] hover:bg-[var(--ds-surface-3)] hover:text-[var(--ds-text)] transition-colors"
                title="Start fresh"
              >
                ← Start fresh
              </button>
            )}
            <WorkspaceSwitcher />
            <Link
              href="/app/jobs"
              className="hidden sm:inline-flex h-8 items-center rounded-ds-sm px-3 text-[var(--ds-text-sm)] text-[var(--ds-text-secondary)] hover:bg-[var(--ds-surface-3)] hover:text-[var(--ds-text)] transition-colors"
              title="Past jobs"
            >
              Jobs
            </Link>
            <Link
              href="/app/settings"
              className="hidden sm:inline-flex h-8 items-center rounded-ds-sm px-3 text-[var(--ds-text-sm)] text-[var(--ds-text-secondary)] hover:bg-[var(--ds-surface-3)] hover:text-[var(--ds-text)] transition-colors"
              title="Settings"
            >
              Settings
            </Link>
          </div>
        </div>
      </div>

      {/* Sticky vertical stepper rail (desktop) */}
      <StepperRail steps={railSteps} onJump={jumpToSection} />

      {/* Main sections */}
      <main id="main-content" className="relative">
        {/* ── Stage 1: Prompt ── */}
        <SectionShell
          id="prompt"
          num={1}
          title="What are we building?"
          subtitle="Tell me what you have in mind. The more specific, the better the result — a rough sketch is fine too."
          unlocked={true}
          status={promptStatus}
        >
          <PromptForm disabled={specStreaming} onSubmit={runArchitect} />

          <div className="mt-2">
            <RepoSelector
              repos={repos}
              selectedRepoId={selectedRepoId}
              onSelect={setSelectedRepoId}
              onIngest={handleIngest}
              ingesting={ingestingRepo}
            />
          </div>

          {history.length > 0 && step === "prompt" && <JobHistory jobs={history} />}

          <div
            className="overflow-hidden rounded-ds border"
            style={{
              background: "var(--ds-surface-2)",
              borderColor: "var(--ds-border-subtle)",
            }}
          >
            <button
              type="button"
              onClick={() => setShowRegistry((v) => !v)}
              className="flex w-full items-center justify-between px-5 py-3.5 text-left transition-colors hover:bg-[var(--ds-surface-3)]"
              style={{
                background: "transparent",
                border: "none",
                cursor: "pointer",
              }}
            >
              <span>
                <span
                  className="font-medium"
                  style={{
                    fontSize: "var(--ds-text-sm)",
                    color: "var(--ds-text)",
                  }}
                >
                  Community agents
                </span>
                <span
                  className="ml-2"
                  style={{
                    fontSize: "var(--ds-text-xs)",
                    color: "var(--ds-text-tertiary)",
                  }}
                >
                  browse and install
                </span>
              </span>
              <span
                style={{
                  color: "var(--ds-text-tertiary)",
                  fontSize: "var(--ds-text-xs)",
                  transition: "transform 150ms ease",
                  transform: showRegistry ? "rotate(180deg)" : "rotate(0deg)",
                  display: "inline-block",
                }}
              >
                ▾
              </span>
            </button>
            {showRegistry && (
              <div
                style={{
                  borderTop: "1px solid var(--ds-border-subtle)",
                  padding: "14px 18px",
                }}
              >
                <RegistryBrowser installedAgents={agents} />
              </div>
            )}
          </div>
        </SectionShell>

        {/* ── Stage 2: Spec ── */}
        <SectionShell
          id="spec"
          num={2}
          title="Review the spec"
          subtitle="Here's what I'm thinking. Tweak anything you'd like, then I'll plan the work."
          unlocked={spec.length > 0 || specStreaming}
          lockedReason="Submit a prompt to generate a spec."
          status={specStatus}
        >
          <SpecEditor
            value={spec}
            onChange={setSpec}
            busy={planStreaming || jobRunning}
            streaming={specStreaming}
            onApprove={runPlanner}
            onReset={reset}
          />
          {error && step === "spec" && (
            <div
              className="pixel-box"
              style={{ borderColor: "var(--ds-danger)", padding: 12, fontSize: "var(--ds-text-sm)", color: "var(--ds-danger)" }}
            >
              ⚠ {error}
            </div>
          )}
        </SectionShell>

        {/* ── Stage 3: Plan ── */}
        <SectionShell
          id="plan"
          num={3}
          title="Review the plan"
          subtitle="Each step is assigned to the agent best suited for it. Reassign anything you'd like, then we'll get started."
          unlocked={hasPlan || planStreaming}
          lockedReason="Approve the spec to generate a task plan."
          status={planStatus}
        >
          <PlanView
            streaming={planStreaming}
            raw={planRaw}
            plan={plan}
            error={step === "plan" ? error : null}
            agents={agents}
            estimate={estimate}
            providerOverrides={providerOverrides}
            onProviderOverrideChange={setProviderOverrides}
            modelOverrides={modelOverrides}
            onModelOverrideChange={setModelOverrides}
            onPlanChange={setPlan}
            onExecute={hasPlan ? executePlan : undefined}
            executing={jobRunning}
          />
          {plan && selectedRepo?.url && (
            <label
              className="pixel-box-raised p-3 flex items-center gap-2"
              style={{ fontSize: "var(--ds-text-xs)", color: "var(--ds-text-tertiary)", cursor: "pointer" }}
            >
              <input
                type="checkbox"
                checked={openPr}
                onChange={(e) => setOpenPr(e.target.checked)}
                style={{ accentColor: "var(--blue-bright)", width: 14, height: 14 }}
              />
              OPEN GITHUB PR ON COMPLETION
            </label>
          )}
          {plan && !selectedRepoId && (
            <div
              className="pixel-box-raised p-3"
              style={{ fontSize: "var(--ds-text-xs)", color: "var(--ds-text-tertiary)" }}
            >
              <div className="flex items-center gap-2 mb-2">
                <span
                  className="badge"
                  style={{
                    fontSize: "var(--ds-text-xs)",
                    padding: "1px 6px",
                    background: "color-mix(in srgb, var(--ds-success) 18%, transparent)",
                    color: "var(--ds-success)",
                    border: "1px solid var(--ds-success)",
                  }}
                >
                  GREENFIELD
                </span>
                <span>
                  No repo connected — the orchestrator scaffolds a new project from scratch.
                </span>
              </div>
              <label className="flex items-center gap-2 mt-2">
                <span style={{ minWidth: 110 }}>TARGET DIRECTORY:</span>
                <input
                  type="text"
                  value={targetDir}
                  onChange={(e) => setTargetDir(e.target.value)}
                  placeholder={`(defaults to ${
                    typeof window !== "undefined" ? "$JOBS_DIR/<job_id>" : "scratch"
                  })`}
                  className="input-pixel flex-1"
                  style={{ fontSize: "var(--ds-text-sm)", fontFamily: "var(--font-mono)" }}
                />
              </label>
              <p style={{ fontSize: "var(--ds-text-xs)", opacity: 0.7, marginTop: 6 }}>
                Absolute path. Tip: <code>~/projects/my-new-thing</code> works
                (tildes are expanded server-side). Leave empty to write to a
                scratch directory you can browse from the job page later.
              </p>
            </div>
          )}
        </SectionShell>

        {/* ── Stage 4: Execute ── */}
        <SectionShell
          id="execute"
          num={4}
          title="Watch it come together"
          subtitle="The agents work in waves. Each one shows you what it's doing as it goes."
          unlocked={hasJob || jobRunning}
          lockedReason="Execute the plan to launch the swarm."
          status={execStatus}
        >
          <JobView
            job={job}
            running={jobRunning}
            error={error}
            agents={agents}
            onTaskRetry={handleTaskRetry}
          />
        </SectionShell>
      </main>
    </>
  );
}

function JobHistory({ jobs }: { jobs: JobRun[] }) {
  return (
    <div className="pixel-box overflow-hidden">
      <div className="pixel-titlebar">RECENT JOBS ({jobs.length})</div>
      <div className="p-4">
        <ul className="space-y-2">
          {jobs.slice(0, 10).map((j) => {
            const total = Object.keys(j.tasks).length;
            const done = Object.values(j.tasks).filter((t) => t.status === "completed").length;
            const statusClass =
              j.status === "completed" ? "badge-completed" :
              j.status === "failed"    ? "badge-failed"    :
              j.status === "running"   ? "badge-running"   :
              "badge-pending";
            return (
              <li key={j.job_id}>
                <Link
                  href={`/app/jobs/${j.job_id}`}
                  className="flex items-center justify-between gap-3 p-2 hover:opacity-100"
                  style={{
                    background: "var(--bg-deep)",
                    border: "1px solid var(--border-hi)",
                    fontSize: "var(--ds-text-xs)",
                  }}
                >
                  <div className="flex items-center gap-3">
                    <span className={cn(statusClass, "badge")} style={{ fontSize: "var(--ds-text-xs)", padding: "1px 6px" }}>
                      {j.status.toUpperCase()}
                    </span>
                    <span style={{ fontFamily: "var(--font-mono)", color: "var(--text-dim)" }}>{j.job_id}</span>
                    <span style={{ color: "var(--text-dim)" }}>{done}/{total}</span>
                  </div>
                  <span style={{ color: "var(--text-dim)", opacity: 0.7 }}>
                    {new Date(j.started_at).toLocaleString()}
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}
