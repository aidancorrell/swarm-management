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

// Per-agent hues — earth-tone curated palette, mirroring globals.css
// agent identity tokens so spider charts and other agent visuals stay
// consistent across the app.
const AGENT_COLORS: Record<string, string> = {
  architect:        "#c8765a", // clay
  planner:          "#d4a574", // sand
  scaffolder:       "#c89b3c", // ochre
  "backend-coder":  "#7a9b5e", // sage
  "frontend-coder": "#b6664c", // burnt sienna
  tester:           "#6f8fa3", // slate-teal
  reviewer:         "#a1755a", // taupe
};

function agentColor(agentId: string): string {
  return AGENT_COLORS[agentId] ?? "#c8765a";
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
              "flex shrink-0 flex-col items-center rounded-ds border bg-[var(--ds-surface-2)] p-3 text-center",
              "transition-colors",
              isSelect && "cursor-pointer hover:bg-[var(--ds-surface-3)]",
              isSelected
                ? "border-[var(--ds-accent)] shadow-ds-sm"
                : "border-[var(--ds-border-subtle)]",
            )}
            style={{ minWidth: 124 }}
          >
            {hasAbilities ? (
              <SpiderGraph
                abilities={flat}
                size={104}
                color={color}
                selected={isSelected}
                onSelect={
                  isSelect && onSelect ? () => onSelect(agent.id) : undefined
                }
              />
            ) : (
              <div
                className="flex h-[104px] w-[104px] items-center justify-center"
                style={{
                  color: "var(--ds-text-tertiary)",
                  fontSize: 11,
                  fontFamily: "var(--ds-font-sans)",
                }}
              >
                No ability data
              </div>
            )}

            <p
              className="mt-2 max-w-[104px] truncate text-[11px] font-semibold tracking-[-0.01em]"
              style={{ color: "var(--ds-text)" }}
            >
              {agent.name || agent.id}
            </p>
            <p
              className="max-w-[104px] truncate text-[9px] uppercase tracking-[0.08em]"
              style={{ color: "var(--ds-text-tertiary)" }}
            >
              {agent.id}
            </p>
            <p
              className="mt-0.5 max-w-[104px] truncate font-mono text-[9px]"
              style={{ color: "var(--ds-text-tertiary)" }}
            >
              {agent.model.preferred}
            </p>
          </div>
        );
      })}
    </div>
  );
}
