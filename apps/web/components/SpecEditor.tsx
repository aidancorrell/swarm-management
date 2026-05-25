"use client";

import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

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
    <section className="pixel-box overflow-hidden space-y-0">
      <div className="pixel-titlebar justify-between">
        <span>
          TECH SPEC
          {streaming && (
            <span style={{ color: "#4fc3f7", marginLeft: 8 }}>
              <span className="cursor-blink">█</span> STREAMING…
            </span>
          )}
        </span>
        {showEdit && (
          <div className="flex" style={{ gap: 0 }}>
            {(["preview", "edit"] as Tab[]).map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setTab(t)}
                style={{
                  fontFamily: "'Press Start 2P', monospace",
                  fontSize: 7,
                  padding: "4px 10px",
                  background: tab === t ? "#ffd700" : "transparent",
                  color: tab === t ? "#070b14" : "#4a6fa5",
                  border: `1px solid ${tab === t ? "#ffd700" : "#1a2a4a"}`,
                  cursor: "pointer",
                  letterSpacing: "0.06em",
                }}
              >
                {t.toUpperCase()}
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="p-4 space-y-4">
        {streaming || tab === "preview" ? (
          <div
            className="prose max-w-none pixel-box-sunken"
            style={{ padding: 16, minHeight: 120 }}
          >
            {value ? (
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{value}</ReactMarkdown>
            ) : (
              <p style={{ fontFamily: "'VT323', monospace", fontSize: 14, color: "#2a4060" }}>
                {streaming ? "Drafting…" : "Spec will appear here."}
              </p>
            )}
          </div>
        ) : (
          <textarea
            value={value}
            onChange={(e) => onChange(e.target.value)}
            rows={24}
            className="input-pixel"
          />
        )}

        {!streaming && value && (
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={onApprove}
              disabled={busy}
              className="btn-pixel btn-pixel-green"
            >
              {busy ? (
                <span className="flex items-center gap-2">
                  <span className="cursor-blink">█</span> PLANNING…
                </span>
              ) : (
                "▶ APPROVE & GENERATE PLAN"
              )}
            </button>
            <button
              type="button"
              onClick={onReset}
              className="btn-pixel btn-pixel-secondary"
            >
              ← START OVER
            </button>
          </div>
        )}
      </div>
    </section>
  );
}
