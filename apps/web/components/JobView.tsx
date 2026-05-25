"use client";

import { cn } from "@/lib/utils";
import { downloadJobUrl } from "@/lib/api";
import type { AgentInfo, JobRun, TaskRun, TaskStatus } from "@/lib/api";
import { SpiderGraph, flattenAbilities } from "./SpiderGraph";
import { AgentSprite, type SpriteState } from "./AgentSprite";

const AGENT_COLORS: Record<string, string> = {
  scaffolder:      "#ffd700",
  "backend-coder": "#818cf8",
  "frontend-coder":"#f472b6",
  tester:          "#34d399",
  reviewer:        "#fbbf24",
  architect:       "#60a5fa",
  planner:         "#22d3ee",
};

const AGENT_ABILITIES: Record<string, Record<string, number>> = {
  scaffolder:      { python:80, typescript:80, go:70, rust:70, build_config:90, api_design:60, scaffolding:95, implementation:30 },
  "backend-coder": { python:95, typescript:75, api_design:90, database:85, auth:80, security:65, implementation:95, debugging:70 },
  "frontend-coder":{ typescript:95, ui:95, implementation:90, testing:55, python:20, auth:40, debugging:65, build_config:50 },
  tester:          { python:90, typescript:80, testing:95, debugging:75, database:55, api_design:50, security:50, build_config:60 },
  reviewer:        { python:90, typescript:85, security:85, auth:75, api_design:80, database:70, debugging:80, documentation:80 },
};

function taskStateToSprite(status: TaskStatus): SpriteState {
  if (status === "running")   return "working";
  if (status === "completed") return "done";
  if (status === "failed")    return "failed";
  if (status === "skipped")   return "failed";
  return "idle";
}

