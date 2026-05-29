/**
 * Public marketing landing page.
 *
 * Lives at "/". The interactive app lives at "/app". Sign-in is at
 * "/sign-in". This page is intentionally minimal and dependency-light
 * (no client components) — it should render fast even on slow
 * connections and survive any backend outage.
 */

import Link from "next/link";

export default function LandingPage() {
  return (
    <main className="min-h-screen">
      {/* Top bar */}
      <header className="border-b border-[var(--border-color,#222)]">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <Link href="/" className="font-mono text-lg tracking-tight">
            ★ swarm
          </Link>
          <nav className="flex items-center gap-6 text-sm">
            <a
              href="https://github.com/aidancorrell/swarm-management"
              className="opacity-80 hover:opacity-100"
            >
              GitHub
            </a>
            <Link href="/sign-in" className="opacity-80 hover:opacity-100">
              Sign in
            </Link>
            <Link
              href="/app"
              className="px-3 py-1.5 border border-current hover:bg-[var(--accent,#000)] hover:text-[var(--bg-deep,#fff)] transition-colors"
            >
              Open app →
            </Link>
          </nav>
        </div>
      </header>

      {/* Hero */}
      <section
        id="main-content"
        className="max-w-3xl mx-auto px-6 pt-20 pb-16 text-center"
      >
        <p className="text-xs uppercase tracking-widest opacity-60 mb-6">
          Open-source · self-hostable
        </p>
        <h1 className="text-4xl sm:text-5xl font-semibold tracking-tight mb-6">
          From prompt to PR, or prompt to project.
        </h1>
        <p className="text-lg opacity-80 max-w-2xl mx-auto leading-relaxed mb-10">
          swarm orchestrates specialised agents — architect, planner,
          scaffolder, implementers, tester, reviewer — to either bootstrap a
          new codebase or ship features on an existing one. Start from a
          blank workspace, or drop a comment on any GitHub issue and let the
          bots open the PR.
        </p>
        <div className="flex items-center justify-center gap-3 flex-wrap">
          <Link
            href="/app"
            className="px-5 py-3 border border-current bg-[var(--accent,#000)] text-[var(--bg-deep,#fff)] hover:opacity-90 transition-opacity"
          >
            Try it now
          </Link>
          <a
            href="https://github.com/aidancorrell/swarm-management"
            className="px-5 py-3 border border-current hover:bg-[var(--accent,#000)] hover:text-[var(--bg-deep,#fff)] transition-colors"
          >
            Self-host on GitHub
          </a>
        </div>
      </section>

      {/* Feature grid */}
      <section className="max-w-5xl mx-auto px-6 pb-20">
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-8">
          <Feature
            title="Greenfield projects from a prompt"
            body="Describe what you want — the architect drafts a spec, the planner produces a DAG, the scaffolder lays down the project, and the implementers fill it in. Zero starter files required."
          />
          <Feature
            title="Mention @swarm in any issue"
            body="The GitHub App turns issue comments into running jobs on existing repos. Prompt → architect → planner → orchestrator → PR, all without leaving the issue."
          />
          <Feature
            title="Multi-provider"
            body="Anthropic, OpenAI, Google Gemini, or local Ollama models — picked per agent, overridable per task. Smart backoff on rate limits."
          />
          <Feature
            title="Sandboxed execution"
            body="Every tool call runs in a Docker sandbox with no network. The orchestrator decides what to retry and what to skip."
          />
          <Feature
            title="Multi-tenant + self-host"
            body="Same codebase runs single-tenant for self-host and multi-tenant for hosted. GitHub OAuth, encrypted per-workspace secrets."
          />
          <Feature
            title="Bring your own agents"
            body="Author new agent roles in YAML, publish to the community registry, install with one click."
          />
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-[var(--border-color,#222)] mt-10">
        <div className="max-w-6xl mx-auto px-6 py-8 flex items-center justify-between text-xs opacity-60">
          <span>
            © {new Date().getFullYear()} swarm — released under the MIT license.
          </span>
          <div className="flex gap-4">
            <a
              href="https://github.com/aidancorrell/swarm-management"
              className="hover:opacity-100"
            >
              github
            </a>
            <Link href="/sign-in" className="hover:opacity-100">
              sign in
            </Link>
          </div>
        </div>
      </footer>
    </main>
  );
}

function Feature({ title, body }: { title: string; body: string }) {
  return (
    <div className="border-l border-[var(--accent,#000)] pl-4">
      <h3 className="font-semibold text-base mb-2">{title}</h3>
      <p className="text-sm opacity-80 leading-relaxed">{body}</p>
    </div>
  );
}
