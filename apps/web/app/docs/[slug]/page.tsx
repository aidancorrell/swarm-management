import Link from "next/link";
import { notFound } from "next/navigation";
import type { Metadata } from "next";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { listDocs, readDoc } from "@/lib/docs";

export function generateStaticParams() {
  return listDocs().map((doc) => ({ slug: doc.slug }));
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const doc = readDoc(slug);
  if (!doc) return { title: "swarm — docs" };
  return {
    title: `${doc.title} — swarm docs`,
    description: doc.description || undefined,
  };
}

export default async function DocPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const doc = readDoc(slug);
  if (!doc) notFound();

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
          <nav className="flex items-center gap-3 text-[var(--ds-text-sm)] text-[var(--ds-text-secondary)]">
            <Link href="/docs" className="hover:text-[var(--ds-text)]">
              All docs
            </Link>
            <a
              href={`https://github.com/aidancorrell/swarm-management/blob/main/docs/${doc.slug}.md`}
              className="hover:text-[var(--ds-text)]"
            >
              Edit on GitHub
            </a>
          </nav>
        </div>
      </header>

      <article className="mx-auto max-w-3xl px-6 py-12">
        <div className="mb-8 font-mono text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
          <Link href="/docs" className="hover:text-[var(--ds-text-secondary)]">
            docs
          </Link>{" "}
          / {doc.slug}.md
        </div>

        <div className="ds-prose">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{doc.content}</ReactMarkdown>
        </div>

        <hr className="my-12 border-[var(--ds-border-subtle)]" />
        <div className="flex flex-wrap items-center justify-between gap-3 text-[var(--ds-text-sm)] text-[var(--ds-text-tertiary)]">
          <Link href="/docs" className="hover:text-[var(--ds-text-secondary)]">
            ← All docs
          </Link>
          <a
            href={`https://github.com/aidancorrell/swarm-management/blob/main/docs/${doc.slug}.md`}
            className="hover:text-[var(--ds-text-secondary)]"
          >
            Edit this page on GitHub →
          </a>
        </div>
      </article>
    </main>
  );
}
