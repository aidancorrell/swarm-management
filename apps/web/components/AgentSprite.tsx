"use client";

/**
 * Per-agent avatar.
 *
 * Refined letter mark on a soft tinted circle in the agent's earth-tone
 * color. The component was originally an 8-bit pixel sprite; the API
 * (`agentId`, `state`, `size`) is preserved so existing call sites
 * don't need to change.
 *
 * State surfaces:
 *  - working — slow accent ring rotates around the avatar
 *  - done    — small sage check in the corner (no pulse — it was annoying)
 *  - failed  — small rust X in the corner
 *  - pending / idle — quiet, no decoration
 */

export type SpriteState = "idle" | "working" | "done" | "failed" | "pending";

interface SpriteProps {
  agentId: string;
  state?: SpriteState;
  size?: number;
}

const LETTERS: Record<string, string> = {
  architect: "A",
  planner: "P",
  scaffolder: "S",
  "backend-coder": "B",
  "frontend-coder": "F",
  tester: "T",
  reviewer: "R",
};

function letterFor(agentId: string): string {
  return LETTERS[agentId] ?? agentId[0]?.toUpperCase() ?? "?";
}

function colorFor(agentId: string): string {
  return `var(--agent-${agentId}, var(--ds-accent, #c8765a))`;
}

export function AgentSprite({ agentId, state = "idle", size = 64 }: SpriteProps) {
  const color = colorFor(agentId);
  const letter = letterFor(agentId);
  const isWorking = state === "working";
  const isDone = state === "done";
  const isFailed = state === "failed";
  const isPending = state === "pending";

  const indicator = size * 0.28;
  const fontSize = Math.max(11, Math.round(size * 0.4));

  return (
    <span
      role="img"
      aria-label={`${agentId} (${state})`}
      style={{
        position: "relative",
        display: "inline-block",
        width: size,
        height: size,
        flexShrink: 0,
      }}
    >
      {/* Working indicator: thin rotating arc behind the avatar. */}
      {isWorking ? (
        <span
          aria-hidden
          style={{
            position: "absolute",
            inset: -3,
            borderRadius: "50%",
            border: "1.5px solid transparent",
            borderTopColor: color,
            borderRightColor: color,
            animation: "agent-spin 1.2s linear infinite",
            opacity: 0.9,
          }}
        />
      ) : null}

      {/* Avatar circle. */}
      <span
        style={{
          position: "absolute",
          inset: 0,
          borderRadius: "50%",
          background: `color-mix(in srgb, ${color} 18%, var(--ds-surface-2, #1c1814))`,
          border: `1px solid color-mix(in srgb, ${color} 50%, transparent)`,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontFamily: "var(--ds-font-sans, system-ui)",
          fontWeight: 600,
          fontSize,
          letterSpacing: "-0.02em",
          color,
          opacity: isPending ? 0.55 : 1,
          transition: "opacity 200ms ease",
        }}
      >
        {letter}
      </span>

      {/* Status indicator: corner glyph. No animation when done — it was annoying. */}
      {(isDone || isFailed) ? (
        <span
          aria-hidden
          style={{
            position: "absolute",
            right: -2,
            bottom: -2,
            width: indicator,
            height: indicator,
            borderRadius: "50%",
            background: isDone
              ? "var(--ds-success, #7a9b5e)"
              : "var(--ds-danger, #c14a3c)",
            color: "var(--ds-bg, #0e0c0a)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            fontFamily: "var(--ds-font-sans, system-ui)",
            fontWeight: 700,
            fontSize: Math.max(8, Math.round(indicator * 0.6)),
            lineHeight: 1,
            border: "1.5px solid var(--ds-bg, #0e0c0a)",
          }}
        >
          {isDone ? "✓" : "×"}
        </span>
      ) : null}

      <style>{`
        @keyframes agent-spin {
          to { transform: rotate(360deg); }
        }
      `}</style>
    </span>
  );
}
