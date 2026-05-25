"use client";

import { useState } from "react";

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
