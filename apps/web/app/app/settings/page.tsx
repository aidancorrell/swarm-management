"use client";

/**
 * Real settings page (D5).
 *
 * Replaces the gear-icon dropdown with a dedicated route. Sections:
 *   - Identity   — read-only display of /me
 *   - Workspace  — active workspace + switcher
 *   - GitHub     — App configured?, installations linked to workspace
 *   - Secrets    — list/put/delete (write-only API on values)
 *   - Theme      — picker (uses the same applyTheme helper)
 *   - Legacy API key — kept for self-host CI flows
 *
 * The auth-context tells us whether we're in solo mode; we hide
 * tenant-specific bits (workspace switcher, github install) in that case.
 */

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { Skeleton } from "@/components/Skeleton";
import { useToast } from "@/components/Toast";
import {
  type MeResponse,
  type WorkspaceInfo,
  deleteSecret,
  fetchMe,
  fetchWorkspaces,
  listSecretNames,
  putSecret,
} from "@/lib/api";
import { THEMES, DEFAULT_THEME, type ThemeId, applyTheme, getSavedTheme } from "@/lib/theme";

interface GhAppInfo {
  configured: boolean;
  app_name: string;
  install_url: string | null;
}

interface GhInstallation {
  id: string;
  github_installation_id: string;
  account_login: string;
  account_type: string;
  suspended_at: string | null;
}

export default function SettingsPage() {
  return (
    <main className="min-h-screen max-w-3xl mx-auto px-6 py-10">
      <div className="flex items-center justify-between mb-8">
        <h1 className="text-2xl font-semibold">Settings</h1>
        <Link href="/app" className="text-sm opacity-70 hover:opacity-100">
          ← Back to app
        </Link>
      </div>
      <div className="flex flex-col gap-12">
        <IdentitySection />
        <WorkspaceSection />
        <GitHubSection />
        <SecretsSection />
        <ThemeSection />
        <LegacyKeySection />
      </div>
    </main>
  );
}

// ---------------------------------------------------------------------------

function Section({
  title,
  children,
  description,
}: {
  title: string;
  description?: string;
  children: React.ReactNode;
}) {
  return (
    <section>
      <header className="mb-4">
        <h2 className="text-lg font-semibold">{title}</h2>
        {description && (
          <p className="text-sm opacity-70 mt-1">{description}</p>
        )}
      </header>
      <div>{children}</div>
    </section>
  );
}

// ---------------------------------------------------------------------------

function IdentitySection() {
  const [me, setMe] = useState<MeResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchMe()
      .then(setMe)
      .finally(() => setLoading(false));
  }, []);

  return (
    <Section title="Identity">
      {loading ? (
        <Skeleton className="h-16 w-full" />
      ) : me ? (
        <div className="flex items-center gap-4 border border-current p-4">
          {me.avatar_url && (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={me.avatar_url}
              alt={me.name ?? me.github_login ?? "avatar"}
              className="w-12 h-12 rounded-full"
            />
          )}
          <div>
            <p className="font-semibold">
              {me.name ?? me.github_login ?? me.user_id}
            </p>
            <p className="text-sm opacity-70">
              {me.email ?? (me.is_solo ? "Solo (self-host)" : me.user_id)}
            </p>
          </div>
          {me.is_solo && (
            <span className="ml-auto text-xs uppercase opacity-60">solo</span>
          )}
        </div>
      ) : (
        <p className="text-sm opacity-70">Not signed in.</p>
      )}
    </Section>
  );
}

// ---------------------------------------------------------------------------

