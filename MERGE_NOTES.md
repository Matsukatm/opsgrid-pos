# Merge notes

## Inputs received

Five uploaded files were present: `pos-frontend.zip`, `pos-backend.zip`, `pos-database-layer (1).zip`, `DECISIONS (1).md`, and `implementation_plan.md`.

## Merge decisions

1. The backend archive is the canonical root because it contains the FastAPI application, database models, Alembic migrations, services, integrations, workers, deployment files and API routers.
2. The database archive's ORM models, Alembic configuration and all 11 migration files matched the backend archive byte-for-byte. Its three differing service files (`releases.py`, `storage.py`, `workflow.py`) were not copied over the backend versions because the backend's `docs/STATUS.md` explicitly records those service-layer changes. The database archive's dependency file was also not used because it contains only the database subset.
3. The React frontend was retained under `frontend/`.
4. The supplied decisions and implementation plan were retained under `docs/`.
5. Root `README.md` and `BUILD.md` were authored for the combined repository. `docs/INTEGRATION_STATUS.md` records confirmed API contract mismatches.

## Not performed

No dependencies were installed, no migrations were run, no tests were executed, and no live integrations or deployment were attempted. This merge is a source packaging and static inspection operation only.
