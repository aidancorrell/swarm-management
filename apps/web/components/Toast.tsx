"use client";

/**
 * Minimal toast notification primitive.
 *
 * Why this exists:
 * - Today errors in the app surface inline at the section where they
 *   occurred. If the user is scrolled away, the failure is invisible.
 * - Background async operations (job start, repo ingest, secrets put)
 *   have no acknowledgement on success.
 *
 * Usage:
 *   const toast = useToast();
 *   toast.success("Job started.");
 *   toast.error("Failed to validate plan.", { actionLabel: "Retry", onAction: retry });
 *
 * The provider must wrap the app (set up in `layout.tsx`).
 */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

type ToastLevel = "info" | "success" | "error";

interface ToastAction {
  label: string;
  onAction: () => void;
}

interface Toast {
  id: number;
  level: ToastLevel;
  message: string;
  action?: ToastAction;
}

interface ToastApi {
  info: (msg: string, opts?: { action?: ToastAction; ttlMs?: number }) => void;
  success: (msg: string, opts?: { action?: ToastAction; ttlMs?: number }) => void;
  error: (msg: string, opts?: { action?: ToastAction; ttlMs?: number }) => void;
  dismiss: (id: number) => void;
}

const ToastCtx = createContext<ToastApi | null>(null);

const DEFAULT_TTL_MS: Record<ToastLevel, number> = {
  info: 4000,
  success: 4000,
  error: 8000,
};

let nextId = 1;

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);

  const dismiss = useCallback((id: number) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const push = useCallback(
    (level: ToastLevel, message: string, opts?: { action?: ToastAction; ttlMs?: number }) => {
      const id = nextId++;
      setToasts((prev) => [...prev, { id, level, message, action: opts?.action }]);
      const ttl = opts?.ttlMs ?? DEFAULT_TTL_MS[level];
      if (ttl > 0) setTimeout(() => dismiss(id), ttl);
    },
    [dismiss],
  );

  const api = useMemo<ToastApi>(
    () => ({
      info: (msg, opts) => push("info", msg, opts),
      success: (msg, opts) => push("success", msg, opts),
      error: (msg, opts) => push("error", msg, opts),
      dismiss,
    }),
    [push, dismiss],
  );

  return (
    <ToastCtx.Provider value={api}>
      {children}
      <ToastViewport toasts={toasts} dismiss={dismiss} />
    </ToastCtx.Provider>
  );
}

export function useToast(): ToastApi {
  const ctx = useContext(ToastCtx);
  if (ctx === null) {
    throw new Error("useToast must be used inside <ToastProvider>");
  }
  return ctx;
}

function ToastViewport({
  toasts,
  dismiss,
}: {
  toasts: Toast[];
  dismiss: (id: number) => void;
}) {
  // Render on the client only. Avoids SSR mismatch around nextId.
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  if (!mounted) return null;

  return (
    <div
      aria-live="polite"
      aria-atomic="false"
      className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm pointer-events-none"
    >
      {toasts.map((t) => (
        <div
          key={t.id}
          role={t.level === "error" ? "alert" : "status"}
          className={[
            "pointer-events-auto rounded-ds px-4 py-3 text-[var(--ds-text-sm)] shadow-ds",
            "bg-[var(--ds-surface-2)] text-[var(--ds-text)] border",
            t.level === "error"
              ? "border-[var(--ds-danger)]"
              : t.level === "success"
                ? "border-[color-mix(in_srgb,var(--ds-success)_50%,transparent)]"
                : "border-[var(--ds-border)]",
          ].join(" ")}
        >
          <div className="flex items-start gap-3">
            <span className="font-mono text-xs uppercase opacity-60 shrink-0">
              {t.level}
            </span>
            <p className="flex-1 break-words">{t.message}</p>
            <button
              type="button"
              onClick={() => dismiss(t.id)}
              aria-label="Dismiss"
              className="opacity-60 hover:opacity-100"
            >
              ✕
            </button>
          </div>
          {t.action && (
            <div className="mt-2 flex justify-end">
              <button
                type="button"
                onClick={() => {
                  t.action?.onAction();
                  dismiss(t.id);
                }}
                className="text-xs px-2 py-1 border border-current hover:bg-[var(--accent,#000)] hover:text-[var(--bg-panel,#fff)] transition-colors"
              >
                {t.action.label}
              </button>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
