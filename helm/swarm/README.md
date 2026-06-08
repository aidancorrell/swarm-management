# swarm Helm chart

Single-cluster, single-tenant Helm chart for self-hosting swarm on
Kubernetes. Suitable for personal use or a single-team deployment.
Production multi-tenant deployments should fork this as a starting
point and point at managed Postgres / Redis / Sentry.

## Quick install

```bash
helm install swarm ./helm/swarm \
  --create-namespace --namespace swarm \
  --set api.secrets.ANTHROPIC_API_KEY=sk-ant-...
```

Then:

```bash
kubectl -n swarm port-forward svc/swarm-web 3000:3000
open http://localhost:3000
```

## What you get

| Component | Workload | Storage |
|---|---|---|
| `swarm-api` | Deployment (1 replica) | 10 Gi PVC for job workspaces |
| `swarm-web` | Deployment (1 replica) | none |
| `swarm-postgres` | StatefulSet (1 replica) | 20 Gi PVC |
| `swarm-redis` | Deployment (1 replica) | none (ephemeral) |

All in-cluster by default. Set `postgres.enabled: false` +
`externalDatabase.url` to point at a managed Postgres (RDS / Cloud SQL).
Same shape for Redis.

## Configuration

Look at `values.yaml` — it's the canonical reference. The fields that
matter most:

| Path | What |
|---|---|
| `image.tag` | Default tag for the swarm-* images (defaults to `0.1.0`). |
| `api.secrets.ANTHROPIC_API_KEY` | Required for any real work. |
| `api.secrets.AUTH_SECRET` / `web.secrets.AUTH_SECRET` | Multi-tenant mode. Must match. |
| `api.existingSecret` | Use a Secret you manage instead of inline values. |
| `postgres.auth.password` | **OVERRIDE for any non-local deploy.** |
| `postgres.enabled: false` + `externalDatabase.url` | Managed Postgres. |
| `ingress.enabled: true` | Expose the web UI externally. |

## Upgrade

```bash
helm upgrade swarm ./helm/swarm \
  --namespace swarm \
  --reuse-values \
  --set image.tag=0.2.0
```

The API runs `create_all` on SQLite, but on Postgres expects Alembic
migrations to have been applied. The chart does not run them
automatically — for a tag upgrade that includes a migration, run:

```bash
kubectl -n swarm exec deploy/swarm-api -- alembic upgrade head
```

before the new pods take traffic.

## What's deliberately missing

- **No autoscaling.** A single API pod handles real workloads; the
  background work is rate-limited (see ROADMAP P1.5) so horizontal
  scaling isn't a high-leverage knob today. Set `api.replicaCount`
  manually if you need more.
- **No Postgres operator integration.** This chart is "Postgres in a
  StatefulSet"; if you want Crunchy / Zalando / CloudNativePG, use
  it directly and set `postgres.enabled: false`.
- **No mesh / mTLS.** Service-to-service traffic is plain HTTP
  in-cluster. Wrap with Linkerd / Istio if you need encryption.
- **No backup automation.** ROADMAP P4.1 was dropped — self-hosters
  own their backup story. `pg_dump` against the postgres service
  works; wire it into a CronJob if you want.

## Linting + dry-run

```bash
helm lint ./helm/swarm
helm template swarm ./helm/swarm --set api.secrets.ANTHROPIC_API_KEY=test > /tmp/rendered.yaml
```
