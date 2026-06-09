"use client";

import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Button, Card, Spinner, Textarea } from "@/components/ui";
import { SkeletonRow } from "@/components/Skeleton";

type Tab = "preview" | "edit";

export function SpecEditor({
  value,
  onChange,
  busy,
  streaming,
  onApprove,
  onReset,
}: {
  value: string;
  onChange: (next: string) => void;
  busy: boolean;
  streaming: boolean;
  onApprove: () => void;
  onReset: () => void;
}) {
  const [tab, setTab] = useState<Tab>("preview");
  const showTabs = !streaming;

  return (
    <Card tone="raised" pad="none" className="overflow-hidden">
      <div className="flex items-center justify-between gap-3 border-b border-[var(--ds-border-subtle)] px-5 py-3">
        <div className="flex items-center gap-2">
          <span className="text-[var(--ds-text-sm)] font-semibold text-[var(--ds-text)]">
            Spec
          </span>
          {streaming ? (
            <span className="flex items-center gap-2 text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
              <Spinner size={12} /> drafting…
            </span>
          ) : null}
        </div>
        {showTabs ? <TabToggle tab={tab} onChange={setTab} /> : null}
      </div>

      <div className="space-y-5 p-5">
        {streaming || tab === "preview" ? (
          <div
            className="prose max-w-none rounded-ds border"
            style={{
              background: "var(--ds-surface-1)",
              borderColor: "var(--ds-border-subtle)",
              padding: 18,
              minHeight: 140,
            }}
          >
            {value ? (
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{value}</ReactMarkdown>
            ) : streaming ? (
              <div
                className="flex flex-col gap-3"
                aria-label="Drafting the spec…"
              >
                <SkeletonRow width="42%" height="1.25rem" />
                <SkeletonRow width="92%" height="0.85rem" />
                <SkeletonRow width="80%" height="0.85rem" />
                <SkeletonRow width="88%" height="0.85rem" />
                <SkeletonRow width="35%" height="1rem" className="mt-3" />
                <SkeletonRow width="78%" height="0.85rem" />
                <SkeletonRow width="64%" height="0.85rem" />
              </div>
            ) : (
              <p
                className="m-0 text-[var(--ds-text-sm)] italic"
                style={{ color: "var(--ds-text-tertiary)", fontFamily: "var(--ds-font-serif)" }}
              >
                I&apos;ll write the spec here once we get going.
              </p>
            )}
          </div>
        ) : (
          <Textarea
            value={value}
            onChange={(e) => onChange(e.target.value)}
            rows={22}
            placeholder="Edit the spec…"
          />
        )}

        {!streaming && value ? (
          <div className="flex flex-wrap items-center gap-3">
            <Button onClick={onApprove} disabled={busy}>
              {busy ? (
                <>
                  <Spinner size={14} /> Planning…
                </>
              ) : (
                "Looks good — plan it"
              )}
            </Button>
            <Button variant="ghost" onClick={onReset}>
              ← Start over
            </Button>
          </div>
        ) : null}
      </div>
    </Card>
  );
}

function TabToggle({
  tab,
  onChange,
}: {
  tab: Tab;
  onChange: (t: Tab) => void;
}) {
  return (
    <div
      role="tablist"
      aria-label="Spec view"
      className="inline-flex rounded-ds-sm border border-[var(--ds-border)] p-0.5"
      style={{ background: "var(--ds-surface-1)" }}
    >
      {(["preview", "edit"] as Tab[]).map((t) => {
        const active = tab === t;
        return (
          <button
            key={t}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange(t)}
            className="rounded-ds-sm px-3 py-1 text-[12px] font-medium capitalize transition-colors"
            style={{
              background: active ? "var(--ds-accent)" : "transparent",
              color: active ? "var(--ds-accent-text)" : "var(--ds-text-secondary)",
              cursor: "pointer",
            }}
          >
            {t}
          </button>
        );
      })}
    </div>
  );
}
