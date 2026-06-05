import * as React from "react";
import { cn } from "@/lib/utils";

const base =
  "w-full rounded-ds-sm bg-[var(--ds-surface-1)] border border-[var(--ds-border)] text-[var(--ds-text)] placeholder:text-[var(--ds-text-tertiary)] transition-colors duration-[var(--ds-fast)] focus:border-[var(--ds-accent)] focus-visible:outline-none disabled:opacity-50";

export const Input = React.forwardRef<
  HTMLInputElement,
  React.InputHTMLAttributes<HTMLInputElement>
>(({ className, ...props }, ref) => (
  <input
    ref={ref}
    className={cn(base, "h-9 px-3 text-[var(--ds-text-sm)]", className)}
    {...props}
  />
));
Input.displayName = "Input";

export const Textarea = React.forwardRef<
  HTMLTextAreaElement,
  React.TextareaHTMLAttributes<HTMLTextAreaElement>
>(({ className, ...props }, ref) => (
  <textarea
    ref={ref}
    className={cn(base, "px-3 py-2.5 text-[var(--ds-text-base)] leading-relaxed resize-y", className)}
    {...props}
  />
));
Textarea.displayName = "Textarea";

/** Field wrapper: label + optional hint, consistent vertical rhythm. */
export function Field({
  label,
  hint,
  htmlFor,
  children,
  className,
}: {
  label: string;
  hint?: string;
  htmlFor?: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col gap-1.5", className)}>
      <label
        htmlFor={htmlFor}
        className="text-[var(--ds-text-sm)] font-medium text-[var(--ds-text-secondary)]"
      >
        {label}
      </label>
      {children}
      {hint ? (
        <p className="text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
          {hint}
        </p>
      ) : null}
    </div>
  );
}
