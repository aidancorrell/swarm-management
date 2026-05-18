"use client";

import { useEffect, useRef, useState } from "react";

import { PromptForm } from "@/components/PromptForm";
import { SpecEditor } from "@/components/SpecEditor";
import { PlanView } from "@/components/PlanView";
import { JobView } from "@/components/JobView";
import {
  PlanValidationError,
  fetchAgents,
  startJob,
  streamAgentRun,
  streamJobEvents,
  validatePlan,
  type AgentInfo,
  type JobRun,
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
  const abortRef = useRef<AbortController | null>(null);

  // Fetch agents once on mount for roster + manual mode.
  useEffect(() => {
    fetchAgents()
      .then(setAgents)
      .catch(() => {
        // Agents fetch is best-effort; don't block the UI.
      });
  }, []);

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
  }

  async function runArchitect(prompt: string) {
    setError(null);
    setSpec("");
    setSpecStreaming(true);
    setStep("spec");

    const controller = new AbortController();
    abortRef.current = controller;
    try {
      for await (const chunk of streamAgentRun("architect", prompt, {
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
      const { job_id } = await startJob(plan.plan, spec);

      for await (const snapshot of streamJobEvents(job_id, {
        signal: controller.signal,
      })) {
        setJob(snapshot);
        if (
          snapshot.status === "completed" ||
          snapshot.status === "failed" ||
          snapshot.status === "cancelled"
        ) {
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
        <h1 className="text-2xl font-semibold tracking-tight">swarm</h1>
        <p className="text-sm text-slate-500">
          Prompt → <code>architect</code> spec → <code>planner</code> DAG →
          execute with real-time progress.
        </p>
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
        <PlanView
          streaming={planStreaming}
          raw={planRaw}
          plan={plan}
          error={step === "plan" ? error : null}
          agents={agents}
          onPlanChange={setPlan}
          onExecute={step === "plan" && plan ? executePlan : undefined}
          executing={jobRunning}
        />
      )}

      {step === "execute" && (
        <JobView job={job} running={jobRunning} error={error} agents={agents} />
      )}

      {error && step === "spec" && (
        <div className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
      )}
    </main>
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
