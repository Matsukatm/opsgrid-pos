# Frontend / backend integration status

The supplied React frontend has been placed in `frontend/` without silently rewriting its application logic. The backend is at the repository root. They are related parts of the same OpsGrid POS project, but their current HTTP contracts are not fully aligned.

## Confirmed mismatches from source inspection

| Area | Frontend currently calls/expects | Backend currently exposes/returns | Required follow-up |
|---|---|---|---|
| Staff login | Sends `{ email, password }` | Login schema/authentication use username and password | Change the UI to username or deliberately add email login to the backend. |
| Capabilities | Calls `GET /api/v1/capabilities` | Router is mounted under `/configuration`, exposing `GET /api/v1/configuration/capabilities` | Align the URL or add a deliberate compatibility route. |
| Customer search | Sends `search` and `page` query parameters | Uses `q` and `page_no` | Align query names. |
| Customer list | Expects `items`, `total`, and `Customer { id, name, phone }` | Page rows are serialized from ORM fields; customer uses `full_name` and the phone is in the related phone table | Define a stable response DTO and update one side consistently. |
| Customer create | Sends `{ name, phone, email }` | Expects `{ full_name, phone, email, ... }` | Align request DTO field names. |
| Public pickup | Expects `{ reference }` | Returns `{ request_ref, status }` | Align response type and UI display. |

## Integration rule

Treat the backend OpenAPI schema at `/openapi.json` and the backend Pydantic request/response models as the source contract. Update the frontend to that contract (or document and implement explicit backend compatibility DTOs). Do not rely on TypeScript casts to conceal mismatches.

## Scope

This file records static source-level differences identified while combining the uploads. It is not a claim that every API mismatch has been discovered, and no runtime contract tests have been run.
