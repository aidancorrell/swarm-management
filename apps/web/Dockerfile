FROM node:20-alpine AS deps
RUN corepack enable
WORKDIR /repo

COPY package.json pnpm-workspace.yaml pnpm-lock.yaml ./
COPY apps/web/package.json apps/web/package.json
RUN pnpm install --filter @swarm/web --frozen-lockfile || pnpm install --filter @swarm/web

FROM node:20-alpine AS builder
RUN corepack enable
WORKDIR /repo
COPY --from=deps /repo /repo
COPY apps/web apps/web
RUN pnpm --filter @swarm/web build

FROM node:20-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production
ENV PORT=3000
ENV HOSTNAME=0.0.0.0

COPY --from=builder /repo/apps/web/.next/standalone ./
COPY --from=builder /repo/apps/web/.next/static ./apps/web/.next/static
COPY --from=builder /repo/apps/web/public ./apps/web/public

EXPOSE 3000
CMD ["node", "apps/web/server.js"]
