"use client";

import { useEffect, useRef, useState } from "react";

import { cn } from "@/lib/utils";
import { PromptForm } from "@/components/PromptForm";
import { RepoSelector } from "@/components/RepoSelector";
import { RegistryBrowser } from "@/components/RegistryBrowser";
import { SettingsPanel } from "@/components/SettingsPanel";
import { SpecEditor } from "@/components/SpecEditor";
import { PlanView } from "@/components/PlanView";
import { JobView } from "@/components/JobView";
import {
  PlanValidationError,
  estimateCost,
  fetchAgents,
  ingestRepo,
  listJobs,
  listRepos,
  startJob,
  streamAgentRun,
  streamJobEvents,
  validatePlan,
  type AgentInfo,
  type CostEstimate,
  type JobRun,
  type RepoInfo,
  type ValidatedPlanResponse,
} from "@/lib/api";

type Step = "prompt" | "spec" | "plan" | "execute";

export default function Home() {
  const [step, setStep] = useState<Step>("prompt");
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
  const [repos, setRepos] = useState<RepoInfo[]>([]);
  const [selectedRepoId, setSelectedRepoId] = useState<string | null>(null);
  const [ingestingRepo, setIngestingRepo] = useState(false);
  const [openPr, setOpenPr] = useState(false);
  const [showRegistry, setShowRegistry] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    fetchAgents().then(setAgents).catch(() => {});
    listJobs().then(setHistory).catch(() => {});
    listRepos().then(setRepos).catch(() => {});
  }, []);

  const selectedRepo = repos.find((r) => r.id === selectedRepoId) ?? null;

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
    setOpenPr(false);
    // Do NOT reset selectedRepoId — user likely wants to keep their selection.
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
      // Poll every 2 s until status is ready or failed.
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
        } catch {
          // ignore transient fetch errors during polling
        }
      }, 2000);
    } catch (err) {
      setError((err as Error).message);
      setIngestingRepo(false);
    }
  }

  async function runArchitect(prompt: string) {
    setError(null);
    setSpec("");
    setSpecStreaming(true);
    setStep("spec");

    const selectedRepo = repos.find((r) => r.id === selectedRepoId) ?? null;
    const effectivePrompt = selectedRepoId
      ? `[REPO CONTEXT: repo_id=${selectedRepoId} — ingested codebase with ${selectedRepo?.symbol_count ?? 0} symbols]\n\n${prompt}`
      : prompt;

    const controller = new AbortController();
    abortRef.current = controller;
    try {
      for await (const chunk of streamAgentRun("architect", effectivePrompt, {
        signal: controller.signal,
      })) {
        setSpec((prev) => prev + chunk);
      }
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setError((err as Error).message);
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

    const controller = new AbortController();
    abortRef.current = controller;
    let buffer = "";
    try {
      for await (const chunk of streamAgentRun("planner", spec, {
        signal: controller.signal,
      })) {
        buffer += chunk;
        setPlanRaw(buffer);
      }
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setError((err as Error).message);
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
      setError(
        "Planner did not return valid JSON. Check the raw output below and re-run.",
      );
      return;
    }
    try {
      const validated = await validatePlan(parsed, {
        spec,
        plannerModel: "claude-opus-4-7",
      });
      setPlan(validated);
      // Fetch cost estimate in background — non-blocking.
      estimateCost(validated.plan).then(setEstimate).catch(() => {});
    } catch (err) {
      if (err instanceof PlanValidationError) {
        setError(
          "Planner output failed validation. See the raw output below for details.",
        );
      } else {
        setError((err as Error).message);
      }
    }
  }

  async function executePlan() {
    if (!plan) return;
    setError(null);
    setJob(null);
    setJobRunning(true);
    setStep("execute");

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      // Use the (potentially manually modified) plan state.
      const { job_id } = await startJob(
        plan.plan,
        spec,
        providerOverrides,
        selectedRepoId ?? undefined,
        openPr,
      );

      for await (const snapshot of streamJobEvents(job_id, {
        signal: controller.signal,
      })) {
        setJob(snapshot);
        if (
          snapshot.status === "completed" ||
          snapshot.status === "failed" ||
          snapshot.status === "cancelled"
        ) {
          // Refresh history when job finishes.
          listJobs().then(setHistory).catch(() => {});
          break;
        }
      }
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setError((err as Error).message);
      }
    } finally {
      setJobRunning(false);
      abortRef.current = null;
    }
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-4xl flex-col gap-6 p-6">
      <header className="space-y-1">
        <div className="flex items-start justify-between">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">swarm</h1>
            <p className="text-sm text-slate-500">
              Prompt → <code>architect</code> spec → <code>planner</code> DAG →
              execute with real-time progress.
            </p>
          </div>
          <SettingsPanel />
        </div>
        <Stepper current={step} />
      </header>

      {step === "prompt" && (
        <PromptForm disabled={specStreaming} onSubmit={runArchitect} />
      )}

      {(step === "spec" || step === "plan" || step === "execute") && (
        <SpecEditor
          value={spec}
          onChange={setSpec}
          busy={planStreaming || jobRunning}
          streaming={specStreaming}
          onApprove={runPlanner}
          onReset={reset}
        />
      )}

      {(step === "plan" || step === "execute") && (
        <>
          <PlanView
            streaming={planStreaming}
            raw={planRaw}
            plan={plan}
            error={step === "plan" ? error : null}
            agents={agents}
            estimate={estimate}
            providerOverrides={providerOverrides}
            onProviderOverrideChange={setProviderOverrides}
            onPlanChange={setPlan}
            onExecute={step === "plan" && plan ? executePlan : undefined}
            executing={jobRunning}
          />
          {plan && selectedRepo?.url && (
            <label className="flex items-center gap-2 text-sm text-slate-600">
              <input
                type="checkbox"
                checked={openPr}
                onChange={(e) => setOpenPr(e.target.checked)}
              />
              Open GitHub PR on completion
            </label>
          )}
        </>
      )}

      {step === "execute" && (
        <JobView job={job} running={jobRunning} error={error} agents={agents} />
      )}

      {error && step === "spec" && (
        <div className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {step === "prompt" && history.length > 0 && (
        <JobHistory jobs={history} />
      )}

      {step === "prompt" && (
        <section className="rounded-md border border-slate-200 bg-white">
          <button
            onClick={() => setShowRegistry((v) => !v)}
            className="flex w-full items-center justify-between px-4 py-3 text-sm font-medium text-slate-700 hover:bg-slate-50 transition-colors"
          >
            <span>Browse community agents</span>
            <span className="text-slate-400 select-none">{showRegistry ? "↑" : "↓"}</span>
          </button>
          {showRegistry && (
            <div className="border-t border-slate-100 px-4 py-3">
              <RegistryBrowser installedAgents={agents} />
            </div>
          )}
        </section>
      )}
    </main>
  );
}

