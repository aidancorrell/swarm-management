import Link from "next/link";
import type { Metadata } from "next";

import { Badge } from "@/components/ui";
import { listDocs } from "@/lib/docs";

export const metadata: Metadata = {
  title: "swarm — docs",
  description: "Self-host walkthrough, architecture tour, and contributor guides.",
};

export default function DocsIndex() {
  const docs = listDocs();

  return (
    <main className="min-h-screen">
      <header className="border-b border-[var(--ds-border-subtle)]">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="grid h-7 w-7 place-items-center rounded-ds-sm bg-[var(--ds-accent)] text-[13px] font-bold text-[var(--ds-accent-text)]">
              s
            </span>
            <span className="text-[var(--ds-text-md)] font-semibold tracking-[-0.02em]">
              swarm
            </span>
          </Link>
          <nav className="flex items-center gap-2 text-[var(--ds-text-sm)] text-[var(--ds-text-secondary)]">
            <Link href="/app" className="hover:text-[var(--ds-text)]">
              App
            </Link>
            <a
              href="https://github.com/aidancorrell/swarm-management"
              className="hover:text-[var(--ds-text)]"
            >
              GitHub
            </a>
          </nav>
        </div>
      </header>

      <section className="mx-auto max-w-5xl px-6 py-16">
        <div className="mb-12 max-w-2xl">
          <Badge tone="accent" className="mb-4">
            documentation
          </Badge>
          <h1 className="text-[var(--ds-text-xl)] font-semibold tracking-[-0.02em]">
            Docs
          </h1>
          <p className="mt-3 text-[var(--ds-text-md)] leading-relaxed text-[var(--ds-text-secondary)]">
            Setup, architecture, and contributor guides. Source markdown lives
            in <code className="font-mono text-[var(--ds-text)]">docs/</code> in
            the repo — edit there to update.
          </p>
        </div>

        <ul className="grid gap-px overflow-hidden rounded-ds border border-[var(--ds-border-subtle)] bg-[var(--ds-border-subtle)] sm:grid-cols-2">
          {docs.map((doc) => (
            <li key={doc.slug} className="bg-[var(--ds-bg)]">
              <Link
                href={`/docs/${doc.slug}`}
                className="block h-full p-6 transition-colors hover:bg-[var(--ds-surface-1)]"
              >
                <h2 className="mb-2 text-[var(--ds-text-md)] font-semibold tracking-[-0.01em] text-[var(--ds-text)]">
                  {doc.title}
                </h2>
                {doc.description && (
                  <p className="text-[var(--ds-text-sm)] leading-relaxed text-[var(--ds-text-secondary)]">
                    {doc.description}
                  </p>
                )}
                <div className="mt-4 font-mono text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
                  docs/{doc.slug}.md
                </div>
              </Link>
            </li>
          ))}
        </ul>

        <p className="mt-12 text-[var(--ds-text-sm)] text-[var(--ds-text-tertiary)]">
          Don&apos;t see what you need? Open a{" "}
          <a
            href="https://github.com/aidancorrell/swarm-management/discussions"
            className="text-[var(--ds-accent)] hover:underline"
          >
            discussion
          </a>{" "}
          or send a docs PR.
        </p>
      </section>
    </main>
  );
}
