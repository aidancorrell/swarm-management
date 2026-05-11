# @swarm/web

Next.js 14 (App Router) frontend.

## Local dev

```bash
pnpm install
pnpm --filter @swarm/web dev
```

Then open <http://localhost:3000>. The page POSTs `/agents/architect/run` on
the API at `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`) and
streams the architect's tech spec into a markdown viewer.

## Notes

- Tailwind + `@tailwindcss/typography` for the markdown surface; shadcn/ui
  scaffolding (`components.json`, `lib/utils.ts`) is in place but no
  components are installed yet — add via
  `pnpm dlx shadcn@latest add <component>` when needed.
- The single-agent UI is intentionally minimal in Phase 0. Spec editing,
  agent picker, and the spidergraph land in Phase 1+.
