"use client";

import { useState } from "react";

import { cn } from "@/lib/utils";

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
      className="flex flex-col gap-3"
    >
      <textarea
        value={prompt}
        onChange={(e) => setPrompt(e.target.value)}
        placeholder="e.g. A CLI that converts CSV files to nicely-formatted Markdown tables."
        rows={5}
        className={cn(
          "w-full resize-y rounded-md border border-slate-300 bg-white p-3",
          "font-mono text-sm focus:border-accent focus:outline-none",
          "focus:ring-1 focus:ring-accent",
        )}
        disabled={disabled}
      />
      <div>
        <button
          type="submit"
          disabled={disabled || !prompt.trim()}
          className={cn(
            "rounded-md bg-accent px-4 py-2 text-sm font-medium text-white",
            "disabled:cursor-not-allowed disabled:opacity-50",
          )}
        >
          Generate spec
        </button>
      </div>
    </form>
  );
}
