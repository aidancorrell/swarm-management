"use client";

import { ReactNode } from "react";
import { cn } from "@/lib/utils";
import { StatusBadge } from "@/components/ui";

interface SectionShellProps {
  id: string;
  num: number;
  title: string;
  subtitle?: string;
  /** When false, content is replaced with a calm placeholder. */
  unlocked: boolean;
  /** Text shown inside the placeholder when locked. */
  lockedReason?: string;
  /** Optional status pill next to the title. */
  status?: { label: string; tone: "info" | "success" | "warn" | "danger" };
  children: ReactNode;
}

const TONE_TO_STATUS: Record<NonNullable<SectionShellProps["status"]>["tone"], string> = {
  info: "running",
  success: "completed",
  warn: "pending",
  danger: "failed",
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
      className="flex min-h-screen flex-col justify-start py-12 lg:py-20"
      style={{ scrollMarginTop: 0 }}
    >
      <div className="mx-auto flex w-full max-w-4xl flex-col gap-7 px-4 lg:px-8">
        {/* Section header — calm, editorial. */}
        <header className="flex flex-wrap items-end justify-between gap-4">
          <div className="min-w-0 max-w-2xl">
            <p
              className="mb-3 font-mono"
              style={{
                fontSize: 11,
                color: "var(--ds-text-tertiary)",
                letterSpacing: "0.04em",
              }}
            >
              Step {num} of 4
            </p>
            <h2
              className="font-semibold tracking-[-0.025em]"
              style={{
                fontSize: "var(--ds-text-xl)",
                color: "var(--ds-text)",
                lineHeight: 1.1,
              }}
            >
              {title}
            </h2>
            {subtitle ? (
              <p
                className="mt-2 leading-relaxed"
                style={{
                  fontSize: "var(--ds-text-md)",
                  color: "var(--ds-text-secondary)",
                }}
              >
                {subtitle}
              </p>
            ) : null}
          </div>

          {status ? (
            <StatusBadge
              status={status.label || TONE_TO_STATUS[status.tone]}
            />
          ) : null}
        </header>

        {/* Body */}
        <div className={cn("flex flex-col gap-4", !unlocked && "select-none")}>
          {unlocked ? children : <LockedPlaceholder reason={lockedReason} />}
        </div>
      </div>
    </section>
  );
}

function LockedPlaceholder({ reason }: { reason?: string }) {
  return (
    <div
      className="flex flex-col items-center justify-center rounded-ds border text-center"
      style={{
        background: "var(--ds-surface-1)",
        borderColor: "var(--ds-border-subtle)",
        padding: "56px 24px",
        minHeight: 200,
      }}
    >
      <p
        className="font-medium"
        style={{
          fontSize: "var(--ds-text-md)",
          color: "var(--ds-text-secondary)",
        }}
      >
        Not quite yet
      </p>
      <p
        className="mt-1.5 max-w-md leading-relaxed"
        style={{
          fontSize: "var(--ds-text-sm)",
          color: "var(--ds-text-tertiary)",
        }}
      >
        {reason ?? "Finish the previous step and I'll open this one up."}
      </p>
    </div>
  );
}
