"use client";

import { useState } from "react";

// Curated cold-start examples. Each one is a complete prompt that the
// architect can turn into a real spec — short enough to fit on a chip
// but specific enough to produce a sane plan.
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
      className="pixel-box overflow-hidden"
    >
      <div className="pixel-titlebar">NEW MISSION</div>
      <div className="p-4 space-y-4">
        <div style={{ fontSize: 8, color: "#94a3b8", letterSpacing: "0.06em" }}>
          DESCRIBE YOUR PROJECT:
        </div>
        <textarea
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="e.g. A CLI that converts CSV files to Markdown tables..."
          rows={5}
          className="input-pixel"
          disabled={disabled}
        />
        {!prompt && !disabled && (
          <div>
            <div
              style={{
                fontSize: 8,
                color: "var(--text-dim)",
                letterSpacing: "0.06em",
                marginBottom: 6,
              }}
            >
              OR TRY ONE OF THESE:
            </div>
            <div className="flex flex-wrap gap-2">
              {SAMPLE_PROMPTS.map((sample) => (
                <button
                  key={sample}
                  type="button"
                  onClick={() => setPrompt(sample)}
                  className="text-left"
                  style={{
                    fontSize: "0.75em",
                    padding: "6px 10px",
                    background: "var(--bg-deep)",
                    border: "1px solid var(--border-hi)",
                    color: "var(--text-dim)",
                    cursor: "pointer",
                    maxWidth: "100%",
                  }}
                  title="Use this prompt"
                >
                  {sample.length > 70 ? sample.slice(0, 70) + "…" : sample}
                </button>
              ))}
            </div>
          </div>
        )}
        <div>
          <button
            type="submit"
            disabled={disabled || !prompt.trim()}
            className="btn-pixel btn-pixel-green"
          >
            {disabled ? (
              <span className="flex items-center gap-2">
                <span className="cursor-blink">█</span> GENERATING…
              </span>
            ) : (
              "▶ GENERATE SPEC"
            )}
          </button>
        </div>
      </div>
    </form>
  );
}
