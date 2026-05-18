"use client";

import { cn } from "@/lib/utils";
import type { AgentInfo } from "@/lib/api";
import { SpiderGraph, flattenAbilities } from "./SpiderGraph";

interface AgentRosterProps {
  agents: AgentInfo[];
  selectedAgentId?: string;
  onSelect?: (agentId: string) => void;
  /** "view" = read-only display; "select" = clickable with selection ring */
  mode?: "view" | "select";
}

// Per-agent hues mirroring JobView so the colors stay consistent.
const AGENT_COLORS: Record<string, string> = {
  scaffolder: "#0ea5e9",
  "backend-coder": "#6366f1",
  "frontend-coder": "#ec4899",
  tester: "#10b981",
  reviewer: "#f59e0b",
  architect: "#8b5cf6",
  planner: "#64748b",
};

function agentColor(agentId: string): string {
  return AGENT_COLORS[agentId] ?? "#6366f1";
}

export function AgentRoster({
  agents,
  selectedAgentId,
  onSelect,
  mode = "view",
}: AgentRosterProps) {
  if (agents.length === 0) return null;

  const isSelect = mode === "select";

  return (
    <div
      className="flex gap-3 overflow-x-auto pb-2"
      role={isSelect ? "listbox" : "list"}
      aria-label="Agent roster"
    >
      {agents.map((agent) => {
        const flat = flattenAbilities(agent.abilities);
        const hasAbilities = Object.keys(flat).length >= 3;
        const color = agentColor(agent.id);
        const isSelected = agent.id === selectedAgentId;

        return (
          <div
            key={agent.id}
            role={isSelect ? "option" : "listitem"}
            aria-selected={isSelect ? isSelected : undefined}
            onClick={
              isSelect && onSelect ? () => onSelect(agent.id) : undefined
            }
            className={cn(
              "flex shrink-0 flex-col items-center rounded-lg border bg-white p-3 text-center",
              "transition-shadow",
              isSelect && "cursor-pointer hover:shadow-md",
              isSelected
                ? "border-indigo-400 shadow-md ring-2 ring-indigo-300"
                : "border-slate-100",
            )}
            style={{ minWidth: 120 }}
          >
            {hasAbilities ? (
              <SpiderGraph
                abilities={flat}
                size={100}
                color={color}
                selected={isSelected}
                onSelect={
                  isSelect && onSelect ? () => onSelect(agent.id) : undefined
                }
              />
            ) : (
              <div
                style={{
                  width: 100,
                  height: 100,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  color: "#94a3b8",
                  fontSize: 11,
                }}
              >
                No ability data
              </div>
            )}

            <p className="mt-1 max-w-[100px] truncate text-[10px] font-semibold uppercase tracking-wider text-slate-600">
              {agent.name || agent.id}
            </p>
            <p className="max-w-[100px] truncate text-[9px] text-slate-400">
              {agent.id}
            </p>
            <p className="mt-0.5 max-w-[100px] truncate text-[9px] text-slate-400">
              {agent.model.preferred}
            </p>
          </div>
        );
      })}
    </div>
  );
}
