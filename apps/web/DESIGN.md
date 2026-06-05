# swarm design system

Dark-first, semantic token foundation for the redesigned web UI.
Aesthetic: **editorial calm** (Apple / Claude) on entry surfaces,
**refined-functional density** (Linear / dbt / GitHub) on data
surfaces. One confident accent; battle-tested functional colors for
status; soft elevation; restrained motion.

## How to review

```bash
pnpm --filter @swarm/web dev
# open http://localhost:3000/design
```

`/design` is a living style guide: palette, type scale, every
primitive, and a composed "job dashboard" showing the dense data
surface. It's wrapped in `.ds-root` so it renders the new dark theme
regardless of the legacy global theme — nothing in production is
touched yet.

## Architecture

- **`app/design-system.css`** — the token layer, namespaced under
  `.ds-root`. Coexists with the legacy 8-theme pixel system in
  `globals.css` (no overrides). Surfaces, borders, text, one accent,
  functional/status colors, a modular type scale, radius, elevation,
  motion. **To rebrand, change `--ds-accent` in one place.**
- **`tailwind.config.ts`** — additive semantic names (`bg-ds-surface-2`,
  `text-ds-secondary`, `rounded-ds`, `shadow-ds`, `font-sans/mono`)
  that resolve to the CSS vars. No existing names removed.
- **`components/ui/`** — CVA-based primitives: `Button`, `Card` +
  `CardHeader`, `Badge` + `StatusBadge`, `Input`/`Textarea`/`Field`,
  `Spinner`/`Progress`. Import from `@/components/ui`.

## Migration path (not yet done)

The legacy screens (`/app`, `/app/jobs/[id]`, settings, landing) still
use the `.pixel-*` classes. Rollout plan, screen by screen, once the
direction is approved:

1. Wrap the screen's root in `.ds-root`.
2. Replace `.pixel-box` → `<Card>`, `.btn-pixel` → `<Button>`,
   `.badge-*` → `<StatusBadge>`, inline inputs → `<Input>/<Field>`.
3. Delete the now-dead per-theme overrides from `globals.css` as each
   screen is fully migrated.

Suggested order: landing → `/app/jobs/[id]` (job dashboard, highest
data density) → `/app` monolith → settings.

## What to outsource to Claude Design / a visual pass

These are the pieces that need *visual* iteration — generated art,
pixel-level polish, motion feel — which are hard to nail blind in a
remote session and benefit from a dedicated design tool:

1. **Brand mark / logo.** The hero currently uses a placeholder
   lettermark (`s` in an accent square). swarm wants a real wordmark +
   glyph — the "swarm/bee/agents" idea has obvious visual legs.
2. **Hero illustration or product shot.** The landing needs a real
   visual anchor (an annotated screenshot of the job dashboard, or an
   abstract "agents collaborating" motif). Placeholder gradient only
   right now.
3. **Accent calibration.** I picked iris `#7b6cf6` as a confident,
   neutral-premium accent. Worth a designer's eye against the brand —
   a warmer clay (Claude-like) or a swarm amber are live alternatives.
   It's a one-token swap.
4. **Agent identity system.** Seven agents each want a distinct,
   tasteful color + glyph (replacing the legacy pixel sprites). A
   coherent icon set is a design deliverable.
5. **Empty / loading / error states.** The skeletons and empty states
   are functional but plain; these are high-leverage polish surfaces.
6. **Motion design.** Wave-by-wave execution is the product's signature
   moment — the DAG filling in as agents complete deserves choreographed
   motion (stagger, status transitions) beyond the basic pulse here.

## Token reference (quick)

| Concern   | Tokens |
|-----------|--------|
| Surfaces  | `--ds-bg`, `--ds-surface-1..4` |
| Borders   | `--ds-border-subtle`, `--ds-border`, `--ds-border-strong` |
| Text      | `--ds-text`, `--ds-text-secondary`, `--ds-text-tertiary` |
| Accent    | `--ds-accent`, `-hover`, `-press`, `-soft` |
| Status    | `--ds-success`, `--ds-warning`, `--ds-danger`, `--ds-info` (+ `-soft`) |
| Type      | `--ds-text-xs..3xl`, `--ds-font-sans`, `--ds-font-mono` |
| Radius    | `--ds-radius-sm`, `--ds-radius`, `--ds-radius-lg`, `--ds-radius-xl` |
| Elevation | `--ds-shadow-sm`, `--ds-shadow`, `--ds-shadow-lg` |
