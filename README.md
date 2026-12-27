# OpsGrid POS

OpsGrid POS is a modular business point-of-sale and operations platform for carpet care, pickup/delivery, car wash, customers, billing, payments, storage accruals and operational reporting.

This repository combines the supplied backend, database layer and web frontend into one GitHub repository.

## Repository structure

- `app/` — FastAPI application, API routers, business services, SQLAlchemy models, integrations and Celery tasks.
- `alembic/` — versioned MySQL schema migrations. This is the authoritative database-structure history.
- `seeds/` — repeatable reference data.
- `frontend/` — React + TypeScript + Vite web client.
- `docs/DATABASE_DESIGN.md` — logical database design.
- `docs/DATA_DICTIONARY.md` — table and column reference.
- `docs/DECISIONS.md` — database/service policy decisions and known limits.
- `docs/CONFIGURATION.md` — business settings that must be configured.
- `docs/STATUS.md` — implementation status and known limitations.
- `docs/OWNER_DECISIONS.md` — supplied decisions-for-review document.
- `docs/IMPLEMENTATION_PLAN.md` — supplied phased implementation plan.
- `BUILD.md` — manual setup and run instructions.
- `DEPLOYMENT.md` — deployment guidance.

## Architecture

The FastAPI backend is the authoritative application and data layer. MySQL 8.x is the system of record. SQLAlchemy 2.x models and Alembic migrations define the relational schema. Redis and Celery support background jobs. S3-compatible storage is used for private uploaded files. The React frontend is a separate web client that calls the backend over `/api/v1`.

The supplied Android application is not included in these uploads; the implementation plan describes it as a separate client deliverable.

## Current implementation status

This is a source-code handoff, not a verified production release. The supplied backend package's `docs/STATUS.md` says that no runtime setup, migrations, or automated tests have been performed. It also lists known feature gaps. The supplied web frontend is an initial client slice, not a complete management/PWA interface.

**Important:** The frontend API contract is not yet fully aligned with the backend. Examples include login field naming, the capabilities URL, customer search/pagination parameters and customer response field names. See `docs/INTEGRATION_STATUS.md`. Do not assume the web client is end-to-end operational until those contracts are reconciled.

## Getting started

Read [`BUILD.md`](BUILD.md) before setup. Review [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md) and [`docs/OWNER_DECISIONS.md`](docs/OWNER_DECISIONS.md) before enabling live business workflows or external providers.

## Security

- Never commit `.env`, real credentials, signing keys, provider tokens or customer data.
- Use a long, random `JWT_SECRET` and production HTTPS.
- Keep migration and application database accounts separate.
- Restrict MySQL, Redis and object storage to trusted networks.
- Configure role permissions deliberately; the reference seed currently maps permissions to OWNER only.
- Keep payment, release, refund, storage and other financial/state-changing operations server-authoritative.

## Development handoff

The source is provided for inspection and manual setup. Dependencies have not been installed and no application tests, migrations, production deployment or live provider integrations are claimed as completed by this combined package.