export function JobView({
  job,
  running,
  error,
  agents = [],
}: {
  job: JobRun | null;
  running: boolean;
  error: string | null;
  agents?: AgentInfo[];
}) {
  if (running && !job) {
    return (
      <div className="pixel-box p-6 text-center">
        <div className="pixel-titlebar mb-4">JOB STARTING</div>
        <div className="flex items-center justify-center gap-4">
          <span className="inline-block h-3 w-3 bg-[#4fc3f7] cursor-blink" />
          <span style={{ fontSize: 9, color: "#4fc3f7" }}>INITIALIZING SWARM…</span>
        </div>
      </div>
    );
  }

  if (error && !job) {
    return (
      <div className="pixel-box" style={{ borderColor: "#ef5350" }}>
        <div className="pixel-titlebar" style={{ background: "linear-gradient(90deg,#4a0a0a,#8b1a1a,#4a0a0a)" }}>
          ERROR
        </div>
        <div className="p-4" style={{ fontSize: 9, color: "#ef5350" }}>{error}</div>
      </div>
    );
  }

  if (!job) return null;

  const agentInfoById = new Map<string, AgentInfo>(agents.map((a) => [a.id, a]));
  const taskList: TaskRun[] = Object.values(job.tasks);
  const deployedAgentIds = [...new Set(taskList.map((t) => t.agent_id))];
  const completedCount = taskList.filter((t) => t.status === "completed").length;
  const total = taskList.length;
  const pct = total > 0 ? (completedCount / total) * 100 : 0;

  return (
    <section className="space-y-5">
      {/* ── Job header window ── */}
      <div className="pixel-box overflow-hidden">
        <div className="pixel-titlebar justify-between">
          <span>JOB STATUS</span>
          <span style={{
            fontSize: 8,
            color: job.status === "completed" ? "#66bb6a" : job.status === "failed" ? "#ef5350" : "#4fc3f7",
            letterSpacing: "0.1em",
          }}>
            {job.status.toUpperCase()}
          </span>
        </div>
        <div className="p-4 space-y-3">
          <div style={{ fontSize: 8, color: "#94a3b8", fontFamily: "monospace" }}>
            {job.job_id}
          </div>
          {/* Pixel progress bar */}
          <div className="space-y-1">
            <div className="pixel-progress-track">
              <div className="pixel-progress-fill" style={{ width: `${pct}%` }} />
            </div>
            <div style={{ fontSize: 7, color: "#94a3b8" }}>
              {completedCount}/{total} TASKS COMPLETE
            </div>
          </div>
          {job.workspace && (
            <div style={{ fontSize: 7, color: "#4a6fa5", fontFamily: "monospace", wordBreak: "break-all" }}>
              WORKSPACE: {job.workspace}
            </div>
          )}
          {job.pr_url && (
            <a
              href={job.pr_url}
              target="_blank"
              rel="noopener noreferrer"
              className="btn-pixel btn-pixel-green inline-block"
              style={{ fontSize: 7 }}
            >
              ▶ VIEW PR
            </a>
          )}
          {job.status === "completed" && job.job_id && (
            <a
              href={downloadJobUrl(job.job_id)}
              download
              className="btn-pixel inline-block ml-2"
              style={{ fontSize: 7 }}
            >
              ↓ DOWNLOAD ZIP
            </a>
          )}
        </div>
      </div>

      {/* ── Agent character roster ── */}
      {deployedAgentIds.length > 0 && (
        <div className="pixel-box overflow-hidden">
          <div className="pixel-titlebar">DEPLOYED AGENTS</div>
          <div className="p-4">
            <div className="flex flex-wrap gap-4">
              {deployedAgentIds.map((agentId) => {
                const liveAgent = agentInfoById.get(agentId);
                const abilities = liveAgent
                  ? flattenAbilities(liveAgent.abilities)
                  : AGENT_ABILITIES[agentId];
                const color = AGENT_COLORS[agentId] ?? "#6366f1";
                const agentTasks = taskList.filter((t) => t.agent_id === agentId);
                const runningTask = agentTasks.find((t) => t.status === "running");
                const anyRunning = !!runningTask;
                const anyFailed = agentTasks.some((t) => t.status === "failed");
                const allDone = agentTasks.every((t) => t.status === "completed");
                const spriteState = anyRunning ? "working" : anyFailed ? "failed" : allDone ? "done" : "idle";
                const currentAction = runningTask?.current_action ?? null;

                return (
                  <AgentCard
                    key={agentId}
                    agentId={agentId}
                    spriteState={spriteState}
                    currentAction={currentAction}
                    abilities={abilities}
                    color={color}
                    tasks={agentTasks}
                    modelName={liveAgent?.model.preferred ?? null}
                    isActive={anyRunning}
                  />
                );
              })}
            </div>
          </div>
        </div>
      )}

      {/* ── Task list ── */}
      <div className="pixel-box overflow-hidden">
        <div className="pixel-titlebar">TASK LOG</div>
        <div className="p-4">
          <ul className="space-y-3">
            {taskList.map((t) => (
              <TaskCard key={t.task_id} task={t} />
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}

function AgentCard({
  agentId,
  spriteState,
  currentAction,
  abilities,
  color,
  tasks,
  modelName,
  isActive,
}: {
  agentId: string;
  spriteState: SpriteState;
  currentAction: string | null;
  abilities: Record<string, number> | undefined;
  color: string;
  tasks: TaskRun[];
  modelName: string | null;
  isActive: boolean;
}) {
  const done = tasks.filter((t) => t.status === "completed").length;

  return (
    <div
      className="flex flex-col items-center gap-2 p-3"
      style={{
        background: "#0a1525",
        border: `2px solid ${isActive ? color : "#1a2a4a"}`,
        boxShadow: isActive ? `0 0 12px ${color}44, 2px 2px 0 #070b14` : "2px 2px 0 #070b14",
        transition: "border-color 0.3s, box-shadow 0.3s",
        minWidth: 96,
      }}
    >
      {/* Speech bubble */}
      <div style={{ minHeight: 28, display: "flex", alignItems: "flex-end" }}>
        {currentAction ? (
          <div className="speech-bubble">{currentAction}</div>
        ) : (
          <div style={{ height: 20 }} />
        )}
      </div>

      {/* Sprite */}
      <AgentSprite agentId={agentId} state={spriteState} size={64} />

      {/* Name */}
      <div style={{ fontSize: 7, color, letterSpacing: "0.06em", textTransform: "uppercase", textAlign: "center" }}>
        {agentId}
      </div>

      {/* Spider graph */}
      {abilities && Object.keys(abilities).length >= 3 && (
        <SpiderGraph abilities={abilities} size={90} color={color} />
      )}

      {modelName && (
        <div style={{ fontSize: 6, color: "#4a6fa5", fontFamily: "monospace" }}>{modelName}</div>
      )}
      <div style={{ fontSize: 7, color: "#4a6fa5" }}>
        {done}/{tasks.length} tasks
      </div>
    </div>
  );
}

const STATUS_BADGE: Record<TaskStatus, string> = {
  pending:   "badge-pending",
  running:   "badge-running",
  completed: "badge-completed",
  failed:    "badge-failed",
  skipped:   "badge-skipped",
};

function TaskCard({ task }: { task: TaskRun }) {
  const color = AGENT_COLORS[task.agent_id] ?? "#6366f1";

  return (
    <li
      className="p-3 space-y-2"
      style={{
        background: "#0a1525",
        border: `1px solid ${task.status === "running" ? "#4fc3f7" : "#1a2a4a"}`,
        boxShadow: "2px 2px 0 #070b14",
      }}
    >
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2">
          <AgentSprite agentId={task.agent_id} state={taskStateToSprite(task.status)} size={24} />
          <div>
            <div style={{ fontSize: 8, color, fontFamily: "monospace" }}>{task.task_id}</div>
            <div style={{ fontSize: 7, color: "#4a6fa5" }}>{task.agent_id}</div>
          </div>
        </div>
        <span
          className={STATUS_BADGE[task.status]}
          style={{ fontSize: 7, padding: "2px 8px", letterSpacing: "0.08em" }}
        >
          {task.status === "running" && task.current_action
            ? task.current_action
            : task.status.toUpperCase()}
        </span>
      </div>

      {task.error && (
        <div style={{ fontSize: 8, color: "#ef5350", fontFamily: "monospace" }}>
          ⚠ {task.error}
        </div>
      )}

      {task.tool_calls.length > 0 && (
        <details style={{ fontSize: 8 }}>
          <summary style={{ cursor: "pointer", color: "#4a6fa5", letterSpacing: "0.06em" }}>
            ▶ {task.tool_calls.length} TOOL CALLS · {task.iterations} TURNS
          </summary>
          <ul className="mt-2 space-y-1 pl-3">
            {task.tool_calls.map((tc, i) => (
              <li key={i} style={{ fontFamily: "monospace", fontSize: 8, color: "#94a3b8" }}>
                <span style={{ color: "#4fc3f7" }}>{tc.name}</span>
                {tc.error ? (
                  <span style={{ color: "#ef5350" }}> ⚠ {tc.error}</span>
                ) : (
                  <span style={{ color: "#4a6fa5" }}> {tc.duration_ms}ms</span>
                )}
              </li>
            ))}
          </ul>
        </details>
      )}

      {task.output && (
        <details style={{ fontSize: 8 }}>
          <summary style={{ cursor: "pointer", color: "#4a6fa5", letterSpacing: "0.06em" }}>
            ▶ AGENT OUTPUT
          </summary>
          <pre
            className="mt-2 whitespace-pre-wrap break-words p-2"
            style={{
              fontFamily: "'VT323', monospace",
              fontSize: 14,
              color: "#94a3b8",
              background: "#070b14",
              border: "1px solid #1a2a4a",
              lineHeight: 1.4,
            }}
          >
            {task.output}
          </pre>
        </details>
      )}
    </li>
  );
}
