"use client";

import { useState, useCallback } from "react";
import type { TaskNode, ValidatedPlanResponse, AgentInfo, CostEstimate } from "@/lib/api";
import { SpiderGraph, flattenAbilities } from "./SpiderGraph";
import { AgentSprite } from "./AgentSprite";
import { agentColor } from "@/lib/agent-colors";
import { PROVIDERS, modelsForProvider } from "@/lib/models";

const COMPLEXITY_BADGE: Record<TaskNode["complexity"], { bg: string; color: string; label: string }> = {
  small:  { bg: "#0a2a0a", color: "#66bb6a", label: "EASY" },
  medium: { bg: "#2a1a00", color: "#ffb300", label: "MED"  },
  large:  { bg: "#2a0a0a", color: "#ef5350", label: "HARD" },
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
}: {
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
}) {
  const [mode, setMode] = useState<Mode>("auto");
  const [agentOverrides, setAgentOverrides] = useState<Record<string, string>>({});

  const handleAgentChange = useCallback(
    (taskId: string, newAgentId: string) => {
      setAgentOverrides((prev) => {
        const next = { ...prev, [taskId]: newAgentId };
        if (plan) {
          const original = plan.plan.dag.tasks.find((t) => t.id === taskId)?.agent_id;
          if (original === newAgentId) {
            // eslint-disable-next-line @typescript-eslint/no-unused-vars
            const { [taskId]: _, ...rest } = next;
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

  if (streaming) {
    return (
      <div className="pixel-box overflow-hidden">
        <div className="pixel-titlebar">
          PLANNER <span className="cursor-blink" style={{ marginLeft: 8 }}>█</span> STREAMING…
        </div>
        <div className="p-4">
          <pre
            className="pixel-box-sunken"
            style={{
              fontFamily: "'VT323', monospace",
              fontSize: 13,
              color: "#4fc3f7",
              padding: 12,
              maxHeight: 320,
              overflow: "auto",
              whiteSpace: "pre-wrap",
              wordBreak: "break-word",
              lineHeight: 1.4,
            }}
          >
            {raw || "…"}
          </pre>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="space-y-3">
        <div className="pixel-box" style={{ borderColor: "#ef5350", padding: 12, fontSize: 8, color: "#ef5350" }}>
          ⚠ {error}
        </div>
        {raw && (
          <details className="pixel-box overflow-hidden">
            <summary
              className="pixel-titlebar"
              style={{ cursor: "pointer", listStyle: "none" }}
            >
              ▶ RAW PLANNER OUTPUT
            </summary>
            <pre
              style={{
                fontFamily: "'VT323', monospace",
                fontSize: 13,
                color: "#94a3b8",
                padding: 12,
                maxHeight: 320,
                overflow: "auto",
                whiteSpace: "pre-wrap",
                wordBreak: "break-word",
              }}
            >
              {raw}
            </pre>
          </details>
        )}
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
    <section className="space-y-4">
      {/* Plan header */}
      <div className="pixel-box overflow-hidden">
        <div className="pixel-titlebar justify-between">
          <span>MISSION PLAN — {tasks.length} TASKS · {plan.waves.length} WAVE{plan.waves.length !== 1 ? "S" : ""}</span>
          <div className="flex gap-1">
            {(["auto", "manual"] as Mode[]).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => {
                  setMode(m);
                  if (m === "auto") setAgentOverrides({});
                }}
                style={{
                  fontFamily: "'Press Start 2P', monospace",
                  fontSize: 6,
                  padding: "3px 8px",
                  background: mode === m ? "#ffd700" : "transparent",
                  color: mode === m ? "#070b14" : "#4a6fa5",
                  border: `1px solid ${mode === m ? "#ffd700" : "#1a2a4a"}`,
                  cursor: "pointer",
                  letterSpacing: "0.06em",
                }}
              >
                {m.toUpperCase()}
              </button>
            ))}
          </div>
        </div>

        <div className="p-4 space-y-2">
          <div style={{ fontSize: 7, color: "#4a6fa5", fontFamily: "monospace" }}>
            {meta.plan_id} · {new Date(meta.validated_at).toLocaleTimeString()}
            {meta.planner_model && ` · ${meta.planner_model}`}
          </div>

          {blockedByUnknown && (
            <div style={{ fontSize: 7, color: "#ffb300" }}>
              ⚠ {plan.unknown_agents.length} TASK{plan.unknown_agents.length !== 1 ? "S" : ""} ASSIGNED TO UNKNOWN AGENTS
            </div>
          )}
          {mode === "manual" && Object.keys(agentOverrides).length > 0 && (
            <div style={{ fontSize: 7, color: "#4fc3f7" }}>
              ★ {Object.keys(agentOverrides).length} TASK{Object.keys(agentOverrides).length !== 1 ? "S" : ""} REASSIGNED MANUALLY
            </div>
          )}
        </div>
      </div>

      {/* Cost summary (visible during plan review) */}
      {estimate && !executing && (
        <div
          className="flex items-center gap-3 flex-wrap"
          style={{ fontSize: 7, color: "var(--text-dim)" }}
        >
          <span style={{ letterSpacing: "0.08em" }}>ESTIMATED COST:</span>
          <span
            style={{
              color: "var(--gold)",
              padding: "4px 10px",
              background: "color-mix(in srgb, var(--gold) 10%, transparent)",
              border: "1px solid var(--gold-dim)",
              boxShadow: "2px 2px 0 var(--border-lo)",
            }}
            title={estimate.note}
          >
            ~${estimate.total_cost_usd.toFixed(3)} · {(estimate.total_input_tokens / 1000).toFixed(0)}k↑ {(estimate.total_output_tokens / 1000).toFixed(0)}k↓
          </span>
        </div>
      )}

      {/* Wave list */}
      <ol className="space-y-4">
        {plan.waves.map((waveIds, idx) => (
          <li key={idx}>
            <div className="wave-label">WAVE {idx + 1}</div>
            <div className="grid gap-3 sm:grid-cols-2">
              {waveIds.map((tid) => {
                const t = taskById.get(tid);
                if (!t) return null;
                const unknown = plan.unknown_agents.includes(t.id);
                const effectiveAgentId = agentOverrides[t.id] ?? t.agent_id;
                const assignedAgent = agentById.get(effectiveAgentId);
                const mismatch = mode === "manual" && t.id in agentOverrides && hasMismatchWarning({ ...t, agent_id: effectiveAgentId }, assignedAgent);
                const taskAgentColor = agentColor(effectiveAgentId);
                const abilities = assignedAgent ? flattenAbilities(assignedAgent.abilities) : undefined;
                const complexity = COMPLEXITY_BADGE[t.complexity];

                return (
                  <div
                    key={t.id}
                    style={{
                      background: "var(--bg-card)",
                      border: `2px solid ${unknown ? "var(--amber)" : "var(--border-hi)"}`,
                      boxShadow: "2px 2px 0 var(--border-lo)",
                    }}
                  >
                    {/* Card title bar */}
                    <div
                      style={{
                        background: "var(--bg-deep)",
                        borderBottom: `1px solid ${unknown ? "var(--amber)" : "var(--border-hi)"}`,
                        padding: "6px 10px",
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        gap: 8,
                      }}
                    >
                      <span style={{ fontFamily: "var(--font-mono)", fontSize: 8, color: "var(--text-dim)" }}>{t.id}</span>
                      <span
                        style={{
                          fontSize: 7,
                          padding: "2px 6px",
                          background: complexity.bg,
                          color: complexity.color,
                          border: `1px solid ${complexity.color}`,
                        }}
                      >
                        {complexity.label}
                      </span>
                    </div>

                    <div className="p-3 space-y-3">
                      <div>
                        <div style={{ fontSize: 8, color: "var(--text-main)", marginBottom: 4 }}>{t.title}</div>
                        <div style={{ fontFamily: "var(--font-mono)", fontSize: 13, color: "var(--text-dim)", lineHeight: 1.4 }}>
                          {t.description}
                        </div>
                      </div>

                      {/* Agent + spidergraph row */}
                      <div className="flex items-center gap-3">
                        <AgentSprite agentId={effectiveAgentId} state="idle" size={40} />
                        <div className="flex-1">
                          {mode === "manual" && agents && agents.length > 0 ? (
                            <div className="space-y-1">
                              <select
                                value={effectiveAgentId}
                                onChange={(e) => handleAgentChange(t.id, e.target.value)}
                                style={{
                                  fontFamily: "var(--font-heading)",
                                  fontSize: 7,
                                  background: "var(--bg-deep)",
                                  color: taskAgentColor,
                                  border: `1px solid ${taskAgentColor}`,
                                  padding: "3px 6px",
                                  width: "100%",
                                  cursor: "pointer",
                                }}
                              >
                                {!agents.find((a) => a.id === t.agent_id) && (
                                  <option value={t.agent_id}>{t.agent_id}</option>
                                )}
                                {agents.map((a) => (
                                  <option key={a.id} value={a.id}>{a.id}</option>
                                ))}
                              </select>
                              <select
                                value={providerOverrides[effectiveAgentId] ?? ""}
                                onChange={(e) => {
                                  const v = e.target.value;
                                  const nextProv = { ...providerOverrides };
                                  if (v) nextProv[effectiveAgentId] = v; else delete nextProv[effectiveAgentId];
                                  onProviderOverrideChange?.(nextProv);
                                  // Reset model override if it doesn't fit the new provider
                                  const validModels = modelsForProvider(v || assignedAgent?.model.provider || undefined);
                                  if (
                                    modelOverrides[effectiveAgentId] &&
                                    !validModels.includes(modelOverrides[effectiveAgentId])
                                  ) {
                                    const nextModel = { ...modelOverrides };
                                    delete nextModel[effectiveAgentId];
                                    onModelOverrideChange?.(nextModel);
                                  }
                                }}
                                style={{
                                  fontFamily: "var(--font-heading)",
                                  fontSize: 6,
                                  background: "var(--bg-deep)",
                                  color: "var(--text-dim)",
                                  border: "1px solid var(--border-hi)",
                                  padding: "2px 6px",
                                  width: "100%",
                                  cursor: "pointer",
                                }}
                                title="Provider override"
                              >
                                <option value="">DEFAULT PROVIDER</option>
                                {PROVIDERS.map((p) => (
                                  <option key={p} value={p}>{p.toUpperCase()}</option>
                                ))}
                              </select>
                              {(() => {
                                const effectiveProvider =
                                  providerOverrides[effectiveAgentId] ||
                                  assignedAgent?.model.provider ||
                                  "anthropic";
                                const modelChoices = modelsForProvider(effectiveProvider);
                                if (modelChoices.length === 0) return null;
                                return (
                                  <select
                                    value={modelOverrides[effectiveAgentId] ?? ""}
                                    onChange={(e) => {
                                      const v = e.target.value;
                                      const next = { ...modelOverrides };
                                      if (v) next[effectiveAgentId] = v;
                                      else delete next[effectiveAgentId];
                                      onModelOverrideChange?.(next);
                                    }}
                                    style={{
                                      fontFamily: "var(--font-heading)",
                                      fontSize: 6,
                                      background: "var(--bg-deep)",
                                      color: "var(--text-dim)",
                                      border: "1px solid var(--border-hi)",
                                      padding: "2px 6px",
                                      width: "100%",
                                      cursor: "pointer",
                                    }}
                                    title="Model override"
                                  >
                                    <option value="">
                                      DEFAULT ({assignedAgent?.model.preferred ?? "—"})
                                    </option>
                                    {modelChoices.map((m) => (
                                      <option key={m} value={m}>{m}</option>
                                    ))}
                                  </select>
                                );
                              })()}
                              {mismatch && (
                                <div style={{ fontSize: 7, color: "var(--amber)" }}>⚠ ABILITY MISMATCH</div>
                              )}
                            </div>
                          ) : (
                            <div
                              style={{
                                fontSize: 7,
                                color: taskAgentColor,
                                padding: "3px 6px",
                                background: "var(--bg-deep)",
                                border: `1px solid ${unknown ? "var(--amber)" : taskAgentColor}`,
                                display: "inline-block",
                              }}
                            >
                              {t.agent_id}{unknown && " ⚠"}
                            </div>
                          )}
                          {t.depends_on.length > 0 && (
                            <div style={{ fontSize: 7, color: "var(--text-dim)", marginTop: 4 }}>
                              ← {t.depends_on.join(", ")}
                            </div>
                          )}
                        </div>
                        {/* Mini spidergraph */}
                        {abilities && Object.keys(abilities).length >= 3 && (
                          <SpiderGraph abilities={abilities} size={70} color={taskAgentColor} />
                        )}
                      </div>

                      {t.deliverables.length > 0 && (
                        <ul style={{ paddingLeft: 12 }}>
                          {t.deliverables.map((d) => (
                            <li key={d} style={{ fontFamily: "monospace", fontSize: 8, color: "#4a6fa5", listStyle: "none" }}>
                              <span style={{ color: "#ffd700" }}>▸ </span>
                              <code style={{ color: "#34d399" }}>{d}</code>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </li>
        ))}
      </ol>

      {/* Execute button — at the bottom, where you naturally end up after reviewing */}
      {onExecute && (
        <div className="pixel-box-raised p-5 space-y-3" style={{ marginTop: 8 }}>
          <div className="flex items-center gap-3 flex-wrap">
            <button
              type="button"
              onClick={onExecute}
              disabled={executing}
              className="btn-pixel btn-pixel-green"
              style={{ fontSize: "0.85em", padding: "10px 22px" }}
            >
              {executing ? (
                <span className="flex items-center gap-2">
                  <span className="cursor-blink">█</span> RUNNING…
                </span>
              ) : (
                "▶▶ EXECUTE PLAN"
              )}
            </button>
            {estimate && !executing && (
              <div
                style={{
                  fontSize: 7,
                  color: "var(--gold)",
                  padding: "4px 10px",
                  background: "color-mix(in srgb, var(--gold) 10%, transparent)",
                  border: "1px solid var(--gold-dim)",
                  boxShadow: "2px 2px 0 var(--border-lo)",
                }}
                title={estimate.note}
              >
                ~${estimate.total_cost_usd.toFixed(3)} · {(estimate.total_input_tokens / 1000).toFixed(0)}k↑ {(estimate.total_output_tokens / 1000).toFixed(0)}k↓
              </div>
            )}
          </div>
          {blockedByUnknown && (
            <div style={{ fontSize: 7, color: "var(--amber)" }}>
              ⚠ TASKS WITH UNKNOWN AGENTS WILL FAIL; THEIR DEPENDENTS WILL BE SKIPPED.
            </div>
          )}
        </div>
      )}
    </section>
  );
}
