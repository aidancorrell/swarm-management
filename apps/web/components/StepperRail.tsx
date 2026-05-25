"use client";

import { cn } from "@/lib/utils";

export interface RailStep {
  id: string;
  num: number;
  label: string;
  ready: boolean;
  active: boolean;
  state: "pending" | "in-progress" | "done" | "failed";
}

interface StepperRailProps {
  steps: RailStep[];
  onJump: (id: string) => void;
}

export function StepperRail({ steps, onJump }: StepperRailProps) {
  return (
    <aside
      className="hidden lg:flex fixed left-4 xl:left-8 top-1/2 -translate-y-1/2 z-40 flex-col"
      aria-label="Section navigation"
      style={{ gap: 0 }}
    >
      {steps.map((s, i) => {
        const isFirst = i === 0;
        const isLast = i === steps.length - 1;
        return (
          <div key={s.id} className="flex flex-col items-center">
            {/* connector line above (not for first) */}
            {!isFirst && (
              <div
                style={{
                  width: 2,
                  height: 28,
                  background: s.ready
                    ? "var(--gold-dim)"
                    : "var(--border-hi)",
                  opacity: s.ready ? 1 : 0.3,
                }}
              />
            )}

            <button
              type="button"
              onClick={() => onJump(s.id)}
              disabled={!s.ready}
              className={cn(
                "group relative flex items-center transition-opacity",
                !s.ready && "opacity-40 cursor-not-allowed",
              )}
              style={{
                background: "transparent",
                border: "none",
                padding: 0,
                cursor: s.ready ? "pointer" : "not-allowed",
              }}
              title={s.label}
            >
              {/* status box */}
              <span
                style={{
                  width: 36,
                  height: 36,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontFamily: "var(--font-heading)",
                  fontSize: "0.9em",
                  fontWeight: "bold",
                  border: `2px solid ${
                    s.active
                      ? "var(--gold)"
                      : s.state === "done"
                        ? "var(--green-bright)"
                        : s.state === "failed"
                          ? "var(--red-bright)"
                          : "var(--border-hi)"
                  }`,
                  background: s.active
                    ? "color-mix(in srgb, var(--gold) 18%, var(--bg-panel))"
                    : s.state === "done"
                      ? "color-mix(in srgb, var(--green-bright) 18%, var(--bg-panel))"
                      : "var(--bg-panel)",
                  color: s.active
                    ? "var(--gold)"
                    : s.state === "done"
                      ? "var(--green-bright)"
                      : s.state === "failed"
                        ? "var(--red-bright)"
                        : "var(--text-dim)",
                  boxShadow: s.active
                    ? "0 0 12px color-mix(in srgb, var(--gold) 40%, transparent)"
                    : "2px 2px 0 var(--border-lo)",
                  transition: "all 0.2s",
                  borderRadius: "var(--panel-radius)",
                }}
              >
                {s.state === "done" ? "✓" : s.state === "in-progress" ? (
                  <span className="cursor-blink">●</span>
                ) : s.num}
              </span>

              {/* hover label */}
              <span
                className="ml-3 opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none whitespace-nowrap"
                style={{
                  fontFamily: "var(--font-heading)",
                  fontSize: "0.7em",
                  letterSpacing: "0.08em",
                  textTransform: "uppercase",
                  color: s.active ? "var(--gold)" : "var(--text-dim)",
                  background: "var(--bg-panel)",
                  border: "1px solid var(--border-hi)",
                  padding: "4px 8px",
                  borderRadius: "var(--panel-radius)",
                  boxShadow: "2px 2px 0 var(--border-lo)",
                }}
              >
                {s.label}
              </span>
            </button>
          </div>
        );
      })}
    </aside>
  );
}
