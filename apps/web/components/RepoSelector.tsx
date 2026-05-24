"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";
import type { RepoInfo } from "@/lib/api";

interface RepoSelectorProps {
  repos: RepoInfo[];
  selectedRepoId: string | null;
  onSelect: (id: string | null) => void;
  onIngest: (path: string) => void;
  ingesting?: boolean;
}

const STATUS_BADGE: Record<string, string> = {
  pending: "bg-slate-100 text-slate-600",
  ingesting: "bg-blue-100 text-blue-700 animate-pulse",
  ready: "bg-emerald-100 text-emerald-700",
  failed: "bg-red-100 text-red-700",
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
    <div className="rounded-md border border-slate-200 bg-white p-4 space-y-3">
      <h2 className="text-sm font-medium text-slate-700">
        Repo context <span className="font-normal text-slate-400">(optional)</span>
      </h2>

      {/* Ingest input */}
      <div className="flex gap-2">
        <input
          type="text"
          className="flex-1 rounded border border-slate-300 px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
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
          className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {ingesting ? "Ingesting…" : "Ingest"}
        </button>
      </div>

      {/* Repo list */}
      <ul className="space-y-1.5 max-h-60 overflow-y-auto">
        {/* None (greenfield) option */}
        <li>
          <button
            type="button"
            onClick={() => onSelect(null)}
            className={cn(
              "w-full text-left rounded border px-3 py-2 text-sm transition-colors",
              selectedRepoId === null
                ? "border-blue-500 bg-blue-50"
                : "border-slate-200 hover:bg-slate-50",
            )}
          >
            <span className="font-medium text-slate-700">None (greenfield)</span>
            <span className="ml-2 text-xs text-slate-400">No repo context</span>
          </button>
        </li>

        {repos.map((repo) => (
          <li key={repo.id}>
            <button
              type="button"
              onClick={() => onSelect(repo.id)}
              className={cn(
                "w-full text-left rounded border px-3 py-2 text-sm transition-colors",
                selectedRepoId === repo.id
                  ? "border-blue-500 bg-blue-50"
                  : "border-slate-200 hover:bg-slate-50",
              )}
            >
              <div className="flex items-center justify-between">
                <span className="font-medium text-slate-800">{repo.name}</span>
                <span
                  className={cn(
                    "rounded-full px-2 py-0.5 text-xs font-medium capitalize",
                    STATUS_BADGE[repo.status] ?? "bg-slate-100 text-slate-600",
                  )}
                >
                  {repo.status}
                </span>
              </div>
              <div className="mt-0.5 flex gap-3 text-xs text-slate-400">
                <span>{repo.symbol_count} symbols</span>
                <span>{repo.chunk_count} chunks</span>
                <span className="truncate max-w-[200px]">{repo.path}</span>
              </div>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