function WorkspaceSection() {
  const [me, setMe] = useState<MeResponse | null>(null);
  const [list, setList] = useState<WorkspaceInfo[] | null>(null);

  useEffect(() => {
    fetchMe().then(setMe);
    fetchWorkspaces().then(setList).catch(() => setList([]));
  }, []);

  if (me?.is_solo) {
    return (
      <Section
        title="Workspace"
        description="Single-tenant install. Create additional workspaces by configuring AUTH_SECRET."
      >
        <p className="text-sm opacity-70">solo-default</p>
      </Section>
    );
  }

  return (
    <Section title="Workspaces" description="Workspaces you have access to.">
      {list === null ? (
        <Skeleton className="h-24 w-full" />
      ) : list.length === 0 ? (
        <p className="text-sm opacity-70">No workspaces yet.</p>
      ) : (
        <ul className="border border-current divide-y divide-current">
          {list.map((ws) => (
            <li
              key={ws.id}
              className="flex items-center justify-between px-4 py-3"
            >
              <div>
                <p className="font-medium">{ws.name}</p>
                <p className="text-xs opacity-60">{ws.org_id}</p>
              </div>
              <span className="text-xs opacity-60 uppercase">{ws.role}</span>
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}

// ---------------------------------------------------------------------------

function GitHubSection() {
  const [info, setInfo] = useState<GhAppInfo | null>(null);
  const [installations, setInstallations] = useState<GhInstallation[] | null>(null);

  useEffect(() => {
    const apiUrl =
      (typeof process !== "undefined" && process.env.NEXT_PUBLIC_API_URL) ||
      "http://localhost:8000";
    fetch(`${apiUrl}/github/app`)
      .then((r) => r.json())
      .then(setInfo);
    fetch(`${apiUrl}/github/installations`)
      .then((r) => (r.ok ? r.json() : []))
      .then(setInstallations)
      .catch(() => setInstallations([]));
  }, []);

  return (
    <Section
      title="GitHub"
      description={
        info?.configured
          ? "Connected installations let swarm open PRs on your behalf."
          : "GitHub App not configured on this server. See ROADMAP B1-followup-1."
      }
    >
      {info === null ? (
        <Skeleton className="h-16 w-full" />
      ) : !info.configured ? (
        <p className="text-sm opacity-70">
          Self-host owner: register a GitHub App and set{" "}
          <code>GITHUB_APP_ID</code>, <code>GITHUB_APP_PRIVATE_KEY</code>,
          and <code>GITHUB_APP_NAME</code>.
        </p>
      ) : (
        <div className="flex flex-col gap-3">
          {installations === null ? (
            <Skeleton className="h-12 w-full" />
          ) : installations.length === 0 ? (
            <p className="text-sm opacity-70">
              No installations yet. Connect one:
            </p>
          ) : (
            <ul className="border border-current divide-y divide-current">
              {installations.map((inst) => (
                <li
                  key={inst.id}
                  className="flex items-center justify-between px-4 py-3"
                >
                  <div>
                    <p className="font-medium">{inst.account_login}</p>
                    <p className="text-xs opacity-60">
                      {inst.account_type} · #{inst.github_installation_id}
                    </p>
                  </div>
                  {inst.suspended_at && (
                    <span className="text-xs uppercase text-[var(--ds-danger)]">
                      suspended
                    </span>
                  )}
                </li>
              ))}
            </ul>
          )}
          {info.install_url && (
            <a
              href={info.install_url}
              className="self-start px-4 py-2 border border-current hover:bg-[var(--accent,#000)] hover:text-[var(--bg-deep,#fff)] transition-colors text-sm"
            >
              + Connect a GitHub installation
            </a>
          )}
        </div>
      )}
    </Section>
  );
}

// ---------------------------------------------------------------------------

function SecretsSection() {
  const toast = useToast();
  const [names, setNames] = useState<string[] | null>(null);
  const [newName, setNewName] = useState("");
  const [newValue, setNewValue] = useState("");
  const [saving, setSaving] = useState(false);

  const reload = useCallback(() => {
    listSecretNames()
      .then(setNames)
      .catch(() => setNames([]));
  }, []);

  useEffect(reload, [reload]);

  async function save() {
    if (!newName || !newValue) return;
    setSaving(true);
    try {
      await putSecret(newName, newValue);
      toast.success(`Saved secret '${newName}'.`);
      setNewName("");
      setNewValue("");
      reload();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      toast.error(`Failed to save: ${msg}`);
    } finally {
      setSaving(false);
    }
  }

  async function remove(name: string) {
    if (!confirm(`Delete secret '${name}'?`)) return;
    try {
      await deleteSecret(name);
      toast.success(`Deleted '${name}'.`);
      reload();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      toast.error(`Failed to delete: ${msg}`);
    }
  }

  return (
    <Section
      title="Secrets"
      description="Per-workspace credentials. Values are write-only — they never leave the server unencrypted."
    >
      {names === null ? (
        <Skeleton className="h-16 w-full" />
      ) : names.length === 0 ? (
        <p className="text-sm opacity-70 mb-4">No secrets yet.</p>
      ) : (
        <ul className="border border-current divide-y divide-current mb-4">
          {names.map((n) => (
            <li
              key={n}
              className="flex items-center justify-between px-4 py-2"
            >
              <code className="text-sm">{n}</code>
              <button
                type="button"
                onClick={() => remove(n)}
                className="text-xs opacity-60 hover:opacity-100"
              >
                Delete
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="flex flex-col sm:flex-row gap-2">
        <input
          type="text"
          placeholder="name (e.g. openai_api_key)"
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
          className="flex-1 px-3 py-2 border border-current bg-transparent text-sm"
        />
        <input
          type="password"
          placeholder="value"
          value={newValue}
          onChange={(e) => setNewValue(e.target.value)}
          className="flex-1 px-3 py-2 border border-current bg-transparent text-sm"
        />
        <button
          type="button"
          onClick={save}
          disabled={saving || !newName || !newValue}
          className="px-4 py-2 border border-current hover:bg-[var(--accent,#000)] hover:text-[var(--bg-deep,#fff)] transition-colors text-sm disabled:opacity-40"
        >
          Save
        </button>
      </div>
    </Section>
  );
}

// ---------------------------------------------------------------------------

function ThemeSection() {
  const [theme, setTheme] = useState<ThemeId>(DEFAULT_THEME);

  useEffect(() => {
    setTheme(getSavedTheme());
  }, []);

  function pick(id: ThemeId) {
    setTheme(id);
    applyTheme(id);
  }

  return (
    <Section title="Theme">
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        {THEMES.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => pick(t.id)}
            className={`px-3 py-2 border text-sm flex items-center gap-2 transition-colors ${
              theme === t.id
                ? "border-current bg-[var(--accent,#000)] text-[var(--bg-deep,#fff)]"
                : "border-current/40 hover:border-current"
            }`}
          >
            <span>{t.icon}</span>
            <span>{t.name}</span>
          </button>
        ))}
      </div>
    </Section>
  );
}

// ---------------------------------------------------------------------------

function LegacyKeySection() {
  const toast = useToast();
  const [key, setKey] = useState("");

  useEffect(() => {
    setKey(localStorage.getItem("swarm_api_key") ?? "");
  }, []);

  function save() {
    localStorage.setItem("swarm_api_key", key);
    toast.success("API key saved to this browser.");
  }

  return (
    <Section
      title="Legacy API key"
      description="Single-tenant self-host fallback. Only used when no Auth.js session is active. Leave empty if your backend has API_KEY unset."
    >
      <div className="flex gap-2">
        <input
          type="password"
          value={key}
          onChange={(e) => setKey(e.target.value)}
          placeholder="X-API-Key value"
          className="flex-1 px-3 py-2 border border-current bg-transparent text-sm"
        />
        <button
          type="button"
          onClick={save}
          className="px-4 py-2 border border-current hover:bg-[var(--accent,#000)] hover:text-[var(--bg-deep,#fff)] transition-colors text-sm"
        >
          Save
        </button>
      </div>
    </Section>
  );
}