function JobHistory({ jobs }: { jobs: JobRun[] }) {
  const STATUS_COLOR: Record<string, string> = {
    completed: "text-emerald-700 bg-emerald-50",
    failed: "text-red-700 bg-red-50",
    running: "text-blue-700 bg-blue-50",
    pending: "text-slate-600 bg-slate-100",
    cancelled: "text-slate-500 bg-slate-100",
  };
  return (
    <section className="rounded-md border border-slate-200 bg-white p-4">
      <h2 className="mb-3 text-sm font-medium text-slate-700">
        Recent jobs ({jobs.length})
      </h2>
      <ul className="space-y-2">
        {jobs.slice(0, 10).map((j) => {
          const total = Object.keys(j.tasks).length;
          const done = Object.values(j.tasks).filter(
            (t) => t.status === "completed",
          ).length;
          return (
            <li
              key={j.job_id}
              className="flex items-center justify-between rounded border border-slate-100 px-3 py-2 text-xs"
            >
              <div className="flex items-center gap-3">
                <span
                  className={cn(
                    "rounded-full px-2 py-0.5 font-medium capitalize",
                    STATUS_COLOR[j.status] ?? "text-slate-600 bg-slate-100",
                  )}
                >
                  {j.status}
                </span>
                <code className="text-slate-500">{j.job_id}</code>
                <span className="text-slate-400">
                  {done}/{total} tasks
                </span>
              </div>
              <span className="text-slate-400">
                {new Date(j.started_at).toLocaleString()}
              </span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function Stepper({ current }: { current: Step }) {
  const steps: { id: Step; label: string }[] = [
    { id: "prompt", label: "1. Prompt" },
    { id: "spec", label: "2. Spec" },
    { id: "plan", label: "3. Plan" },
    { id: "execute", label: "4. Execute" },
  ];
  const order: Step[] = ["prompt", "spec", "plan", "execute"];
  const currentIdx = order.indexOf(current);

  return (
    <ol className="flex items-center gap-2 text-xs text-slate-500">
      {steps.map((s, i) => {
        const reached = order.indexOf(s.id) <= currentIdx;
        return (
          <li
            key={s.id}
            className={reached ? "font-medium text-slate-900" : "text-slate-400"}
          >
            {s.label}
            {i < steps.length - 1 && (
              <span className="ml-2 text-slate-300">→</span>
            )}
          </li>
        );
      })}
    </ol>
  );
}
