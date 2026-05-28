"use client";

/**
 * Minimal workspace switcher dropdown.
 *
 * Reads the user's accessible workspaces from /workspaces and lets them
 * pick the active one. Selection is persisted to localStorage; the API
 * client reads it back into the `X-Workspace-Id` header on every request.
 *
 * STUB STATUS:
 * - In solo mode this renders a single uneditable label (there's only
 *   one workspace).
 * - No "create new workspace" affordance — punted to Phase D5 (Settings
 *   as a real page). See ROADMAP A1.3-followup-5.
 */

import { useEffect, useState } from "react";

import { fetchMe, fetchWorkspaces, type WorkspaceInfo } from "@/lib/api";
import {
  getActiveWorkspaceId,
  setActiveWorkspaceId,
} from "@/lib/auth-client";

export function WorkspaceSwitcher() {
  const [workspaces, setWorkspaces] = useState<WorkspaceInfo[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [isSolo, setIsSolo] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        const [me, list] = await Promise.all([fetchMe(), fetchWorkspaces()]);
        if (!mounted) return;
        setWorkspaces(list);
        setIsSolo(Boolean(me?.is_solo));
        const stored = getActiveWorkspaceId();
        const initial =
          stored ?? me?.active_workspace_id ?? list[0]?.id ?? null;
        if (initial) {
          setActiveId(initial);
          if (!stored) setActiveWorkspaceId(initial);
        }
      } catch {
        // Backend unreachable or unauthenticated — render nothing.
      } finally {
        if (mounted) setLoading(false);
      }
    })();
    return () => {
      mounted = false;
    };
  }, []);

  if (loading || workspaces.length === 0) return null;

  if (isSolo || workspaces.length === 1) {
    return (
      <span
        className="text-xs opacity-70 px-2 py-1 border border-current rounded-none"
        title="Workspace"
      >
        {workspaces[0].name.toUpperCase()}
      </span>
    );
  }

  return (
    <select
      aria-label="Active workspace"
      className="text-xs bg-transparent border border-current px-2 py-1 rounded-none uppercase"
      value={activeId ?? ""}
      onChange={(e) => {
        const next = e.target.value;
        setActiveId(next);
        setActiveWorkspaceId(next);
        // Trigger a refetch of workspace-scoped data by reloading.
        window.location.reload();
      }}
    >
      {workspaces.map((ws) => (
        <option key={ws.id} value={ws.id}>
          {ws.name} {ws.role !== "owner" ? `(${ws.role})` : ""}
        </option>
      ))}
    </select>
  );
}
