# Production Deployment Template

This is a preparation template, not a deployment. No production service has been
started or configured by this document.

## Files

- `deploy/production/compose.yml` describes the production service topology.
- `deploy/production/production.env.example` lists the required image references,
  application settings, and secret placeholders.
- `deploy/production/tls-proxy.nginx.conf.example` shows TLS termination in a
  separate host-level reverse proxy.

The existing root `docker-compose.yml` is intended for local development and
publishes development ports. Use the production template instead of treating
that file as a production override.

## Prepare before deployment

1. Build and publish immutable backend and web images. Set `BACKEND_IMAGE` and
   `WEB_IMAGE` to those exact release tags.
2. Copy `deploy/production/production.env.example` to
   `deploy/production/.env.production`. Keep the copied file out of source
   control and restrict its permissions.
3. Generate unique database, Redis, RabbitMQ, and JWT secrets. For example,
   generate a JWT signing secret with `openssl rand -hex 32`; never use a
   placeholder or development default. URL-encode credentials embedded in
   `DATABASE_URL`, `REDIS_URL`, and `RABBITMQ_URL`.
4. Set `CORS_ORIGINS` to the exact HTTPS frontend origin. Configure SMTP and
   `GOOGLE_API_KEY` only when those integrations are enabled.
5. Replace the example hostname and certificate paths in the TLS proxy
   template. Configure certificate renewal and make the public firewall expose
   only the TLS proxy. The Compose web port is bound to loopback; databases,
   Redis, RabbitMQ, and Kafka are not published to the host.
6. Arrange encrypted, tested backups for PostgreSQL and persistent broker data,
   and define image update, rollback, incident response, and secret-rotation
   procedures.

## Configuration validation

From `deploy/production`, validate the rendered Compose configuration before
deployment:

```sh
docker compose --env-file .env.production -f compose.yml config --quiet
```

This validates configuration only; it does not deploy. A future deployment
should be approved and run separately after reviewing the rendered configuration
and verifying the host, firewall, TLS, backups, and secrets.

## Operational limits and open work

- The included Kafka service is a single broker with replication factor one. It
  is a topology example, not a highly available production Kafka cluster. Use a
  managed or properly replicated broker for production workloads.
- TLS termination is intentionally external to the application Nginx image.
  Ensure the TLS proxy forwards `X-Forwarded-Proto: https`; the API is configured
  with `ENVIRONMENT=production` so authentication cookies use secure attributes.
- The TLS proxy example runs on the same host as Compose and forwards to
  `127.0.0.1:8080`. If the TLS proxy runs in a container, `127.0.0.1` points to
  that container, so configure a reachable Docker network address instead.
- The Compose health checks cover process/service availability, not all
  dependency or business-level readiness conditions.
- Prometheus/Grafana/OpenTelemetry instrumentation, load testing, and a verified
  disaster-recovery exercise are not included in this template.
- Do not enable user email digests or AI features until the corresponding SMTP
  and AI provider configuration has been tested and monitored.
