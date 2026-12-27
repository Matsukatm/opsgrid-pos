# BUILD — Manual setup guide

This guide describes how to configure and run the combined OpsGrid POS source. It does not create a test environment or claim that the application has been tested. Perform the steps manually in your own development environment.

## 1. Prerequisites

- Python 3.11 or newer (the Dockerfile currently uses Python 3.12).
- MySQL 8.x with InnoDB and `utf8mb4`.
- Redis 7.x for Celery.
- Node.js 20 or newer and npm for the web frontend.
- Git.
- Optional for file uploads: an S3-compatible object-storage service.

## 2. Get the source

Clone the GitHub repository, then open the repository root:

```bash
git clone <your-repository-url>
cd OpsGrid-POS-Combined
```

The backend runs from the repository root. The web client lives in `frontend/`.

## 3. Configure MySQL

Create the database:

```sql
CREATE DATABASE pos
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;
```

Create separate database users. Use strong passwords and restrict access to the application host:

```sql
CREATE USER 'pos_migrator'@'localhost' IDENTIFIED BY 'REPLACE_WITH_A_STRONG_MIGRATOR_PASSWORD';
GRANT ALL PRIVILEGES ON pos.* TO 'pos_migrator'@'localhost';

CREATE USER 'pos_app'@'localhost' IDENTIFIED BY 'REPLACE_WITH_A_STRONG_APPLICATION_PASSWORD';
GRANT SELECT, INSERT, UPDATE, DELETE ON pos.* TO 'pos_app'@'localhost';

FLUSH PRIVILEGES;
```

If the API or workers connect from another host/container, replace `localhost` with the appropriate restricted host pattern and configure network access accordingly. Do not expose MySQL publicly.

The migration user needs the privileges required by the migrations, including trigger creation. Depending on MySQL binary logging configuration, trigger creation may require an administrator to configure `log_bin_trust_function_creators` during migration. Keep `binlog_format=ROW` as required by the database design.

## 4. Configure backend environment

Copy `.env.example` to `.env` and set real local values. `.env` is for your machine and must never be committed.

At minimum configure:

- `DATABASE_URL` — application database connection using `pos_app`.
- `MIGRATION_DATABASE_URL` — migration connection using `pos_migrator`.
- `JWT_SECRET` — at least 32 random characters; use a cryptographically secure random value.
- `REDIS_URL` — Redis connection.
- `CORS_ORIGINS` — explicit frontend origin(s), never `*`.
- `COOKIE_SECURE` — `false` only for local HTTP development; use `true` behind HTTPS in production.
- `S3_*` and AWS-compatible credentials if private file storage is enabled.
- Daraja and SMS variables only when those providers are configured.

The backend configuration reads environment variables; it does not automatically load a `.env` file when running directly from the shell. Export the variables in your shell or use a process manager/container configuration that injects them. Docker Compose's `env_file` injects variables into its services.

Do not use the example credentials in a live environment.

## 5. Install backend dependencies

Create and activate a virtual environment, then install the pinned-range requirements:

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Linux/macOS:

```bash
source .venv/bin/activate
pip install -r requirements.txt
```

## 6. Create the database schema

From the repository root, with `MIGRATION_DATABASE_URL` and `DATABASE_URL` available:

```bash
alembic upgrade head
```

This applies the versioned migrations to the configured database. Do not use `Base.metadata.create_all()` as a substitute for the migration history.

## 7. Seed reference data and create the first owner

Run the repeatable reference seed:

```bash
python -m seeds.reference
```

Create the business profile and first OWNER account interactively:

```bash
python -m app.scripts.bootstrap
```

The bootstrap command asks for the business name, phone, owner name, username and password. It refuses to create another first owner if users already exist.

Enable only the modules that the installation is licensed and configured to use:

```bash
python -m app.scripts.set_module CARPET on
python -m app.scripts.set_module CAR_WASH on
python -m app.scripts.set_module PICKUP_DELIVERY on
```

The reference seed intentionally maps the seeded permissions to OWNER only. Configure and verify other roles before staff use.

## 8. Configure required business policies

Start by reviewing:

- `docs/CONFIGURATION.md`
- `docs/OWNER_DECISIONS.md`
- `docs/DECISIONS.md`

Create service catalogue entries, prices, storage policies, business hours and wash bays. Configure all required settings before using the dependent workflows. The application is designed to refuse some operations while required decisions remain unset.

Do not activate live M-Pesa, SMS or object-storage integrations until credentials, callback URLs, HTTPS, provider settings and operational procedures have been configured.

## 9. Start the backend API

With the backend environment active:

```bash
uvicorn app.main:app --reload
```

The API is served at `http://127.0.0.1:8000`. The OpenAPI page is at `http://127.0.0.1:8000/docs`. Health and readiness endpoints are `/health` and `/ready`.

## 10. Start background workers

In separate terminals, with the same backend environment:

```bash
celery -A app.tasks.celery_app:celery worker --loglevel=INFO
```

Start only one scheduler process:

```bash
celery -A app.tasks.celery_app:celery beat --loglevel=INFO
```

Redis must be reachable before the workers can operate.

## 11. Configure and start the web frontend

The Vite development server proxies `/api` requests to `http://localhost:8000` by default.

In a separate terminal:

```bash
cd frontend
npm install
```

Create `frontend/.env` from `frontend/.env.example` if you need to override the API base URL. For local development, the default `/api/v1` base path and Vite proxy are intended to route requests to the backend.

Start the frontend:

```bash
npm run dev
```

Vite prints the local URL to open in your browser.

**Integration warning:** The current frontend and backend API contracts do not fully match. The web client should be treated as an initial UI slice until `docs/INTEGRATION_STATUS.md` is addressed. In particular, reconcile authentication request fields, capabilities path, customer search/pagination parameters and customer response fields before relying on staff login or customer management.

## 12. Production deployment

Do not expose the development server or use `--reload` in production. Review `DEPLOYMENT.md` and configure:

- HTTPS reverse proxy and strict CORS origins.
- Separate least-privilege database users and network rules.
- Secret injection through a secret manager or protected service environment.
- Redis access controls and worker process supervision.
- Private object storage, backups and retention.
- Monitoring, log redaction, database restore procedures and provider webhook verification.

## 13. Manual verification checklist

No tests have been run as part of assembling this combined ZIP. Before production, manually verify at minimum:

- Fresh MySQL migration from an empty database.
- Reference seed repeatability and first-owner bootstrap.
- Login, refresh, logout and permission enforcement.
- Customer, pickup, carpet, car-wash and finance API flows.
- Storage accrual idempotency and local-date boundaries.
- Invoice/payment allocation and release-blocking rules.
- Duplicate and replayed M-Pesa callbacks.
- SMS failure/retry/delivery-report behaviour.
- Private file upload and access controls.
- Frontend/backend contract alignment.
- Backup and restore of both MySQL data and object-storage files.
