import {
  Button,
  Card,
  CardHeader,
  Badge,
  StatusBadge,
  Input,
  Textarea,
  Field,
  Spinner,
  Progress,
} from "@/components/ui";

/**
 * Living style guide for the swarm design system. Visit /design.
 *
 * Wrapped in `.ds-root` so it renders the dark-first token set
 * regardless of the legacy global theme — a safe, isolated surface
 * to review the redesign before rolling primitives into production
 * screens.
 */
export const metadata = { title: "swarm — design system" };

const SWATCHES: { name: string; var: string }[] = [
  { name: "bg", var: "--ds-bg" },
  { name: "surface-1", var: "--ds-surface-1" },
  { name: "surface-2", var: "--ds-surface-2" },
  { name: "surface-3", var: "--ds-surface-3" },
  { name: "surface-4", var: "--ds-surface-4" },
  { name: "accent", var: "--ds-accent" },
  { name: "success", var: "--ds-success" },
  { name: "warning", var: "--ds-warning" },
  { name: "danger", var: "--ds-danger" },
  { name: "info", var: "--ds-info" },
];

const TYPE = [
  { label: "Display / 64", cls: "text-[var(--ds-text-3xl)] font-semibold tracking-[-0.03em]" },
  { label: "Page title / 30", cls: "text-[var(--ds-text-xl)] font-semibold tracking-[-0.02em]" },
  { label: "Section / 22", cls: "text-[var(--ds-text-lg)] font-semibold tracking-[-0.02em]" },
  { label: "Lead / 17", cls: "text-[var(--ds-text-md)] text-[var(--ds-text-secondary)]" },
  { label: "Body / 15", cls: "text-[var(--ds-text-base)]" },
  { label: "Mono / 13", cls: "text-[var(--ds-text-sm)] font-mono text-[var(--ds-text-secondary)]" },
];

// A small mock execution DAG to demonstrate the dense "data" surface.
const TASKS = [
  { id: "t1", title: "Scaffold project structure", agent: "scaffolder", wave: 0, status: "completed" },
  { id: "t2", title: "Implement REST API layer", agent: "backend-coder", wave: 1, status: "completed" },
  { id: "t3", title: "Build dashboard UI", agent: "frontend-coder", wave: 1, status: "running" },
  { id: "t4", title: "Write integration tests", agent: "tester", wave: 2, status: "pending" },
  { id: "t5", title: "Review & harden", agent: "reviewer", wave: 2, status: "pending" },
];

function Section({
  eyebrow,
  title,
  children,
}: {
  eyebrow: string;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section className="mx-auto w-full max-w-5xl px-6 py-14 border-t border-[var(--ds-border-subtle)]">
      <p className="mb-1 text-[var(--ds-text-xs)] font-medium uppercase tracking-[0.18em] text-[var(--ds-accent)]">
        {eyebrow}
      </p>
      <h2 className="mb-8 text-[var(--ds-text-lg)] font-semibold tracking-[-0.02em]">
        {title}
      </h2>
      {children}
    </section>
  );
}

