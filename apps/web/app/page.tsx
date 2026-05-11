"use client";

import { useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { streamAgentRun } from "@/lib/api";
import { cn } from "@/lib/utils";

const AGENT_ID = "architect";

export default function Home() {
  const [prompt, setPrompt] = useState("");
  const [response, setResponse] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!prompt.trim() || streaming) return;

    setResponse("");
    setError(null);
    setStreaming(true);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      for await (const chunk of streamAgentRun(AGENT_ID, prompt, {
        signal: controller.signal,
      })) {
        setResponse((prev) => prev + chunk);
      }
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setError((err as Error).message);
      }
    } finally {
      setStreaming(false);
      abortRef.current = null;
    }
  }

  function onCancel() {
    abortRef.current?.abort();
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-3xl flex-col gap-6 p-6">
      <header className="space-y-1">
        <h1 className="text-2xl font-semibold tracking-tight">swarm</h1>
        <p className="text-sm text-slate-500">
          Describe what you want to build. The <code>architect</code> agent
          drafts a tech spec.
        </p>
      </header>

      <form onSubmit={onSubmit} className="flex flex-col gap-3">
        <textarea
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="e.g. A CLI that converts CSV files to nicely-formatted Markdown tables."
          rows={6}
          className={cn(
            "w-full resize-y rounded-md border border-slate-300 bg-white p-3",
            "font-mono text-sm focus:border-accent focus:outline-none",
            "focus:ring-1 focus:ring-accent",
          )}
          disabled={streaming}
        />
        <div className="flex items-center gap-2">
          <button
            type="submit"
            disabled={streaming || !prompt.trim()}
            className={cn(
              "rounded-md bg-accent px-4 py-2 text-sm font-medium text-white",
              "disabled:cursor-not-allowed disabled:opacity-50",
            )}
          >
            {streaming ? "Drafting spec…" : "Generate spec"}
          </button>
          {streaming && (
            <button
              type="button"
              onClick={onCancel}
              className="rounded-md border border-slate-300 px-3 py-2 text-sm"
            >
              Cancel
            </button>
          )}
        </div>
      </form>

      {error && (
        <div className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <section
        aria-label="Tech spec"
        className="min-h-[200px] rounded-md border border-slate-200 bg-white p-6"
      >
        {response ? (
          <article className="prose prose-slate max-w-none">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{response}</ReactMarkdown>
          </article>
        ) : (
          <p className="text-sm text-slate-400">
            Spec will appear here. Phase 0 ends with this round-trip; in Phase 1
            you'll be able to edit, approve, and hand it off to the planner.
          </p>
        )}
      </section>
    </main>
  );
}
