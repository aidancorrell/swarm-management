"use client";

import { useState } from "react";
import { Button, Textarea, Spinner } from "@/components/ui";

// Curated cold-start prompts. Short enough to fit a chip, specific
// enough to produce a sane plan.
const SAMPLE_PROMPTS = [
  "A CLI that converts CSV files to Markdown tables. Stdin/stdout, optional --header flag.",
  "A FastAPI service exposing a single /shorten endpoint that returns a short URL stored in SQLite.",
  "A React + Vite starter with Tailwind, a counter component, and a Vitest test that covers it.",
  "A Python script that watches a folder and re-runs `pytest -q` whenever a .py file changes.",
];

export function PromptForm({
  disabled,
  onSubmit,
}: {
  disabled: boolean;
  onSubmit: (prompt: string) => void;
}) {
  const [prompt, setPrompt] = useState("");

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (!prompt.trim() || disabled) return;
        onSubmit(prompt.trim());
      }}
      className="rounded-ds border p-5 transition-colors"
      style={{
        background: "var(--ds-surface-2)",
        borderColor: "var(--ds-border-subtle)",
      }}
    >
      <label
        htmlFor="prompt-input"
        className="mb-2 block text-[var(--ds-text-sm)] font-medium"
        style={{ color: "var(--ds-text-secondary)" }}
      >
        What would you like to build?
      </label>
      <Textarea
        id="prompt-input"
        value={prompt}
        onChange={(e) => setPrompt(e.target.value)}
        onKeyDown={(e) => {
          if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
            e.preventDefault();
            if (prompt.trim() && !disabled) onSubmit(prompt.trim());
          }
        }}
        placeholder="e.g. A small CLI that converts CSV files to Markdown tables…"
        rows={5}
        disabled={disabled}
      />

      {!prompt && !disabled && (
        <div className="mt-4">
          <p
            className="mb-2 text-[var(--ds-text-xs)]"
            style={{ color: "var(--ds-text-tertiary)" }}
          >
            Need a starting point? Try one of these:
          </p>
          <div className="flex flex-wrap gap-2">
            {SAMPLE_PROMPTS.map((sample) => (
              <button
                key={sample}
                type="button"
                onClick={() => setPrompt(sample)}
                title="Use this prompt"
                className="rounded-ds-sm border px-2.5 py-1.5 text-left text-[12px] leading-snug transition-colors"
                style={{
                  background: "var(--ds-surface-1)",
                  borderColor: "var(--ds-border-subtle)",
                  color: "var(--ds-text-secondary)",
                  maxWidth: "100%",
                }}
                onMouseEnter={(e) => {
                  (e.currentTarget as HTMLButtonElement).style.borderColor =
                    "var(--ds-border)";
                  (e.currentTarget as HTMLButtonElement).style.color =
                    "var(--ds-text)";
                }}
                onMouseLeave={(e) => {
                  (e.currentTarget as HTMLButtonElement).style.borderColor =
                    "var(--ds-border-subtle)";
                  (e.currentTarget as HTMLButtonElement).style.color =
                    "var(--ds-text-secondary)";
                }}
              >
                {sample.length > 70 ? sample.slice(0, 70) + "…" : sample}
              </button>
            ))}
          </div>
        </div>
      )}

      <div className="mt-5 flex items-center justify-between gap-3">
        <p
          className="text-[var(--ds-text-xs)]"
          style={{ color: "var(--ds-text-tertiary)" }}
        >
          ⌘↩ to send · the more specific, the better the result
        </p>
        <Button type="submit" disabled={disabled || !prompt.trim()}>
          {disabled ? (
            <>
              <Spinner size={14} /> Drafting…
            </>
          ) : (
            "Draft a spec"
          )}
        </Button>
      </div>
    </form>
  );
}
