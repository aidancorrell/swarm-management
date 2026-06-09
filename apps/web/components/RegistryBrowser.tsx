"use client";

import { useEffect, useState } from "react";
import {
  fetchRegistry,
  installAgent,
  type AgentInfo,
  type RegistryAgent,
  type RegistryIndex,
} from "@/lib/api";
import { SkeletonList } from "@/components/Skeleton";
import { useToast } from "@/components/Toast";

interface RegistryBrowserProps {
  installedAgents?: AgentInfo[];
}

export function RegistryBrowser({ installedAgents = [] }: RegistryBrowserProps) {
  const toast = useToast();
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
      toast.success(`Installed ${agentId}.`);
    } catch (err) {
      setInstallStatus((prev) => ({ ...prev, [agentId]: "error" }));
      toast.error(`Failed to install ${agentId}: ${(err as Error).message}`, {
        action: { label: "Retry", onAction: () => handleInstall(agentId) },
      });
    } finally {
      setInstalling(null);
    }
  }

  if (loading) {
    return (
      <div className="py-2">
        <SkeletonList rows={4} rowHeight="3rem" gap="0.5rem" />
      </div>
    );
  }

  if (error) {
    return (
      <div
        className="rounded-ds-sm border p-3 text-[var(--ds-text-sm)]"
        style={{
          borderColor: "var(--ds-danger)",
          color: "var(--ds-danger)",
          background: "var(--ds-danger-soft)",
        }}
      >
        ⚠ Failed to load registry: {error}
      </div>
    );
  }

  if (!index || index.agents.length === 0) {
    return (
      <div style={{ fontSize: 8, color: "#4a6fa5", padding: "16px 0", textAlign: "center" }}>
        NO AGENTS IN REGISTRY.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div style={{ fontSize: 7, color: "#4a6fa5", letterSpacing: "0.08em" }}>
        REGISTRY v{index.version} — {index.agents.length} AGENT{index.agents.length !== 1 ? "S" : ""}
      </div>
      <ul style={{ borderTop: "1px solid #1a2a4a" }}>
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

function RegistryAgentRow({ agent, isInstalled, installStatus, installing, onInstall }: RowProps) {
  const COST_COLORS: Record<string, string> = {
    cheap:    "#66bb6a",
    standard: "var(--ds-info)",
    premium:  "#818cf8",
    local:    "#94a3b8",
  };
  const color = COST_COLORS[agent.cost_tier] ?? "#94a3b8";

  return (
    <li
      className="flex items-start justify-between gap-3 py-3"
      style={{ borderBottom: "1px solid #1a2a4a" }}
    >
      <div className="flex-1 space-y-1 min-w-0">
        <div className="flex items-center gap-2 flex-wrap">
          <span style={{ fontSize: 8, color: "#e2e8f0" }}>{agent.name}</span>
          <span style={{ fontSize: 7, color: "#4a6fa5" }}>v{agent.version}</span>
          <span style={{ fontSize: 7, color: "#4a6fa5" }}>by {agent.author}</span>
          <span
            style={{
              fontSize: 7,
              color,
              border: `1px solid ${color}`,
              padding: "1px 6px",
              background: "#070b14",
            }}
          >
            {agent.cost_tier.toUpperCase()}
          </span>
        </div>
        <p
          style={{
            fontFamily: "'VT323', monospace",
            fontSize: 14,
            color: "#94a3b8",
            overflow: "hidden",
            textOverflow: "ellipsis",
            whiteSpace: "nowrap",
          }}
        >
          {agent.description}
        </p>
        {agent.tags.length > 0 && (
          <div className="flex gap-1 flex-wrap">
            {agent.tags.map((tag) => (
              <span
                key={tag}
                style={{
                  fontSize: 7,
                  color: "#4a6fa5",
                  border: "1px solid #1a2a4a",
                  padding: "1px 5px",
                  background: "#070b14",
                }}
              >
                {tag}
              </span>
            ))}
          </div>
        )}
        {installStatus === "error" && (
          <p style={{ fontSize: 7, color: "#ef5350" }}>⚠ INSTALL FAILED</p>
        )}
      </div>

      <div className="shrink-0">
        {isInstalled ? (
          <span
            style={{
              fontSize: 7,
              color: "#66bb6a",
              border: "1px solid #66bb6a",
              padding: "2px 8px",
              background: "#0a1a0a",
            }}
          >
            ✓ INSTALLED
          </span>
        ) : (
          <button
            onClick={onInstall}
            disabled={installing}
            className="btn-pixel"
            style={{ fontSize: 7 }}
          >
            {installing ? "…" : "INSTALL"}
          </button>
        )}
      </div>
    </li>
  );
}
