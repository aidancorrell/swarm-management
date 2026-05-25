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
      setError((err as Error).message);
      setIngestingRepo(false);
    }
  }

  async function runArchitect(prompt: string) {
    setError(null);
    setSpec("");
    setSpecStreaming(true);
    setStep("spec");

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
      if ((err as Error).name !== "AbortError") setError((err as Error).message);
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
      for await (const chunk of streamAgentRun("planner", spec, { signal: controller.signal })) {
        buffer += chunk;
        setPlanRaw(buffer);
      }
    } catch (err) {
      if ((err as Error).name !== "AbortError") setError((err as Error).message);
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
      setError("Planner did not return valid JSON. Check the raw output below and re-run.");
      return;
    }
    try {
      const validated = await validatePlan(parsed, { spec, plannerModel: "claude-opus-4-7" });
      setPlan(validated);
      estimateCost(validated.plan).then(setEstimate).catch(() => {});
    } catch (err) {
      if (err instanceof PlanValidationError) {
        setError("Planner output failed validation. See the raw output below for details.");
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
      const { job_id } = await startJob(plan.plan, spec, providerOverrides, selectedRepoId ?? undefined, openPr);

      for await (const snapshot of streamJobEvents(job_id, { signal: controller.signal })) {
        setJob(snapshot);
        if (snapshot.status === "completed" || snapshot.status === "failed" || snapshot.status === "cancelled") {
          listJobs().then(setHistory).catch(() => {});
          break;
        }
      }
    } catch (err) {
      if ((err as Error).name !== "AbortError") setError((err as Error).message);
    } finally {
      setJobRunning(false);
      abortRef.current = null;
    }
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-4xl flex-col gap-6 p-4">
      {/* ── Title bar ── */}
      <header>
        <div
          className="pixel-box overflow-hidden"
          style={{ marginBottom: 0 }}
        >
          {/* GBA-style title chrome */}
          <div
            style={{
              background: "linear-gradient(180deg, #1a4a8a 0%, #0f3460 60%, #070b14 100%)",
              padding: "16px 20px 12px",
              borderBottom: "2px solid #070b14",
            }}
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <div
                  style={{
                    fontFamily: "'Press Start 2P', monospace",
                    fontSize: 18,
                    letterSpacing: "0.12em",
                    lineHeight: 1.3,
                  }}
                  className="text-glow-gold"
                >
                  ★ SWARM
                </div>
                <div style={{ fontFamily: "'VT323', monospace", fontSize: 14, color: "#4fc3f7", marginTop: 6, letterSpacing: "0.08em" }}>
                  PROMPT → ARCHITECT → PLANNER → EXECUTE
                </div>
              </div>
              <SettingsPanel />
            </div>
          </div>
          {/* Stepper */}
          <div style={{ padding: "8px 16px", background: "#0a1525", borderTop: "1px solid #1a2a4a" }}>
            <Stepper current={step} />
          </div>
        </div>

        {/* Repo selector */}
        <div className="mt-3">
          <RepoSelector
            repos={repos}
            selectedRepoId={selectedRepoId}
            onSelect={setSelectedRepoId}
            onIngest={handleIngest}
            ingesting={ingestingRepo}
          />
        </div>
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
            <label
              className="flex items-center gap-2 pixel-box-raised p-3"
              style={{ fontSize: 8, color: "#94a3b8", cursor: "pointer" }}
            >
              <input
                type="checkbox"
                checked={openPr}
                onChange={(e) => setOpenPr(e.target.checked)}
                style={{ accentColor: "#4fc3f7", width: 14, height: 14 }}
              />
              OPEN GITHUB PR ON COMPLETION
            </label>
          )}
        </>
      )}

      {step === "execute" && (
        <JobView job={job} running={jobRunning} error={error} agents={agents} />
      )}

      {error && step === "spec" && (
        <div
          className="pixel-box"
          style={{ borderColor: "#ef5350", fontSize: 8, color: "#ef5350", padding: 12 }}
        >
          ⚠ {error}
        </div>
      )}

      {step === "prompt" && history.length > 0 && (
        <JobHistory jobs={history} />
      )}

      {step === "prompt" && (
        <div className="pixel-box overflow-hidden">
          <button
            onClick={() => setShowRegistry((v) => !v)}
            className="flex w-full items-center justify-between px-4 py-3 transition-colors"
            style={{
              fontSize: 8,
              color: "#ffd700",
              letterSpacing: "0.08em",
              background: "transparent",
              border: "none",
              cursor: "pointer",
            }}
          >
            <span>▶ COMMUNITY AGENTS</span>
            <span style={{ color: "#4a6fa5" }}>{showRegistry ? "▲" : "▼"}</span>
          </button>
          {showRegistry && (
            <div style={{ borderTop: "1px solid #1a2a4a", padding: "12px 16px" }}>
              <RegistryBrowser installedAgents={agents} />
            </div>
          )}
        </div>
      )}
    </main>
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
              <li
                key={j.job_id}
                className="flex items-center justify-between gap-3 p-2"
                style={{
                  background: "#070b14",
                  border: "1px solid #1a2a4a",
                  fontSize: 7,
                }}
              >
                <div className="flex items-center gap-3">
                  <span className={cn(statusClass)} style={{ fontSize: 7, padding: "1px 6px" }}>
                    {j.status.toUpperCase()}
                  </span>
                  <span style={{ fontFamily: "monospace", color: "#4a6fa5" }}>{j.job_id}</span>
                  <span style={{ color: "#4a6fa5" }}>{done}/{total}</span>
                </div>
                <span style={{ color: "#2a4060" }}>
                  {new Date(j.started_at).toLocaleString()}
                </span>
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}

function Stepper({ current }: { current: Step }) {
  const steps: { id: Step; label: string }[] = [
    { id: "prompt",  label: "1.PROMPT"  },
    { id: "spec",    label: "2.SPEC"    },
    { id: "plan",    label: "3.PLAN"    },
    { id: "execute", label: "4.EXECUTE" },
  ];
  const order: Step[] = ["prompt", "spec", "plan", "execute"];
  const currentIdx = order.indexOf(current);

  return (
    <div className="pixel-stepper">
      {steps.map((s, i) => {
        const idx = order.indexOf(s.id);
        const isDone = idx < currentIdx;
        const isActive = idx === currentIdx;
        return (
          <div
            key={s.id}
            className={cn("pixel-step", isActive && "active", isDone && "done")}
          >
            {isDone ? "✓" : ""}{s.label}
          </div>
        );
      })}
    </div>
  );
}
