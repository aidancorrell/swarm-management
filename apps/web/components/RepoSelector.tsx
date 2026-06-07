"use client";

import { useState } from "react";
import type { RepoInfo } from "@/lib/api";

interface RepoSelectorProps {
  repos: RepoInfo[];
  selectedRepoId: string | null;
  onSelect: (id: string | null) => void;
  onIngest: (path: string) => void;
  ingesting?: boolean;
}

const STATUS_COLOR: Record<string, string> = {
  pending:   "var(--ds-text-tertiary)",
  ingesting: "var(--ds-info)",
  ready:     "var(--ds-success)",
  failed:    "var(--ds-danger)",
};

export function RepoSelector({
  repos,
  selectedRepoId,
  onSelect,
  onIngest,
  ingesting = false,
}: RepoSelectorProps) {
  const [pathInput, setPathInput] = useState("");

  function handleIngest() {
    const trimmed = pathInput.trim();
    if (!trimmed) return;
    onIngest(trimmed);
    setPathInput("");
  }

  return (
    <div className="pixel-box-raised p-4 space-y-3">
      <div>
        <p
          className="font-medium"
          style={{
            fontSize: "var(--ds-text-sm)",
            color: "var(--ds-text)",
          }}
        >
          Working on an existing repo?
        </p>
        <p
          className="mt-0.5"
          style={{
            fontSize: "var(--ds-text-xs)",
            color: "var(--ds-text-tertiary)",
          }}
        >
          Optional — point me at a local path and I&apos;ll use it as context.
        </p>
      </div>

      {/* Ingest input */}
      <div className="flex gap-2">
        <input
          type="text"
          className="input-pixel flex-1"
          style={{ fontSize: 12, fontFamily: "var(--ds-font-mono)", padding: "6px 10px" }}
          placeholder="/path/to/local/repo"
          value={pathInput}
          onChange={(e) => setPathInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && handleIngest()}
          disabled={ingesting}
        />
        <button
          type="button"
          onClick={handleIngest}
          disabled={ingesting || !pathInput.trim()}
          className="btn-pixel"
          style={{ fontSize: 7, whiteSpace: "nowrap" }}
        >
          {ingesting ? <span className="cursor-blink">█</span> : "INGEST"}
        </button>
      </div>

      {/* Repo list */}
      <ul className="space-y-1" style={{ maxHeight: 200, overflowY: "auto" }}>
        <li>
          <button
            type="button"
            onClick={() => onSelect(null)}
            style={{
              width: "100%",
              textAlign: "left",
              padding: "6px 10px",
              background: selectedRepoId === null ? "var(--ds-accent-soft)" : "var(--ds-surface-1)",
              border: `1px solid ${selectedRepoId === null ? "var(--ds-accent)" : "var(--ds-border)"}`,
              cursor: "pointer",
              fontSize: 8,
              color: selectedRepoId === null ? "var(--ds-accent)" : "var(--ds-text-tertiary)",
              letterSpacing: "0.06em",
            }}
          >
            Start from scratch (no repo)
          </button>
        </li>

        {repos.map((repo) => {
          const statusColor = STATUS_COLOR[repo.status] ?? "var(--ds-text-secondary)";
          const isSelected = selectedRepoId === repo.id;
          return (
            <li key={repo.id}>
              <button
                type="button"
                onClick={() => onSelect(repo.id)}
                style={{
                  width: "100%",
                  textAlign: "left",
                  padding: "6px 10px",
                  background: isSelected ? "var(--ds-accent-soft)" : "var(--ds-surface-1)",
                  border: `1px solid ${isSelected ? "var(--ds-accent)" : "var(--ds-border)"}`,
                  cursor: "pointer",
                }}
              >
                <div className="flex items-center justify-between">
                  <span style={{ fontSize: 8, color: isSelected ? "var(--ds-text)" : "var(--ds-text-secondary)" }}>
                    {repo.name}
                  </span>
                  <span style={{ fontSize: 7, color: statusColor }}>
                    {repo.status.toUpperCase()}
                  </span>
                </div>
                <div
                  className="flex gap-3"
                  style={{ marginTop: 2, fontFamily: "var(--ds-font-mono)", fontSize: 13, color: "var(--ds-text-tertiary)" }}
                >
                  <span>{repo.symbol_count} symbols</span>
                  <span>{repo.chunk_count} chunks</span>
                </div>
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
