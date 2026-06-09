/**
 * Public marketing landing page. Lives at "/".
 *
 * Server component, dependency-light — renders fast and survives any
 * backend outage. Earth-toned ds aesthetic; primitives via component
 * library.
 */

import Link from "next/link";
import { Button, Badge } from "@/components/ui";

export default function LandingPage() {
  return (
    <main className="min-h-screen">
      {/* ── Top bar ─────────────────────────────────────────── */}
      <header className="sticky top-0 z-30 border-b border-[var(--ds-border-subtle)] bg-[color-mix(in_srgb,var(--ds-bg)_85%,transparent)] backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-3.5">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="grid h-7 w-7 place-items-center rounded-ds-sm bg-[var(--ds-accent)] text-[13px] font-bold text-[var(--ds-accent-text)]">
              s
            </span>
            <span className="text-[var(--ds-text-md)] font-semibold tracking-[-0.02em]">
              swarm
            </span>
          </Link>
          <nav className="flex items-center gap-2">
            <Link
              href="/docs"
              className="hidden sm:inline-flex h-9 items-center px-3 text-[var(--ds-text-sm)] text-[var(--ds-text-secondary)] hover:text-[var(--ds-text)] transition-colors"
            >
              Docs
            </Link>
            <Link
              href="/design"
              className="hidden sm:inline-flex h-9 items-center px-3 text-[var(--ds-text-sm)] text-[var(--ds-text-secondary)] hover:text-[var(--ds-text)] transition-colors"
            >
              Design
            </Link>
            <a
              href="https://github.com/aidancorrell/swarm-management"
              className="inline-flex h-9 items-center px-3 text-[var(--ds-text-sm)] text-[var(--ds-text-secondary)] hover:text-[var(--ds-text)] transition-colors"
            >
              GitHub
            </a>
            <Link
              href="/sign-in"
              className="inline-flex h-9 items-center px-3 text-[var(--ds-text-sm)] text-[var(--ds-text-secondary)] hover:text-[var(--ds-text)] transition-colors"
            >
              Sign in
            </Link>
            <Link href="/app">
              <Button size="md">Open app</Button>
            </Link>
          </nav>
        </div>
      </header>

      {/* ── Hero ────────────────────────────────────────────── */}
      <section
        id="main-content"
        className="ds-aurora border-b border-[var(--ds-border-subtle)]"
      >
        <div className="mx-auto w-full max-w-4xl px-6 pt-24 pb-28 text-center">
          <div className="mb-7 flex justify-center">
            <Badge tone="accent" dot pulse>
              open-source · self-hostable
            </Badge>
          </div>
          <h1 className="mx-auto max-w-3xl text-[clamp(2.5rem,6vw,4rem)] font-semibold leading-[1.05] tracking-[-0.035em]">
            From prompt to PR,
            <br />
            <span
              className="italic font-normal text-[var(--ds-text-secondary)]"
              style={{
                fontFamily: "var(--ds-font-serif)",
                letterSpacing: "-0.01em",
              }}
            >
              or prompt to project.
            </span>
          </h1>
          <p className="mx-auto mt-6 max-w-2xl text-[var(--ds-text-md)] leading-relaxed text-[var(--ds-text-secondary)]">
            swarm orchestrates specialised agents — architect, planner,
            scaffolder, implementers, tester, reviewer — to either bootstrap
            a new codebase or ship features on an existing one. Start from a
            blank workspace, or drop a comment on any GitHub issue and let
            the swarm open the PR.
          </p>
          <div className="mt-10 flex flex-wrap items-center justify-center gap-3">
            <Link href="/app">
              <Button size="lg">Try it now</Button>
            </Link>
            <a href="https://github.com/aidancorrell/swarm-management">
              <Button size="lg" variant="outline">
                Self-host on GitHub
              </Button>
            </a>
          </div>

          {/* Tiny callouts under CTAs */}
          <div className="mt-12 flex flex-wrap items-center justify-center gap-x-6 gap-y-2 text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
            <span className="flex items-center gap-2">
              <Dot tone="success" /> 288 backend tests passing
            </span>
            <span className="flex items-center gap-2">
              <Dot tone="info" /> 7 first-party agents
            </span>
            <span className="flex items-center gap-2">
              <Dot tone="warning" /> Anthropic · OpenAI · Gemini · Ollama
            </span>
          </div>
        </div>
      </section>

      {/* ── Feature grid ────────────────────────────────────── */}
      <section className="mx-auto w-full max-w-5xl px-6 py-24">
        <div className="mb-12 max-w-xl">
          <p className="mb-2 text-[var(--ds-text-xs)] font-medium uppercase tracking-[0.18em] text-[var(--ds-accent)]">
            How it works
          </p>
          <h2 className="text-[var(--ds-text-xl)] font-semibold tracking-[-0.02em]">
            A team of agents, orchestrated for you.
          </h2>
        </div>
        <div className="grid gap-px overflow-hidden rounded-ds border border-[var(--ds-border-subtle)] bg-[var(--ds-border-subtle)] sm:grid-cols-2 lg:grid-cols-3">
          <Feature
            n="01"
            title="Greenfield from a prompt"
            body="The architect drafts a spec, the planner produces a DAG, the scaffolder lays down the project, and the implementers fill it in. Zero starter files required."
          />
          <Feature
            n="02"
            title="Mention @swarm in any issue"
            body="The GitHub App turns issue comments into running jobs on existing repos. Prompt → architect → planner → orchestrator → PR, all without leaving the issue."
          />
          <Feature
            n="03"
            title="Multi-provider"
            body="Anthropic, OpenAI, Google Gemini, or local Ollama — picked per agent, overridable per task. Smart backoff on rate limits."
          />
          <Feature
            n="04"
            title="Sandboxed execution"
            body="Every tool call runs in a Docker sandbox with no network. The orchestrator decides what to retry and what to skip."
          />
          <Feature
            n="05"
            title="Multi-tenant + self-host"
            body="Same codebase runs single-tenant for self-host and multi-tenant for hosted. GitHub OAuth, encrypted per-workspace secrets."
          />
          <Feature
            n="06"
            title="Bring your own agents"
            body="Author new roles in YAML, publish to the community registry, install with one click."
          />
        </div>
      </section>

      {/* ── Footer ──────────────────────────────────────────── */}
      <footer className="border-t border-[var(--ds-border-subtle)]">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-6 py-8 text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
          <span>
            © {new Date().getFullYear()} swarm · MIT licensed.
          </span>
          <div className="flex gap-5">
            <a
              href="https://github.com/aidancorrell/swarm-management"
              className="hover:text-[var(--ds-text-secondary)] transition-colors"
            >
              github
            </a>
            <Link
              href="/docs"
              className="hover:text-[var(--ds-text-secondary)] transition-colors"
            >
              docs
            </Link>
            <Link
              href="/design"
              className="hover:text-[var(--ds-text-secondary)] transition-colors"
            >
              design
            </Link>
            <Link
              href="/sign-in"
              className="hover:text-[var(--ds-text-secondary)] transition-colors"
            >
              sign in
            </Link>
          </div>
        </div>
      </footer>
    </main>
  );
}

function Feature({ n, title, body }: { n: string; title: string; body: string }) {
  return (
    <div className="bg-[var(--ds-bg)] p-7 transition-colors hover:bg-[var(--ds-surface-1)]">
      <div className="mb-4 font-mono text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
        {n}
      </div>
      <h3 className="mb-2 text-[var(--ds-text-md)] font-semibold tracking-[-0.01em] text-[var(--ds-text)]">
        {title}
      </h3>
      <p className="text-[var(--ds-text-sm)] leading-relaxed text-[var(--ds-text-secondary)]">
        {body}
      </p>
    </div>
  );
}

function Dot({ tone }: { tone: "success" | "info" | "warning" }) {
  const map = {
    success: "bg-[var(--ds-success)]",
    info: "bg-[var(--ds-info)]",
    warning: "bg-[var(--ds-warning)]",
  } as const;
  return <span className={`inline-block h-1.5 w-1.5 rounded-full ${map[tone]}`} />;
}
