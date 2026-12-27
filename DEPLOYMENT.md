# Deployment

- One server or project, database, Redis, bucket and secret set per client.
- Put a TLS reverse proxy in front; set `TRUST_PROXY=true` only when the proxy
  overwrites or appends `X-Forwarded-For` and the API port is not public.
- Block `/docs` and `/openapi.json` at the proxy in production.
- Proxy access logs must redact `/mpesa/callback/...` and `/webhooks/sms/...` paths.
- Redis must be private; rate-limited endpoints return 503 without it.
- Run exactly one Celery beat.
- Bucket: private, no public ACLs; configure CORS to allow PUT from the frontend origin.
- Serve the frontend and API from the same site, or the SameSite=Strict refresh cookie
  will not be sent.
- Monitor `/ready`, worker liveness, and outbox rows in DEAD or UNKNOWN.
- Upgrades: back up, stop API and workers, `alembic upgrade head`, run both seeds, start.
- Back up and restore-test as described in `BUILD.md`.
