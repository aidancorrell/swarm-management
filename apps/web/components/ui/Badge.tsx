import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/**
 * Status badge. Tones map to the functional palette; `dot` renders a
 * leading status dot (with a soft pulse for the `running` tone).
 */
const badge = cva(
  "inline-flex items-center gap-1.5 rounded-ds-sm border px-2 py-0.5 text-[var(--ds-text-xs)] font-medium tracking-[0.01em] whitespace-nowrap",
  {
    variants: {
      tone: {
        neutral:
          "border-[var(--ds-border)] bg-[var(--ds-surface-3)] text-[var(--ds-text-secondary)]",
        accent:
          "border-transparent bg-[var(--ds-accent-soft)] text-[var(--ds-accent)]",
        success:
          "border-transparent bg-[var(--ds-success-soft)] text-[var(--ds-success)]",
        warning:
          "border-transparent bg-[var(--ds-warning-soft)] text-[var(--ds-warning)]",
        danger:
          "border-transparent bg-[var(--ds-danger-soft)] text-[var(--ds-danger)]",
        info: "border-transparent bg-[var(--ds-info-soft)] text-[var(--ds-info)]",
      },
    },
    defaultVariants: { tone: "neutral" },
  },
);

const DOT: Record<string, string> = {
  neutral: "bg-[var(--ds-text-tertiary)]",
  accent: "bg-[var(--ds-accent)]",
  success: "bg-[var(--ds-success)]",
  warning: "bg-[var(--ds-warning)]",
  danger: "bg-[var(--ds-danger)]",
  info: "bg-[var(--ds-info)]",
};

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badge> {
  dot?: boolean;
  pulse?: boolean;
}

export function Badge({
  className,
  tone = "neutral",
  dot,
  pulse,
  children,
  ...props
}: BadgeProps) {
  return (
    <span className={cn(badge({ tone }), className)} {...props}>
      {dot ? (
        <span className="relative flex h-1.5 w-1.5">
          {pulse ? (
            <span
              className={cn(
                "absolute inline-flex h-full w-full animate-ping rounded-full opacity-60",
                DOT[tone ?? "neutral"],
              )}
            />
          ) : null}
          <span
            className={cn(
              "relative inline-flex h-1.5 w-1.5 rounded-full",
              DOT[tone ?? "neutral"],
            )}
          />
        </span>
      ) : null}
      {children}
    </span>
  );
}

/** Maps a job/task status string to the right badge tone + label. */
export function StatusBadge({ status }: { status: string }) {
  const s = status.toLowerCase();
  const map: Record<string, { tone: BadgeProps["tone"]; pulse?: boolean }> = {
    running: { tone: "info", pulse: true },
    completed: { tone: "success" },
    failed: { tone: "danger" },
    pending: { tone: "neutral" },
    skipped: { tone: "warning" },
  };
  const { tone, pulse } = map[s] ?? { tone: "neutral" };
  return (
    <Badge tone={tone} dot pulse={pulse} className="uppercase">
      {status}
    </Badge>
  );
}
