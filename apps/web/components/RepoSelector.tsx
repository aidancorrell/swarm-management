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
  pending:   "#4a6fa5",
  ingesting: "#4fc3f7",
  ready:     "#66bb6a",
  failed:    "#ef5350",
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
      <div style={{ fontSize: 8, color: "#ffd700", letterSpacing: "0.08em" }}>
        REPO CONTEXT <span style={{ color: "#4a6fa5" }}>(OPTIONAL)</span>
      </div>

      {/* Ingest input */}
      <div className="flex gap-2">
        <input
          type="text"
          className="input-pixel flex-1"
          style={{ fontSize: 12, fontFamily: "'VT323', monospace", padding: "6px 10px" }}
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
              background: selectedRepoId === null ? "#0f3460" : "#070b14",
              border: `1px solid ${selectedRepoId === null ? "#4fc3f7" : "#1a2a4a"}`,
              cursor: "pointer",
              fontSize: 8,
              color: selectedRepoId === null ? "#4fc3f7" : "#4a6fa5",
              letterSpacing: "0.06em",
            }}
          >
            NONE (GREENFIELD)
          </button>
        </li>

        {repos.map((repo) => {
          const statusColor = STATUS_COLOR[repo.status] ?? "#94a3b8";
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
                  background: isSelected ? "#0f3460" : "#070b14",
                  border: `1px solid ${isSelected ? "#4fc3f7" : "#1a2a4a"}`,
                  cursor: "pointer",
                }}
              >
                <div className="flex items-center justify-between">
                  <span style={{ fontSize: 8, color: isSelected ? "#e2e8f0" : "#94a3b8" }}>
                    {repo.name}
                  </span>
                  <span style={{ fontSize: 7, color: statusColor }}>
                    {repo.status.toUpperCase()}
                  </span>
                </div>
                <div
                  className="flex gap-3"
                  style={{ marginTop: 2, fontFamily: "'VT323', monospace", fontSize: 13, color: "#4a6fa5" }}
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