export default function DesignSystemPage() {
  return (
    <main className="ds-root min-h-screen">
      {/* ── Hero (editorial calm) ─────────────────────────────── */}
      <header className="ds-aurora border-b border-[var(--ds-border-subtle)]">
        <div className="mx-auto w-full max-w-5xl px-6 pt-20 pb-24">
          <div className="mb-6 inline-flex items-center gap-2">
            <span className="grid h-7 w-7 place-items-center rounded-ds-sm bg-[var(--ds-accent)] text-[13px] font-bold text-white">
              s
            </span>
            <span className="text-[var(--ds-text-md)] font-semibold tracking-[-0.02em]">
              swarm
            </span>
            <Badge tone="accent" className="ml-1">design system</Badge>
          </div>
          <h1 className="max-w-2xl text-[var(--ds-text-2xl)] font-semibold leading-[1.05] tracking-[-0.03em]">
            From prompt to PR,
            <br />
            <span className="text-[var(--ds-text-secondary)]">or prompt to project.</span>
          </h1>
          <p className="mt-5 max-w-xl text-[var(--ds-text-md)] text-[var(--ds-text-secondary)]">
            A self-hostable platform that orchestrates specialised agents to build
            software from a single prompt. This page is the visual foundation for
            the redesigned interface.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Button size="lg">Start a build</Button>
            <Button size="lg" variant="outline">
              Read the docs
            </Button>
          </div>
        </div>
      </header>

      {/* ── Foundations: color ────────────────────────────────── */}
      <Section eyebrow="Foundations" title="Color">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
          {SWATCHES.map((s) => (
            <div key={s.name}>
              <div
                className="h-16 w-full rounded-ds border border-[var(--ds-border)]"
                style={{ background: `var(${s.var})` }}
              />
              <div className="mt-2 text-[var(--ds-text-sm)]">{s.name}</div>
              <div className="font-mono text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
                {s.var}
              </div>
            </div>
          ))}
        </div>
      </Section>

      {/* ── Foundations: type ─────────────────────────────────── */}
      <Section eyebrow="Foundations" title="Typography">
        <div className="space-y-5">
          {TYPE.map((t) => (
            <div
              key={t.label}
              className="flex flex-col gap-1 border-b border-[var(--ds-border-subtle)] pb-5 sm:flex-row sm:items-baseline sm:gap-8"
            >
              <span className="w-32 shrink-0 font-mono text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
                {t.label}
              </span>
              <span className={t.cls}>The swarm builds it.</span>
            </div>
          ))}
        </div>
      </Section>

      {/* ── Components: buttons & badges ───────────────────────── */}
      <Section eyebrow="Components" title="Buttons & status">
        <div className="space-y-8">
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="primary">Primary</Button>
            <Button variant="secondary">Secondary</Button>
            <Button variant="outline">Outline</Button>
            <Button variant="ghost">Ghost</Button>
            <Button variant="danger">Danger</Button>
            <Button disabled>Disabled</Button>
            <Button variant="secondary">
              <Spinner size={14} /> Working
            </Button>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status="running" />
            <StatusBadge status="completed" />
            <StatusBadge status="failed" />
            <StatusBadge status="pending" />
            <StatusBadge status="skipped" />
            <Badge tone="accent">greenfield</Badge>
            <Badge tone="neutral">local repo</Badge>
          </div>
        </div>
      </Section>

      {/* ── Components: forms ─────────────────────────────────── */}
      <Section eyebrow="Components" title="Inputs">
        <div className="grid gap-6 sm:grid-cols-2">
          <Field label="Project name" hint="Lowercase, no spaces.">
            <Input placeholder="fortune-cookie-cli" />
          </Field>
          <Field label="Target directory" hint="Absolute path the orchestrator writes into.">
            <Input placeholder="~/projects/x" defaultValue="~/projects/fortune" />
          </Field>
          <Field
            label="Build prompt"
            hint="Describe what to build. The architect turns this into a spec."
            className="sm:col-span-2"
          >
            <Textarea
              rows={3}
              placeholder="Build a CLI that prints a random fortune cookie message…"
            />
          </Field>
        </div>
      </Section>

      {/* ── Composition: job dashboard (refined-functional) ───── */}
      <Section eyebrow="Composition" title="Job dashboard">
        <Card tone="elevated" pad="none" className="overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--ds-border-subtle)] px-5 py-4">
            <div className="flex items-center gap-3">
              <CardHeader title="fortune-cookie-cli" />
              <Badge tone="accent">greenfield</Badge>
            </div>
            <div className="flex items-center gap-3">
              <StatusBadge status="running" />
              <span className="ds-tabular font-mono text-[var(--ds-text-sm)] text-[var(--ds-text-tertiary)]">
                job_8f3a91c4
              </span>
            </div>
          </div>

          <div className="flex items-center gap-4 px-5 py-4">
            <Progress value={0.6} className="max-w-md" />
            <span className="ds-tabular text-[var(--ds-text-sm)] text-[var(--ds-text-secondary)]">
              3 / 5 tasks
            </span>
          </div>

          {/* Dense execution table */}
          <table className="w-full border-t border-[var(--ds-border-subtle)] text-left text-[var(--ds-text-sm)]">
            <thead className="text-[var(--ds-text-xs)] uppercase tracking-[0.08em] text-[var(--ds-text-tertiary)]">
              <tr className="[&>th]:px-5 [&>th]:py-2.5 [&>th]:font-medium">
                <th className="w-16">Wave</th>
                <th>Task</th>
                <th className="w-48">Agent</th>
                <th className="w-32">Status</th>
              </tr>
            </thead>
            <tbody className="ds-tabular">
              {TASKS.map((t) => (
                <tr
                  key={t.id}
                  className="border-t border-[var(--ds-border-subtle)] transition-colors hover:bg-[var(--ds-surface-3)] [&>td]:px-5 [&>td]:py-3"
                >
                  <td className="font-mono text-[var(--ds-text-tertiary)]">
                    W{t.wave}
                  </td>
                  <td className="text-[var(--ds-text)]">{t.title}</td>
                  <td>
                    <span className="inline-flex items-center gap-2 text-[var(--ds-text-secondary)]">
                      <span className="h-2 w-2 rounded-full bg-[var(--ds-accent)]" />
                      {t.agent}
                    </span>
                  </td>
                  <td>
                    <StatusBadge status={t.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>

        {/* Empty-state demonstration on canvas texture */}
        <div className="ds-grid-texture mt-8 grid place-items-center rounded-ds border border-[var(--ds-border-subtle)] py-16 text-center">
          <div>
            <p className="text-[var(--ds-text-md)] font-medium">No jobs yet</p>
            <p className="mt-1 text-[var(--ds-text-sm)] text-[var(--ds-text-tertiary)]">
              Describe what you want to build to start your first run.
            </p>
            <Button className="mt-5" variant="secondary" size="sm">
              New build
            </Button>
          </div>
        </div>
      </Section>

      <footer className="mx-auto w-full max-w-5xl px-6 py-12 text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
        swarm design system · dark-first · namespaced under{" "}
        <code className="font-mono">.ds-root</code>
      </footer>
    </main>
  );
}
