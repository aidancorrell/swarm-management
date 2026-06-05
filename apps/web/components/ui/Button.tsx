import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/**
 * Design-system Button.
 *
 * Variants:
 *  - primary   solid accent, the one call-to-action per view
 *  - secondary quiet surface button, the workhorse
 *  - ghost     transparent until hover, for toolbars / dense rows
 *  - danger    destructive actions
 *  - outline   hairline border, equal-weight choices
 *
 * Sizes: sm / md / lg, plus `icon` for square icon buttons.
 */
const button = cva(
  [
    "inline-flex items-center justify-center gap-2 whitespace-nowrap select-none",
    "font-medium tracking-[-0.01em] rounded-ds-sm",
    "transition-colors duration-[var(--ds-fast)] ease-[var(--ds-ease)]",
    "disabled:opacity-45 disabled:pointer-events-none",
    "focus-visible:outline-2 focus-visible:outline-offset-2",
  ],
  {
    variants: {
      variant: {
        primary:
          "bg-[var(--ds-accent)] text-[var(--ds-accent-text)] hover:bg-[var(--ds-accent-hover)] active:bg-[var(--ds-accent-press)] shadow-ds-sm",
        secondary:
          "bg-[var(--ds-surface-3)] text-[var(--ds-text)] hover:bg-[var(--ds-surface-4)] border border-[var(--ds-border)]",
        ghost:
          "bg-transparent text-[var(--ds-text-secondary)] hover:bg-[var(--ds-surface-3)] hover:text-[var(--ds-text)]",
        outline:
          "bg-transparent text-[var(--ds-text)] border border-[var(--ds-border-strong)] hover:bg-[var(--ds-surface-3)]",
        danger:
          "bg-[var(--ds-danger)] text-white hover:brightness-110 active:brightness-95",
      },
      size: {
        sm: "h-8 px-3 text-[var(--ds-text-sm)]",
        md: "h-9 px-4 text-[var(--ds-text-sm)]",
        lg: "h-11 px-6 text-[var(--ds-text-base)]",
        icon: "h-9 w-9 p-0",
      },
    },
    defaultVariants: { variant: "primary", size: "md" },
  },
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof button> {}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, ...props }, ref) => (
    <button
      ref={ref}
      className={cn(button({ variant, size }), className)}
      {...props}
    />
  ),
);
Button.displayName = "Button";
