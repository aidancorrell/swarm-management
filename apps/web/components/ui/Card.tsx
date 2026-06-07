import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/**
 * Surface container. `elevated` lifts off the canvas with a soft
 * shadow; `interactive` adds hover affordance for clickable cards.
 */
const card = cva("rounded-ds border transition-colors duration-[var(--ds-base)]", {
  variants: {
    tone: {
      flat: "bg-[var(--ds-surface-1)] border-[var(--ds-border-subtle)]",
      raised: "bg-[var(--ds-surface-2)] border-[var(--ds-border)]",
      elevated: "bg-[var(--ds-surface-2)] border-[var(--ds-border)] shadow-ds",
    },
    interactive: {
      true: "hover:border-[var(--ds-border-strong)] hover:bg-[var(--ds-surface-3)] cursor-pointer",
      false: "",
    },
    pad: { none: "p-0", sm: "p-4", md: "p-5", lg: "p-7" },
  },
  defaultVariants: { tone: "raised", interactive: false, pad: "md" },
});

export interface CardProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof card> {}

export const Card = React.forwardRef<HTMLDivElement, CardProps>(
  ({ className, tone, interactive, pad, ...props }, ref) => (
    <div
      ref={ref}
      className={cn(card({ tone, interactive, pad }), className)}
      {...props}
    />
  ),
);
Card.displayName = "Card";

export function CardHeader({
  title,
  meta,
  className,
}: {
  title: React.ReactNode;
  meta?: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex items-center justify-between gap-3", className)}>
      <h3 className="text-[var(--ds-text-md)] font-semibold tracking-[-0.02em] text-[var(--ds-text)]">
        {title}
      </h3>
      {meta ? (
        <div className="text-[var(--ds-text-sm)] text-[var(--ds-text-tertiary)]">
          {meta}
        </div>
      ) : null}
    </div>
  );
}
