# Modular POS frontend (partial: foundation)

## Implemented (source only, never installed, built or run)
- Vite, React, TypeScript, React Router, TanStack Query, React Hook Form, Zod
- API client with token refresh and offline refusal
- Staff login, session expiry, capability load, `customers.read` guard
- Customer list, search, paging, create with duplicate warning, basic detail
- Public carpet pickup request with confirmation
- PWA manifest, SVG icon, shell-caching service worker

## Not yet implemented
- Phase 0: screen inventory, role matrix, wireframes
- Phase 1: full component library, management layout
- Phase 2: password reset, activation, OTP, module-based navigation
- Phase 3: customer edit, timeline, global search, receipts
- Phase 4: everything except the public pickup form (module gating of that form too)
- Phases 5-8: cleaning, quality, storage, release, payments, car wash, reports, staff, settings, audit, notifications
- Phase 9: polish and acceptance
- Customer registration and portal (requested; the spec leaves accounts undecided)

## API contract (ASSUMED: replace with your FastAPI OpenAPI)
| Method | Path under /api/v1 | Shape |
|---|---|---|
| POST | /auth/login | {email,password} -> {access_token} + httpOnly refresh cookie |
| POST | /auth/refresh | -> {access_token} |
| POST | /auth/logout | 204 |
| GET | /auth/me | {name,permissions[]} |
| GET | /capabilities | {modules[]} |
| GET | /customers?search&page&page_size | {items[],total} |
| POST | /customers | customer |
| GET | /customers/{id} | {id,name,phone,email} |
| POST | /public/pickup-requests | form fields -> {reference} |

The backend must enforce permissions, CSRF protection for the cookie, and rate limits on public forms.
