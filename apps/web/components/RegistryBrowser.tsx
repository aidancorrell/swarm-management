"use client";

import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";
import {
  fetchRegistry,
  installAgent,
  type AgentInfo,
  type RegistryAgent,
  type RegistryIndex,
} from "@/lib/api";

interface RegistryBrowserProps {
  /** Already-loaded agents so we can show "Installed" badges. */
  installedAgents?: AgentInfo[];
}

export function RegistryBrowser({ installedAgents = [] }: RegistryBrowserProps) {
  const [index, setIndex] = useState<RegistryIndex | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [installing, setInstalling] = useState<string | null>(null);
  const [installStatus, setInstallStatus] = useState<Record<string, "success" | "error">>({});

  const installedIds = new Set(installedAgents.map((a) => a.id));

  useEffect(() => {
    fetchRegistry()
      .then(setIndex)
      .catch((err) => setError((err as Error).message))
      .finally(() => setLoading(false));
  }, []);

  async function handleInstall(agentId: string) {
    if (installing) return;
    setInstalling(agentId);
    try {
      await installAgent(agentId);
      setInstallStatus((prev) => ({ ...prev, [agentId]: "success" }));
    } catch (err) {
      setInstallStatus((prev) => ({ ...prev, [agentId]: "error" }));
      console.error("install failed", err);
    } finally {
      setInstalling(null);
    }
  }

  if (loading) {
    return (
      <div className="py-4 text-center text-sm text-slate-500">
        Loading community registry...
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">
        Failed to load registry: {error}
      </div>
    );
  }

  if (!index || index.agents.length === 0) {
    return (
      <div className="py-4 text-center text-sm text-slate-500">
        No agents in the registry yet.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <p className="text-xs text-slate-500">
        Registry v{index.version} &mdash; {index.agents.length} agent
        {index.agents.length !== 1 ? "s" : ""}
      </p>
      <ul className="divide-y divide-slate-100">
        {index.agents.map((agent) => (
          <RegistryAgentRow
            key={agent.id}
            agent={agent}
            isInstalled={installedIds.has(agent.id) || installStatus[agent.id] === "success"}
            installStatus={installStatus[agent.id]}
            installing={installing === agent.id}
            onInstall={() => handleInstall(agent.id)}
          />
        ))}
      </ul>
    </div>
  );
}

interface RowProps {
  agent: RegistryAgent;
  isInstalled: boolean;
  installStatus?: "success" | "error";
  installing: boolean;
  onInstall: () => void;
}

function RegistryAgentRow({
  agent,
  isInstalled,
  installStatus,
  installing,
  onInstall,
}: RowProps) {
  const COST_COLOR: Record<string, string> = {
    cheap: "text-emerald-700 bg-emerald-50",
    standard: "text-blue-700 bg-blue-50",
    premium: "text-purple-700 bg-purple-50",
    local: "text-slate-600 bg-slate-100",
  };

  return (
    <li className="flex items-start justify-between gap-3 py-3">
      <div className="flex-1 space-y-1 min-w-0">
        <div className="flex items-center gap-2 flex-wrap">
          <span className="font-medium text-sm text-slate-900">{agent.name}</span>
          <span className="text-xs text-slate-400">v{agent.version}</span>
          <span className="text-xs text-slate-400">by {agent.author}</span>
          <span
            className={cn(
              "rounded-full px-2 py-0.5 text-xs font-medium",
              COST_COLOR[agent.cost_tier] ?? "text-slate-600 bg-slate-100",
            )}
          >
            {agent.cost_tier}
          </span>
        </div>
        <p className="text-xs text-slate-500 truncate">{agent.description}</p>
        {agent.tags.length > 0 && (
          <div className="flex gap-1 flex-wrap">
            {agent.tags.map((tag) => (
              <span
                key={tag}
                className="rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-500"
              >
                {tag}
              </span>
            ))}
          </div>
        )}
        {installStatus === "error" && (
          <p className="text-xs text-red-600">Install failed — check console for details.</p>
        )}
      </div>

      <div className="shrink-0">
        {isInstalled ? (
          <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700">
            Installed
          </span>
        ) : (
          <button
            onClick={onInstall}
            disabled={installing}
            className={cn(
              "rounded px-3 py-1 text-xs font-medium transition-colors",
              installing
                ? "bg-slate-100 text-slate-400 cursor-not-allowed"
                : "bg-blue-600 text-white hover:bg-blue-700",
            )}
          >
            {installing ? "Installing..." : "Install"}
          </button>
        )}
      </div>
    </li>
  );
}
