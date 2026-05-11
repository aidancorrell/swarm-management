"use client";

import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { cn } from "@/lib/utils";

type Tab = "edit" | "preview";

export function SpecEditor({
  value,
  onChange,
  busy,
  streaming,
  onApprove,
  onReset,
}: {
  value: string;
  onChange: (next: string) => void;
  busy: boolean;
  streaming: boolean;
  onApprove: () => void;
  onReset: () => void;
}) {
  const [tab, setTab] = useState<Tab>("preview");
  const showEdit = !streaming;

  return (
    <section className="flex flex-col gap-3">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-medium text-slate-700">
          Tech spec {streaming && <span className="text-slate-400">— streaming…</span>}
        </h2>
        {showEdit && (
          <div className="flex rounded-md border border-slate-200 text-xs">
            {(["preview", "edit"] as Tab[]).map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setTab(t)}
                className={cn(
                  "px-3 py-1",
                  tab === t
                    ? "bg-slate-900 text-white"
                    : "text-slate-600 hover:bg-slate-50",
                )}
              >
                {t === "preview" ? "Preview" : "Edit"}
              </button>
            ))}
          </div>
        )}
      </div>

      {streaming || tab === "preview" ? (
        <article className="prose prose-slate max-w-none rounded-md border border-slate-200 bg-white p-6">
          {value ? (
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{value}</ReactMarkdown>
          ) : (
            <p className="text-sm text-slate-400">
              {streaming ? "Drafting…" : "Spec will appear here."}
            </p>
          )}
        </article>
      ) : (
        <textarea
          value={value}
          onChange={(e) => onChange(e.target.value)}
          rows={24}
          className="w-full resize-y rounded-md border border-slate-300 bg-white p-3 font-mono text-sm focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent"
        />
      )}

      {!streaming && value && (
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onApprove}
            disabled={busy}
            className={cn(
              "rounded-md bg-accent px-4 py-2 text-sm font-medium text-white",
              "disabled:cursor-not-allowed disabled:opacity-50",
            )}
          >
            {busy ? "Planning…" : "Approve & generate plan"}
          </button>
          <button
            type="button"
            onClick={onReset}
            className="rounded-md border border-slate-300 px-3 py-2 text-sm"
          >
            Start over
          </button>
        </div>
      )}
    </section>
  );
}
