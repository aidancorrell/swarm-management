"use client";

import { useState, useCallback } from "react";
import type {
  TaskNode,
  ValidatedPlanResponse,
  AgentInfo,
  CostEstimate,
} from "@/lib/api";
import { SpiderGraph, flattenAbilities } from "./SpiderGraph";
import { AgentSprite } from "./AgentSprite";
import { agentColor } from "@/lib/agent-colors";
import { PROVIDERS, modelsForProvider } from "@/lib/models";
import { Badge, Button, Card, Spinner, type BadgeProps } from "@/components/ui";
import { SkeletonRow } from "@/components/Skeleton";

/** Maps task complexity → ds Badge tone + human label. */
const COMPLEXITY: Record<TaskNode["complexity"], { tone: BadgeProps["tone"]; label: string }> = {
  small:  { tone: "success", label: "easy" },
  medium: { tone: "warning", label: "medium" },
  large:  { tone: "danger",  label: "complex" },
};

function hasMismatchWarning(task: TaskNode, agent: AgentInfo | undefined): boolean {
  if (!agent) return false;
  const title = task.title.toLowerCase();
  const flat = flattenAbilities(agent.abilities);
  const checks: Array<{ keywords: string[]; abilityKey: string }> = [
    { keywords: ["test", "testing", "spec"], abilityKey: "testing" },
    { keywords: ["backend", "api", "server"], abilityKey: "api_design" },
    { keywords: ["frontend", "ui", "component"], abilityKey: "ui" },
  ];
  for (const { keywords, abilityKey } of checks) {
    if (keywords.some((kw) => title.includes(kw))) {
      if ((flat[abilityKey] ?? 0) < 40) return true;
    }
  }
  return false;
}

type Mode = "auto" | "manual";

interface PlanViewProps {
  streaming: boolean;
  raw: string;
  plan: ValidatedPlanResponse | null;
  error: string | null;
  agents?: AgentInfo[];
  estimate?: CostEstimate | null;
  providerOverrides?: Record<string, string>;
  onProviderOverrideChange?: (overrides: Record<string, string>) => void;
  modelOverrides?: Record<string, string>;
  onModelOverrideChange?: (overrides: Record<string, string>) => void;
  onPlanChange?: (plan: ValidatedPlanResponse) => void;
  onExecute?: () => void;
  executing?: boolean;
}

