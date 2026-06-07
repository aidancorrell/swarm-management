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

/**
 * Quiet vertical step indicator. A hairline with small numbered dots,
 * a peek label on hover, and a single clay accent ring for the active
 * step. No glow, no chunk — meant to recede until the user scans it.
 */
export function StepperRail({ steps, onJump }: StepperRailProps) {
  return (
    <aside
      className="fixed left-4 top-1/2 z-40 hidden -translate-y-1/2 flex-col lg:flex xl:left-8"
      aria-label="Section navigation"
    >
      {steps.map((s, i) => {
        const isFirst = i === 0;
        return (
          <div key={s.id} className="flex flex-col items-center">
            {!isFirst && (
              <span
                aria-hidden
                className="block w-px"
                style={{
                  height: 22,
                  background:
                    s.ready
                      ? "var(--ds-border-strong)"
                      : "var(--ds-border-subtle)",
                }}
              />
            )}
            <button
              type="button"
              onClick={() => onJump(s.id)}
              disabled={!s.ready}
              title={s.label}
              className={cn(
                "group relative flex items-center bg-transparent p-0",
                s.ready ? "cursor-pointer" : "cursor-not-allowed opacity-50",
              )}
            >
              <Dot step={s} />
              <span
                className="pointer-events-none ml-3 whitespace-nowrap rounded-ds-sm border px-2 py-1 text-[11px] font-medium opacity-0 transition-opacity group-hover:opacity-100"
                style={{
                  background: "var(--ds-surface-2)",
                  borderColor: "var(--ds-border)",
                  color: "var(--ds-text)",
                  fontFamily: "var(--ds-font-sans)",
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

function Dot({ step }: { step: RailStep }) {
  const isActive = step.active;
  const { state, num } = step;

  // Visual model:
  //  - active   = clay-filled, soft accent ring
  //  - done     = sage outline with check
  //  - failed   = rust outline with ×
  //  - in-progress (but not active) = clay outline
  //  - pending  = quiet outline
  const styles: React.CSSProperties = {
    width: 22,
    height: 22,
    borderRadius: "50%",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    fontFamily: "var(--ds-font-sans)",
    fontSize: 11,
    fontWeight: 600,
    border: "1px solid",
    transition: "all 150ms cubic-bezier(0.2, 0, 0, 1)",
  };

  if (state === "done") {
    Object.assign(styles, {
      borderColor: "var(--ds-success)",
      background: "var(--ds-success-soft)",
      color: "var(--ds-success)",
    });
  } else if (state === "failed") {
    Object.assign(styles, {
      borderColor: "var(--ds-danger)",
      background: "var(--ds-danger-soft)",
      color: "var(--ds-danger)",
    });
  } else if (isActive || state === "in-progress") {
    Object.assign(styles, {
      borderColor: "var(--ds-accent)",
      background: isActive ? "var(--ds-accent)" : "transparent",
      color: isActive ? "var(--ds-accent-text)" : "var(--ds-accent)",
      boxShadow: isActive
        ? "0 0 0 3px var(--ds-accent-soft)"
        : "none",
    });
  } else {
    Object.assign(styles, {
      borderColor: "var(--ds-border)",
      background: "transparent",
      color: "var(--ds-text-tertiary)",
    });
  }

  return (
    <span style={styles}>
      {state === "done" ? "✓" : state === "failed" ? "×" : num}
    </span>
  );
}
