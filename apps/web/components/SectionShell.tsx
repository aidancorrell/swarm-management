"use client";

import { ReactNode } from "react";
import { cn } from "@/lib/utils";

interface SectionShellProps {
  id: string;
  num: number;
  title: string;
  subtitle?: string;
  /** When false, content is replaced with a locked placeholder. */
  unlocked: boolean;
  /** Text shown inside the locked placeholder. */
  lockedReason?: string;
  /** Optional ribbon shown next to the title (e.g. "running", "done"). */
  status?: { label: string; tone: "info" | "success" | "warn" | "danger" };
  children: ReactNode;
}

const TONE_COLOR: Record<NonNullable<SectionShellProps["status"]>["tone"], string> = {
  info:    "var(--blue-bright)",
  success: "var(--green-bright)",
  warn:    "var(--amber)",
  danger:  "var(--red-bright)",
};

export function SectionShell({
  id,
  num,
  title,
  subtitle,
  unlocked,
  lockedReason,
  status,
  children,
}: SectionShellProps) {
  return (
    <section
      id={id}
      data-snap
      className="min-h-screen flex flex-col justify-start py-12 lg:py-20"
      style={{ scrollMarginTop: 0 }}
    >
      <div className="w-full max-w-4xl mx-auto px-4 lg:px-8 flex flex-col gap-6">
        {/* Section header */}
        <header className="flex items-end justify-between gap-4 flex-wrap">
          <div>
            <div
              style={{
                fontFamily: "var(--font-heading)",
                fontSize: "0.7em",
                letterSpacing: "0.15em",
                color: "var(--text-dim)",
                marginBottom: 4,
              }}
            >
              STAGE {String(num).padStart(2, "0")}
            </div>
            <h2
              style={{
                fontFamily: "var(--font-heading)",
                fontSize: "1.6em",
                color: "var(--text-gold)",
                letterSpacing: "0.06em",
                lineHeight: 1.2,
              }}
              className="text-glow-gold"
            >
              {title}
            </h2>
            {subtitle && (
              <p
                style={{
                  fontFamily: "var(--font-body)",
                  fontSize: "1em",
                  color: "var(--text-dim)",
                  marginTop: 6,
                  maxWidth: 600,
                  lineHeight: 1.4,
                }}
              >
                {subtitle}
              </p>
            )}
          </div>

          {status && (
            <span
              style={{
                fontFamily: "var(--font-heading)",
                fontSize: "0.7em",
                letterSpacing: "0.1em",
                color: TONE_COLOR[status.tone],
                border: `2px solid ${TONE_COLOR[status.tone]}`,
                padding: "4px 10px",
                background: `color-mix(in srgb, ${TONE_COLOR[status.tone]} 14%, transparent)`,
                borderRadius: "var(--panel-radius)",
                textTransform: "uppercase",
              }}
            >
              {status.label}
            </span>
          )}
        </header>

        {/* Body */}
        <div className={cn("flex flex-col gap-4", !unlocked && "select-none")}>
          {unlocked ? (
            children
          ) : (
            <LockedPlaceholder reason={lockedReason} />
          )}
        </div>
      </div>
    </section>
  );
}

function LockedPlaceholder({ reason }: { reason?: string }) {
  return (
    <div
      className="pixel-box flex flex-col items-center justify-center text-center"
      style={{
        padding: "48px 24px",
        minHeight: 220,
        opacity: 0.7,
      }}
    >
      <div
        style={{
          fontSize: 48,
          marginBottom: 12,
          color: "var(--text-dim)",
          lineHeight: 1,
        }}
        aria-hidden
      >
        🔒
      </div>
      <div
        style={{
          fontFamily: "var(--font-heading)",
          fontSize: "0.85em",
          color: "var(--text-dim)",
          letterSpacing: "0.08em",
          textTransform: "uppercase",
          marginBottom: 8,
        }}
      >
        LOCKED
      </div>
      <div
        style={{
          fontFamily: "var(--font-body)",
          fontSize: "1em",
          color: "var(--text-dim)",
          maxWidth: 400,
          lineHeight: 1.5,
        }}
      >
        {reason ?? "Complete the previous stage to unlock this section."}
      </div>
    </div>
  );
}