export function PlanView({
  streaming,
  raw,
  plan,
  error,
  agents,
  estimate,
  providerOverrides = {},
  onProviderOverrideChange,
  modelOverrides = {},
  onModelOverrideChange,
  onPlanChange,
  onExecute,
  executing,
}: PlanViewProps) {
  const [mode, setMode] = useState<Mode>("auto");
  const [agentOverrides, setAgentOverrides] = useState<Record<string, string>>({});

  const handleAgentChange = useCallback(
    (taskId: string, newAgentId: string) => {
      setAgentOverrides((prev) => {
        const next = { ...prev, [taskId]: newAgentId };
        if (plan) {
          const original = plan.plan.dag.tasks.find((t) => t.id === taskId)?.agent_id;
          if (original === newAgentId) {
            const rest = { ...next };
            delete rest[taskId];
            return rest;
          }
        }
        return next;
      });

      if (plan && onPlanChange) {
        const updatedTasks = plan.plan.dag.tasks.map((t) =>
          t.id === taskId ? { ...t, agent_id: newAgentId } : t,
        );
        onPlanChange({ ...plan, plan: { ...plan.plan, dag: { tasks: updatedTasks } } });
      }
    },
    [plan, onPlanChange],
  );

  // ── Streaming state ────────────────────────────────────────────
  if (streaming) {
    return (
      <Card tone="raised" pad="none" className="overflow-hidden">
        <div className="flex items-center gap-2 border-b border-[var(--ds-border-subtle)] px-5 py-3 text-[var(--ds-text-sm)] font-medium text-[var(--ds-text)]">
          <Spinner size={14} />
          <span>Drafting the plan…</span>
        </div>
        {raw ? (
          <pre
            className="ds-tabular m-0 max-h-80 overflow-auto whitespace-pre-wrap break-words p-5 font-mono text-[12.5px] leading-relaxed text-[var(--ds-text-secondary)]"
            style={{ background: "var(--ds-surface-1)" }}
          >
            {raw}
          </pre>
        ) : (
          <div
            className="flex flex-col gap-3 p-5"
            style={{ background: "var(--ds-surface-1)" }}
            aria-label="Drafting the plan…"
          >
            <SkeletonRow width="48%" height="1.1rem" />
            <SkeletonRow width="80%" height="0.85rem" />
            <SkeletonRow width="68%" height="0.85rem" />
            <SkeletonRow width="40%" height="1rem" className="mt-2" />
            <SkeletonRow width="75%" height="0.85rem" />
            <SkeletonRow width="62%" height="0.85rem" />
            <SkeletonRow width="55%" height="0.85rem" />
          </div>
        )}
      </Card>
    );
  }

  // ── Error state ────────────────────────────────────────────────
  if (error) {
    return (
      <div className="space-y-3">
        <Card tone="raised" className="border-[var(--ds-danger)]">
          <p className="text-[var(--ds-text-sm)] text-[var(--ds-danger)]">
            <span className="font-medium">Couldn&apos;t produce a plan.</span>{" "}
            {error}
          </p>
        </Card>
        {raw ? (
          <details className="rounded-ds border border-[var(--ds-border-subtle)] bg-[var(--ds-surface-2)]">
            <summary
              className="cursor-pointer list-none px-5 py-3 text-[var(--ds-text-sm)] text-[var(--ds-text-secondary)] hover:text-[var(--ds-text)]"
            >
              View raw planner output
            </summary>
            <pre
              className="m-0 max-h-80 overflow-auto whitespace-pre-wrap break-words border-t border-[var(--ds-border-subtle)] p-5 font-mono text-[12px] leading-relaxed text-[var(--ds-text-tertiary)]"
              style={{ background: "var(--ds-surface-1)" }}
            >
              {raw}
            </pre>
          </details>
        ) : null}
      </div>
    );
  }

  if (!plan) return null;

  const tasks = plan.plan.dag.tasks;
  const taskById = new Map<string, TaskNode>(tasks.map((t) => [t.id, t]));
  const meta = plan.plan.meta;
  const blockedByUnknown = plan.unknown_agents.length > 0;
  const agentById = new Map<string, AgentInfo>((agents ?? []).map((a) => [a.id, a]));

  return (
    <section className="space-y-6">
      {/* ── Plan summary header ───────────────────────────────── */}
      <Card tone="raised" pad="none" className="overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--ds-border-subtle)] px-5 py-4">
          <div>
            <h3 className="text-[var(--ds-text-md)] font-semibold tracking-[-0.02em] text-[var(--ds-text)]">
              The plan
            </h3>
            <p className="mt-0.5 text-[var(--ds-text-sm)] text-[var(--ds-text-secondary)]">
              {tasks.length} task{tasks.length !== 1 ? "s" : ""} ·{" "}
              {plan.waves.length} wave{plan.waves.length !== 1 ? "s" : ""}
            </p>
          </div>
          <ModeToggle
            mode={mode}
            onChange={(m) => {
              setMode(m);
              if (m === "auto") setAgentOverrides({});
            }}
          />
        </div>

        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 px-5 py-3 text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
          <span className="font-mono">{meta.plan_id}</span>
          <span aria-hidden>·</span>
          <span>{new Date(meta.validated_at).toLocaleTimeString()}</span>
          {meta.planner_model ? (
            <>
              <span aria-hidden>·</span>
              <span className="font-mono">{meta.planner_model}</span>
            </>
          ) : null}
          {estimate ? (
            <>
              <span aria-hidden className="text-[var(--ds-border)]">|</span>
              <span
                className="ds-tabular text-[var(--ds-text-secondary)]"
                title={estimate.note}
              >
                ≈ ${estimate.total_cost_usd.toFixed(3)} ·{" "}
                {(estimate.total_input_tokens / 1000).toFixed(1)}k in ·{" "}
                {(estimate.total_output_tokens / 1000).toFixed(1)}k out
              </span>
            </>
          ) : null}
        </div>

        {blockedByUnknown ? (
          <p className="border-t border-[var(--ds-border-subtle)] bg-[var(--ds-warning-soft)] px-5 py-2.5 text-[var(--ds-text-xs)] text-[var(--ds-warning)]">
            {plan.unknown_agents.length} task
            {plan.unknown_agents.length !== 1 ? "s are" : " is"} assigned to
            agents I don&apos;t recognise — they&apos;ll fail. Switch to
            manual mode to reassign.
          </p>
        ) : null}
        {mode === "manual" && Object.keys(agentOverrides).length > 0 ? (
          <p className="border-t border-[var(--ds-border-subtle)] bg-[var(--ds-info-soft)] px-5 py-2.5 text-[var(--ds-text-xs)] text-[var(--ds-info)]">
            {Object.keys(agentOverrides).length} task
            {Object.keys(agentOverrides).length !== 1 ? "s" : ""} reassigned
            manually.
          </p>
        ) : null}
      </Card>

      {/* ── Waves ─────────────────────────────────────────────── */}
      <ol className="space-y-7">
        {plan.waves.map((waveIds, idx) => (
          <li key={idx} className="space-y-3">
            <WaveHeader index={idx} count={waveIds.length} />
            <div className="grid gap-3 md:grid-cols-2">
              {waveIds.map((tid) => {
                const t = taskById.get(tid);
                if (!t) return null;
                const unknown = plan.unknown_agents.includes(t.id);
                const effectiveAgentId = agentOverrides[t.id] ?? t.agent_id;
                const assignedAgent = agentById.get(effectiveAgentId);
                const mismatch =
                  mode === "manual" &&
                  t.id in agentOverrides &&
                  hasMismatchWarning(
                    { ...t, agent_id: effectiveAgentId },
                    assignedAgent,
                  );
                const taskAgentColor = agentColor(effectiveAgentId);
                const abilities = assignedAgent
                  ? flattenAbilities(assignedAgent.abilities)
                  : undefined;
                const cx = COMPLEXITY[t.complexity];

                return (
                  <TaskCard
                    key={t.id}
                    task={t}
                    unknown={unknown}
                    complexity={cx}
                    effectiveAgentId={effectiveAgentId}
                    assignedAgent={assignedAgent}
                    taskAgentColor={taskAgentColor}
                    abilities={abilities}
                    mode={mode}
                    mismatch={mismatch}
                    agents={agents ?? []}
                    providerOverrides={providerOverrides}
                    modelOverrides={modelOverrides}
                    onAgentChange={handleAgentChange}
                    onProviderOverrideChange={onProviderOverrideChange}
                    onModelOverrideChange={onModelOverrideChange}
                  />
                );
              })}
            </div>
          </li>
        ))}
      </ol>

      {/* ── Execute footer ────────────────────────────────────── */}
      {onExecute ? (
        <Card tone="raised" pad="md" className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-[var(--ds-text-sm)] font-medium text-[var(--ds-text)]">
              Ready when you are.
            </p>
            {blockedByUnknown ? (
              <p className="mt-0.5 text-[var(--ds-text-xs)] text-[var(--ds-warning)]">
                Tasks with unknown agents will fail; their dependents will be
                skipped.
              </p>
            ) : (
              <p className="mt-0.5 text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
                I&apos;ll run the plan wave-by-wave and show you progress as it
                goes.
              </p>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-3">
            {estimate && !executing ? (
              <span
                className="ds-tabular text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]"
                title={estimate.note}
              >
                ≈ ${estimate.total_cost_usd.toFixed(3)}
              </span>
            ) : null}
            <Button
              onClick={onExecute}
              disabled={executing}
              size="lg"
            >
              {executing ? (
                <>
                  <Spinner size={14} /> Running…
                </>
              ) : (
                "Run the plan"
              )}
            </Button>
          </div>
        </Card>
      ) : null}
    </section>
  );
}

// ───────────────────────────────────────────────────────────────────

function ModeToggle({
  mode,
  onChange,
}: {
  mode: Mode;
  onChange: (m: Mode) => void;
}) {
  return (
    <div
      role="tablist"
      aria-label="Plan mode"
      className="inline-flex rounded-ds-sm border border-[var(--ds-border)] p-0.5"
      style={{ background: "var(--ds-surface-1)" }}
    >
      {(["auto", "manual"] as Mode[]).map((m) => {
        const active = mode === m;
        return (
          <button
            key={m}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange(m)}
            className="rounded-ds-sm px-3 py-1 text-[12px] font-medium capitalize transition-colors"
            style={{
              background: active ? "var(--ds-accent)" : "transparent",
              color: active ? "var(--ds-accent-text)" : "var(--ds-text-secondary)",
              cursor: "pointer",
            }}
          >
            {m}
          </button>
        );
      })}
    </div>
  );
}

function WaveHeader({ index, count }: { index: number; count: number }) {
  return (
    <div className="flex items-center gap-3">
      <span
        className="font-mono text-[11px] font-medium uppercase tracking-[0.16em]"
        style={{ color: "var(--ds-accent)" }}
      >
        Wave {index + 1}
      </span>
      <span
        className="text-[var(--ds-text-xs)]"
        style={{ color: "var(--ds-text-tertiary)" }}
      >
        · {count} task{count !== 1 ? "s" : ""} in parallel
      </span>
      <span
        aria-hidden
        className="flex-1"
        style={{
          height: 1,
          background:
            "linear-gradient(to right, var(--ds-border-subtle), transparent)",
        }}
      />
    </div>
  );
}

// ───────────────────────────────────────────────────────────────────

interface TaskCardProps {
  task: TaskNode;
  unknown: boolean;
  complexity: { tone: BadgeProps["tone"]; label: string };
  effectiveAgentId: string;
  assignedAgent: AgentInfo | undefined;
  taskAgentColor: string;
  abilities?: Record<string, number>;
  mode: Mode;
  mismatch: boolean;
  agents: AgentInfo[];
  providerOverrides: Record<string, string>;
  modelOverrides: Record<string, string>;
  onAgentChange: (taskId: string, agentId: string) => void;
  onProviderOverrideChange?: (overrides: Record<string, string>) => void;
  onModelOverrideChange?: (overrides: Record<string, string>) => void;
}

function TaskCard({
  task: t,
  unknown,
  complexity,
  effectiveAgentId,
  assignedAgent,
  taskAgentColor,
  abilities,
  mode,
  mismatch,
  agents,
  providerOverrides,
  modelOverrides,
  onAgentChange,
  onProviderOverrideChange,
  onModelOverrideChange,
}: TaskCardProps) {
  const borderColor = unknown
    ? "var(--ds-warning)"
    : "var(--ds-border-subtle)";

  return (
    <Card
      tone="raised"
      pad="none"
      className="overflow-hidden"
      style={{ borderColor }}
    >
      {/* Strip: id + complexity */}
      <div className="flex items-center justify-between gap-3 border-b border-[var(--ds-border-subtle)] px-4 py-2.5">
        <span
          className="font-mono text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)] truncate"
          title={t.id}
        >
          {t.id}
        </span>
        <Badge tone={complexity.tone}>{complexity.label}</Badge>
      </div>

      <div className="space-y-4 p-4">
        <div>
          <h4
            className="text-[var(--ds-text-base)] font-semibold leading-snug tracking-[-0.01em] text-[var(--ds-text)]"
          >
            {t.title}
          </h4>
          {t.description ? (
            <p className="mt-1.5 text-[var(--ds-text-sm)] leading-relaxed text-[var(--ds-text-secondary)]">
              {t.description}
            </p>
          ) : null}
        </div>

        {/* Agent identity row */}
        <div className="flex items-start gap-3 rounded-ds-sm bg-[var(--ds-surface-1)] p-3">
          <AgentSprite agentId={effectiveAgentId} state="idle" size={36} />
          <div className="min-w-0 flex-1">
            {mode === "manual" && agents.length > 0 ? (
              <ManualAgentControls
                taskId={t.id}
                effectiveAgentId={effectiveAgentId}
                assignedAgent={assignedAgent}
                taskAgentColor={taskAgentColor}
                agents={agents}
                providerOverrides={providerOverrides}
                modelOverrides={modelOverrides}
                onAgentChange={onAgentChange}
                onProviderOverrideChange={onProviderOverrideChange}
                onModelOverrideChange={onModelOverrideChange}
              />
            ) : (
              <>
                <p
                  className="text-[var(--ds-text-sm)] font-medium"
                  style={{ color: unknown ? "var(--ds-warning)" : "var(--ds-text)" }}
                >
                  {effectiveAgentId}
                  {unknown ? " · unknown" : ""}
                </p>
                {assignedAgent?.model.preferred ? (
                  <p className="mt-0.5 font-mono text-[11px] text-[var(--ds-text-tertiary)]">
                    {assignedAgent.model.preferred}
                  </p>
                ) : null}
              </>
            )}
            {t.depends_on.length > 0 ? (
              <p className="mt-2 text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
                Depends on{" "}
                <span className="font-mono">{t.depends_on.join(", ")}</span>
              </p>
            ) : null}
            {mismatch ? (
              <p className="mt-2 text-[var(--ds-text-xs)] text-[var(--ds-warning)]">
                ⚠ Ability mismatch — this agent may not be a strong fit.
              </p>
            ) : null}
          </div>

          {/* Spider thumbnail — preserved per design contract */}
          {abilities && Object.keys(abilities).length >= 3 ? (
            <div className="shrink-0">
              <SpiderGraph
                abilities={abilities}
                size={68}
                color={taskAgentColor}
              />
            </div>
          ) : null}
        </div>

        {/* Deliverables — calm tag list, not terminal output */}
        {t.deliverables.length > 0 ? (
          <div>
            <p className="mb-1.5 text-[var(--ds-text-xs)] font-medium uppercase tracking-[0.08em] text-[var(--ds-text-tertiary)]">
              Deliverables
            </p>
            <ul className="flex flex-wrap gap-1.5">
              {t.deliverables.map((d) => (
                <li key={d}>
                  <code
                    className="ds-tabular inline-block rounded-ds-sm border px-2 py-0.5 font-mono text-[11.5px]"
                    style={{
                      background: "var(--ds-surface-1)",
                      borderColor: "var(--ds-border-subtle)",
                      color: "var(--ds-text-secondary)",
                    }}
                  >
                    {d}
                  </code>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </div>
    </Card>
  );
}

// ───────────────────────────────────────────────────────────────────

interface ManualAgentControlsProps {
  taskId: string;
  effectiveAgentId: string;
  assignedAgent: AgentInfo | undefined;
  taskAgentColor: string;
  agents: AgentInfo[];
  providerOverrides: Record<string, string>;
  modelOverrides: Record<string, string>;
  onAgentChange: (taskId: string, agentId: string) => void;
  onProviderOverrideChange?: (overrides: Record<string, string>) => void;
  onModelOverrideChange?: (overrides: Record<string, string>) => void;
}

function ManualAgentControls({
  taskId,
  effectiveAgentId,
  assignedAgent,
  taskAgentColor,
  agents,
  providerOverrides,
  modelOverrides,
  onAgentChange,
  onProviderOverrideChange,
  onModelOverrideChange,
}: ManualAgentControlsProps) {
  const effectiveProvider =
    providerOverrides[effectiveAgentId] ||
    assignedAgent?.model.provider ||
    "anthropic";
  const modelChoices = modelsForProvider(effectiveProvider);
  const knownAgentIds = new Set(agents.map((a) => a.id));

  const baseSelect: React.CSSProperties = {
    background: "var(--ds-surface-2)",
    color: "var(--ds-text)",
    border: "1px solid var(--ds-border)",
    borderRadius: "var(--ds-radius-sm)",
    padding: "5px 8px",
    width: "100%",
    fontFamily: "var(--ds-font-sans)",
    fontSize: 12,
    cursor: "pointer",
  };

  return (
    <div className="space-y-1.5">
      <select
        aria-label="Agent for this task"
        value={effectiveAgentId}
        onChange={(e) => onAgentChange(taskId, e.target.value)}
        style={{
          ...baseSelect,
          color: taskAgentColor,
          borderColor: "color-mix(in srgb, " + taskAgentColor + " 50%, transparent)",
        }}
      >
        {!knownAgentIds.has(effectiveAgentId) ? (
          <option value={effectiveAgentId}>{effectiveAgentId}</option>
        ) : null}
        {agents.map((a) => (
          <option key={a.id} value={a.id}>
            {a.id}
          </option>
        ))}
      </select>
      <select
        aria-label="Provider override"
        title="Provider override"
        value={providerOverrides[effectiveAgentId] ?? ""}
        onChange={(e) => {
          const v = e.target.value;
          const nextProv = { ...providerOverrides };
          if (v) nextProv[effectiveAgentId] = v;
          else delete nextProv[effectiveAgentId];
          onProviderOverrideChange?.(nextProv);

          const validModels = modelsForProvider(
            v || assignedAgent?.model.provider || undefined,
          );
          if (
            modelOverrides[effectiveAgentId] &&
            !validModels.includes(modelOverrides[effectiveAgentId])
          ) {
            const nextModel = { ...modelOverrides };
            delete nextModel[effectiveAgentId];
            onModelOverrideChange?.(nextModel);
          }
        }}
        style={baseSelect}
      >
        <option value="">Default provider</option>
        {PROVIDERS.map((p) => (
          <option key={p} value={p}>
            {p}
          </option>
        ))}
      </select>
      {modelChoices.length > 0 ? (
        <select
          aria-label="Model override"
          title="Model override"
          value={modelOverrides[effectiveAgentId] ?? ""}
          onChange={(e) => {
            const v = e.target.value;
            const next = { ...modelOverrides };
            if (v) next[effectiveAgentId] = v;
            else delete next[effectiveAgentId];
            onModelOverrideChange?.(next);
          }}
          style={baseSelect}
        >
          <option value="">
            Default {assignedAgent?.model.preferred ? `(${assignedAgent.model.preferred})` : ""}
          </option>
          {modelChoices.map((m) => (
            <option key={m} value={m}>
              {m}
            </option>
          ))}
        </select>
      ) : null}
    </div>
  );
}
