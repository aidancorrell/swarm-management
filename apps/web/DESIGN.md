# swarm design system

Dark-first, earth-toned token foundation for the redesigned web UI.
Aesthetic: **editorial calm** (Apple / Claude) on entry surfaces,
**refined-functional density** (Linear / dbt / GitHub) on data
surfaces. One confident accent (clay/terracotta); earth-shifted
status colors; soft elevation; restrained motion.

## How to review

```bash
pnpm --filter @swarm/web dev
```

Visit any screen — `/` (landing), `/sign-in`, `/app`, `/app/jobs`,
`/app/jobs/<id>`, `/app/settings`, or `/design` (the living style
guide). The redesign is global.

## Architecture

- **`app/design-system.css`** — the semantic token layer
  (`.ds-root`). Surfaces, borders, text, accent, functional/status
  colors, modular type scale, radius, elevation, motion. **To rebrand,
  change `--ds-accent` in one place.**
- **`app/globals.css`** — lean, single-theme. Defines legacy CSS
  variable aliases (`--bg-deep`, `--gold`, `--text-dim`, …) that map
  to ds tokens, so inline references in older components continue to
  work but resolve to the new palette. The legacy class names
  (`.pixel-box`, `.btn-pixel`, `.badge-*`, `.wave-label`,
  `.pixel-step`, etc.) are re-skinned to modern ds aesthetic.
- **`tailwind.config.ts`** — additive semantic names (`bg-ds-surface-2`,
  `text-ds-secondary`, `rounded-ds`, `shadow-ds`, `font-sans/mono`)
  that resolve to the CSS vars.
- **`components/ui/`** — CVA-based primitives: `Button`, `Card` +
  `CardHeader`, `Badge` + `StatusBadge`, `Input`/`Textarea`/`Field`,
  `Spinner`/`Progress`. Import from `@/components/ui`.

## Migration rollout (complete)

- **`body` carries `.ds-root` globally** — the token layer is the
  default for every screen.
- **`globals.css` rewritten lean** — the 8-theme pixel system is
  retired; legacy class names render with ds aesthetic so existing
  components inherit the redesign without JSX changes.
- **Landing, sign-in, jobs index, jobs detail header** rewritten with
  CVA primitives.
- **`/app` top bar** restyled (inner step components inherit the
  recolor via the redefined legacy classes).
- **`AgentRoster`** recolored to the earth-tone agent palette
  (architect=clay, planner=sand, scaffolder=ochre, backend=sage,
  frontend=burnt sienna, tester=slate-teal, reviewer=taupe). The
  **SpiderGraph** is preserved — same geometry and interactions,
  recolored to ds tokens.
- **Theme system** collapsed to a single "swarm" entry; `applyTheme`
  is a no-op shim so existing imports type-check.

## What to outsource to Claude Design / a visual pass

These are the pieces that need *visual* iteration — generated art,
pixel-level polish, motion feel — which benefit from a dedicated
design tool:

1. **Brand mark / logo.** The hero currently uses a placeholder
   lettermark (`s` in an accent square). swarm wants a real wordmark
   and glyph — the "swarm/bee/agents" idea has obvious visual legs.
2. **Hero illustration or product shot.** The landing needs a real
   visual anchor (an annotated screenshot of the job dashboard, or an
   abstract "agents collaborating" motif). Soft accent gradient only
   right now.
3. **Accent calibration.** The brand accent is clay/terracotta
   `#c8765a` (Claude-adjacent earth tone), paired with warm-carbon
   surfaces and earth-shifted status colors (sage, ochre, rust,
   slate-teal). Worth a final designer pass — but the system is
   one-token swappable (`--ds-accent`) if a different earth note is
   preferred.
4. **Agent identity system.** Seven agents each have a curated earth
   color today; they want matching glyphs (replacing legacy pixel
   sprites). A coherent icon set is a design deliverable.
5. **Empty / loading / error states.** The skeletons and empty states
   are functional but plain; these are high-leverage polish surfaces.
6. **Motion design.** Wave-by-wave execution is the product's
   signature moment — the DAG filling in as agents complete deserves
   choreographed motion (stagger, status transitions) beyond the
   basic pulse here.

## Token reference (quick)

| Concern   | Tokens |
|-----------|--------|
| Surfaces  | `--ds-bg`, `--ds-surface-1..4` |
| Borders   | `--ds-border-subtle`, `--ds-border`, `--ds-border-strong` |
| Text      | `--ds-text`, `--ds-text-secondary`, `--ds-text-tertiary` |
| Accent    | `--ds-accent`, `-hover`, `-press`, `-soft` |
| Status    | `--ds-success` (sage), `--ds-warning` (ochre), `--ds-danger` (rust), `--ds-info` (slate-teal), each `+ -soft` |
| Type      | `--ds-text-xs..3xl`, `--ds-font-sans`, `--ds-font-mono` |
| Radius    | `--ds-radius-sm`, `--ds-radius`, `--ds-radius-lg`, `--ds-radius-xl` |
| Elevation | `--ds-shadow-sm`, `--ds-shadow`, `--ds-shadow-lg` |
| Agents    | `--agent-{architect,planner,scaffolder,backend-coder,frontend-coder,tester,reviewer}` |
