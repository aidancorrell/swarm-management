# @swarm/web

Next.js 14 (App Router) frontend.

## Local dev

```bash
pnpm install
pnpm --filter @swarm/web dev
```

Then open <http://localhost:3000>. The page POSTs `/complete` on the API at
`NEXT_PUBLIC_API_URL` (default `http://localhost:8000`) and streams the
response into the viewer.

## Notes

- Tailwind is configured; shadcn/ui scaffolding (`components.json`, `lib/utils.ts`)
  is in place but no components are installed yet — add via
  `pnpm dlx shadcn@latest add <component>` when needed.
- The streaming UI is intentionally minimal in Phase 0. The architect agent
  page and the spidergraph land in deliverables 7–8.
