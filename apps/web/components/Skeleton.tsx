/**
 * Minimal skeleton primitives.
 *
 * The app today shows "█ LOADING…" blinking text. That's playful for
 * the arcade theme but reads as broken in Studio. Use these blocks for
 * structured loading states (lists, cards, dropdowns).
 */

import { cn } from "@/lib/utils";

interface SkeletonProps {
  className?: string;
  "aria-label"?: string;
}

export function Skeleton({ className, ...rest }: SkeletonProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn(
        "animate-pulse bg-[var(--border-color,#e5e5e5)] rounded-none",
        className,
      )}
      {...rest}
    />
  );
}

export function SkeletonRow({
  width = "100%",
  height = "1rem",
  className,
}: {
  width?: string;
  height?: string;
  className?: string;
}) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn(
        "block animate-pulse bg-[var(--border-color,#e5e5e5)]",
        className,
      )}
      style={{ width, height }}
    />
  );
}

export function SkeletonList({
  rows = 3,
  rowHeight = "1.5rem",
  gap = "0.5rem",
  className,
}: {
  rows?: number;
  rowHeight?: string;
  gap?: string;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col", className)} style={{ gap }}>
      {Array.from({ length: rows }).map((_, i) => (
        <SkeletonRow key={i} height={rowHeight} />
      ))}
    </div>
  );
}
