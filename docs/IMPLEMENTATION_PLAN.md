# OpsGrid POS — Comprehensive Production Implementation Plan

A phased, end-to-end roadmap taking the existing **OpsGrid POS** Android (Jetpack Compose + Room) application from its current local-engine state to a complete, backend-integrated, production-ready **Modular Business POS and Operations Platform** aligned with the authoritative *Modular Business POS Complete System Specification*.

---

## User Review & Critical Decisions

> [!IMPORTANT]
> **No source code has been modified.** This plan preserves all working Android components, exact `BigDecimal` math, state-transition gates, and Room schemas while mapping the exact gaps, defects, and backend integration phases required for production readiness.

> [!WARNING]
> **Architectural Conflict — Local Room App vs. Authoritative FastAPI + MySQL Platform**
> The original specification mandates **FastAPI + MySQL 8.x + SQLAlchemy 2.x + Alembic + Celery/Redis + S3-compatible object storage + React/TypeScript PWA** with MySQL as the sole source of truth. The current workspace contains **only the Android Jetpack Compose + Room client** (no FastAPI/MySQL server, no React PWA, and zero live Retrofit calls). Resolving this requires explicit agreement on the target delivery topology before writing Phase 1 code:
> - **Recommended Path (Dual-Client / Single Authoritative Backend):** Stand up a dedicated **FastAPI + MySQL 8.x** backend repository per client installation (per spec §1.3, isolated DB/secrets/S3 namespace, no `tenant_id`). Reposition the existing **Android app** as the mobile-first staff POS & field-operations client (with **Room upgraded to an offline cache + safe draft queue**), and add the **React + TypeScript PWA** separately for public customer website, OTP portal, and desktop management.
> - **Do Not:** Attempt to run MySQL or FastAPI inside the Android APK, replace MySQL with SQLite/Firestore as the multi-user source of truth, or treat client-side Room calculations/permissions as authoritative in production.

> [!IMPORTANT]
> **Open Business Policy Decisions (Configure — Do Not Hard-Code)**
> The following decisions from Specification §18 remain unresolved and must be modeled as owner-approved installation settings before live rollout:
> 1. **Storage fee scope:** Per carpet item vs. per parent order (`PER_ITEM` vs. `PER_ORDER`).
> 2. **Storage grace boundary:** Exact start moment after Ready notification and local-date cutoff in `Africa/Nairobi`.
> 3. **Storage rounding & partial days:** Full calendar day only vs. partial-day round-up.
> 4. **Carpet pricing rules:** Rate per square metre, rounding precision, minimum charge, and stain/specialty surcharges.
> 5. **Quote approval workflow:** Acceptance method (verbal/SMS/portal/signature) and quote expiry duration.
> 6. **Cross-module invoicing & deposits:** Whether Carpet Care and Car Wash can share one invoice and how advance deposits allocate.
> 7. **Car Wash capacity rules:** Service catalogue tiers (saloon/SUV/van), durations, operating hours, bay count, and slot capacities.
> 8. **Tax & receipt compliance:** VAT/tax treatment, tax-inclusive vs. exclusive pricing, and Kenya eTIMS/fiscal receipt requirements.
> 9. **Live provider credentials:** Safaricom Daraja M-Pesa (Paybill/Till, callback URLs), SMS gateway (Africa's Talking or alternative), optional WhatsApp Cloud API, and private S3 bucket.
> 10. **Data retention policy:** Retention periods for condition photos, customer PII, financial ledgers, and audit logs.

---

## 1. Current Implementation Assessment

Inspection of the existing OpsGrid POS Android project (`com.aistudio.modularpos.kwnqrz`, `minSdk 24`, `targetSdk 37`, Compose + Material 3 + Room 2.7.0 + Retrofit 2.12.0 + Moshi + Coil + Navigation Compose) against all 19 sections of the authoritative PDF specification reveals the following factual status:

| Domain Area | Current Status | What Works Today | Verified Gaps, Bugs & Missing Integrations |
| :--- | :--- | :--- | :--- |
| **Core Platform & Identity** | **Partially Implemented (Local Only)** | Business profile shell, module entitlements table, service catalogue with effective-dated price history, customers, multi-phone/address tables, vehicles, append-only audit log, local `RoleCode` permission matrix (`RolePermissions`). | **No real authentication** (in-memory role switcher defaults to `OWNER` with no login/password/JWT/refresh sessions). Missing `users`, `roles`, `permissions`, `user_roles`, `role_permissions`, `refresh_sessions`, `business_settings`, and `customer_contact_preferences` entities. |
| **Backend & REST API Integration** | **Missing (Stub Interface Only)** | `PosApiService` declares 19 `/api/v1` Retrofit routes. `INTERNET` and `ACCESS_NETWORK_STATE` permissions are declared. | `PosApiService` is **never instantiated or called**. Missing OkHttp client, TLS/timeout config, JWT auth interceptor, token refresh authenticator, typed Moshi DTOs (`Map<String, Any?>` used instead), error envelope mapping, pagination, and sync coordinator. **No FastAPI/MySQL backend exists in this workspace.** |
| **Carpet Care Operations** | **Partially Implemented (Local Only)** | Pending pickup review → confirm/reject/dispatch → collect into multi-item order; item tracking ref (`ITM-...`); append-only measurement revisions (`BigDecimal` area); zero-permission Photo Picker evidence; immutable quote snapshots; cleaning gate & release gate with privileged override auditing; QC pass/fail → re-clean; derived order status that surfaces re-clean exceptions. | Missing `pickup_request_events`, `pickup_dispatches`, `collections`, `collection_items`, `deliveries`, `delivery_items`, `condition_record_files`, and `quotation_lines`. **Photo Picker `content://` URIs are not persisted to app-private storage or uploaded to S3** (read permissions expire on reboot). Walk-in order dialog only offers one default service instead of selectable catalogue services. No reschedule flow, QR scan/print, search/filter, or multi-staff assignment. |
| **Storage Policy & Accruals** | **Incorrect / Incomplete Edge Cases** | Policy defaults (7 grace days, KES 150/day, `ownerApproved = false`), immutable policy snapshot on Ready, `UNIQUE(targetType, targetId, localServiceDate)` idempotency constraint, manual accrual trigger using `Africa/Nairobi` calendar stepping. | **Bug:** `roundingRule` (`PARTIAL_DAY_ROUND_UP`) is stored in snapshot but **ignored** in `localDateSequence()`. **Bug:** `PER_ORDER` scope iterates item-by-item and locks onto whichever item happens to become ready first rather than an explicit policy rule. **Bug:** Balance subtraction checks `unitSnapshot == "DAY"` string matching instead of linking `storage_accruals` rows to `invoice_lines`. No automated `WorkManager` / Celery daily schedule and no customer overdue reminder job. |
| **Car Wash Module** | **Partially Implemented (Local Only)** | Pending online bookings vs. walk-ins; daily booking count capacity cap; confirm/reject workflow; check-in to bay queue; `QUEUED → IN_PROGRESS → COMPLETED → QUALITY_CHECK → HANDED_OVER` stage validation; vehicle registry. | **No service selector in dialogs** (always picks `washServices.firstOrNull()`). Missing multi-service line items (`booking_services`), vehicle service history screen, reschedule UI, bay-level slot overlap validation, operating-hours check, staff assignment (`job_assignments`), and **QC fail → re-wash routing** (QC check auto-records `passed = true`). |
| **Finance, M-Pesa & Receipts** | **Partially Implemented (Local Only)** | Immutable invoice lines, sequential `INV`/`RCP` numbers, derived `UNPAID` / `PARTIALLY_PAID` / `FULLY_PAID` status (partial never shown as paid), cash payments & allocations, refunds with reason & audit, honest unconfigured M-Pesa STK initiation status. | **Bug:** Re-issuing an invoice for the same carpet order or wash job is **not blocked**, allowing duplicate billing of items or storage days. **Bug:** Refund UI always targets `firstOrNull()` allocated invoice instead of explicit allocation selection. Overpayment credit has **no unapplied credit ledger or settlement UI**. Missing `M-Pesa` Daraja callback/reconciliation/exception queue, receipt printing/PDF sharing, and tax-inclusive vs. exclusive config. |
| **Customer Portal** | **Partially Implemented (Local Preview Only)** | Public pickup request form, wash booking form, reference + 6-digit OTP tracking returning customer-safe fields only (non-enumerating request response). | Embedded inside the staff app rather than isolated public routes/web portal. **Bug:** `verifyPublicTrackingOtp` omits `CARPET_ORDER` (`CRP-...`) lookup despite `requestPublicTrackingOtp` resolving it. **Security gap:** OTPs are stored in plaintext instead of salted hashes; no rate limiting/throttling; no SMS delivery. |
| **Management, Reports & Config** | **Partially Implemented** | Business profile settings, module entitlement switches, effective-dated service price editor, customer list, outbox list, append-only audit log (last 300 rows), Home KPI separation (invoiced vs. net collected). | **No dedicated Reports module** (date-filtered revenue by module, aging balances, payment method breakdown, storage aging, staff workload, turnaround time, CSV/PDF export). **Bug:** `mpesaConfigured` and `smsConfigured` are manual boolean switches pretending providers are connected without credential/backend validation. No staff user CRUD or custom role editor. No audit/customer/order search, filter, or pagination. |
| **Notifications & Outbox** | **Minimal Local Queue Only** | Transactional outbox rows inserted inside Room transactions (`CONFIG_REQUIRED` or `QUEUED`), idempotency key uniqueness, manual retry button. | Missing `notification_templates`, `notification_attempts`, exponential backoff worker, dead-letter management, delivery webhooks, provider adapters (Africa's Talking SMS / WhatsApp Cloud API). |
| **Offline Sync & Recovery** | **Missing** | App operates fully offline against local Room DB. | No sync metadata (`serverId`, `syncVersion`, `syncStatus`, `pendingMutationId`), no outbound command queue, no `WorkManager` background sync, no conflict resolution, no stale-cache indicator, and no guard preventing authoritative offline financial/release actions when connected to a live server. |
| **Security & Data Protection** | **Early Prototype** | Exact `BigDecimal` math, non-guessable public references, zero-permission Photo Picker, creator-policy compliant manifest (no `SEND_SMS`/`READ_SMS`), audit logging. | No authentication/JWT/Keystore token storage, no TLS pinning or certificate policy, no encrypted database/preferences, plaintext OTPs, unused template dependencies (`firebase-ai`, `firebase-appcheck-*`) still declared in `app/build.gradle.kts`, no redaction logger, `allowBackup="true"` exposes local Room DB to cloud backup unless restricted. |
| **Navigation, Tests & Docs** | **Incomplete** | Adaptive `NavigationBar` / `NavigationRail` shell, `enableEdgeToEdge()`, custom adaptive icon, bundled Google Fonts (`Plus Jakarta Sans`, `JetBrains Mono`), clean compilation. | `MainActivity` uses `mutableStateOf("home")` string switching instead of `Navigation Compose` backstack/saved state. **Room `exportSchema = false` with zero migrations.** Only template tests (`2+2==4`, `app_name` check). Zero documentation (`README.md`, `BUILD.md`, `.env.example` API vars, RBAC matrix, deployment/backup runbook). |

### Specific Existing Architectural Conflicts
1. **Single-Device Room vs. Multi-User MySQL Source of Truth:** Room currently enforces business invariants and sequence numbering (`INV-00001`). Two phones operating independently would generate colliding invoice/receipt numbers and conflicting balances.
2. **Client-Side RBAC vs. Server-Side Authorization:** `RolePermissions` currently guards calls in Android memory using a switchable role dropdown. In production, every API endpoint and background job must independently enforce JWT identity, permissions, and module entitlements.
3. **Ephemeral Android Media URIs vs. Private S3 Object Storage:** Condition photos currently store transient Photo Picker URIs; production requires durable local staging followed by authenticated upload to private S3-compatible storage and short-lived signed access URLs.
4. **Offline Mode Constraints:** Spec §3.4 explicitly prohibits claiming payments, bookings, releases, or status changes succeeded while offline on a shared-server installation. Offline mode must distinguish **saved local drafts** from **server-confirmed transactions**.

---

## 2. Target Production Architecture

### High-Level Dual-Layer Architecture (Modular Monolith + Adaptive Android Client)

```text
┌────────────────────────────────────────────────────────────────────────────┐
│                      CLIENT LAYER (Per Installation)                       │
├──────────────────────────────────────────┬─────────────────────────────────┤
│  Android Staff POS & Field App (Compose) │  Web / PWA (Separate Deliverable)│
│  ┌────────────────────────────────────┐  │  • Public site & booking forms  │
│  │ Material 3 Adaptive UI             │  │  • OTP customer portal          │
│  │ Navigation Compose + Backstack     │  │  • Desktop management & reports │
│  │ Role & Entitlement Route Guards    │  └────────────────┬────────────────┘
│  └─────────────────┬──────────────────┘                   │
│  ┌─────────────────▼──────────────────┐                   │
│  │ Offline Draft & Cache Layer (Room) │                   │
│  │ • Read cache + sync metadata       │                   │
│  │ • Pending draft/upload queue       │                   │
│  │ • WorkManager + Encrypted Prefs    │                   │
│  └─────────────────┬──────────────────┘                   │
│  ┌─────────────────▼──────────────────┐                   │
│  │ Retrofit + OkHttp + Moshi Client   │                   │
│  │ • Bearer JWT + Refresh rotation    │                   │
│  │ • Idempotency-Key + Retry/Backoff  │                   │
│  └─────────────────┬──────────────────┘                   │
└────────────────────┼──────────────────────────────────────┼────────────────┘
                     │ HTTPS REST JSON (/api/v1)            │
                     ▼                                      ▼
┌────────────────────────────────────────────────────────────────────────────┐
│              AUTHORITATIVE BACKEND (FastAPI Modular Monolith)              │
│  ┌───────────────────────┬──────────────────────────┬───────────────────┐  │
│  │ API Routers (/api/v1) │ Domain Service Layer     │ Auth & Guards     │  │
│  │ • Auth / Capabilities │ • Carpet state machine   │ • Argon2id / JWT  │  │
│  │ • Carpet / Storage    │ • Cleaning/Release gates │ • Refresh rotate  │  │
│  │ • Car Wash            │ • BigDecimal/Decimal(14,2)• RBAC & Entitlement│ │
│  │ • Finance / M-Pesa    │ • Immutable snapshots    │ • Rate limits     │  │
│  │ • Public / OTP        │ • Storage accrual engine │ • Webhook HMAC    │  │
│  │ • Reports / Audit     │ • Outbox event writer    │ • Redacted logs   │  │
│  └───────────┬───────────┴────────────┬─────────────┴─────────┬─────────┘  │
└──────────────┼────────────────────────┼───────────────────────┼────────────┘
               ▼                        ▼                       ▼
┌──────────────────────┐ ┌───────────────────────────┐ ┌─────────────────────┐
│ MySQL 8.x (InnoDB)   │ │ Celery + Redis Workers    │ │ External Adapters   │
│ • utf8mb4, strict SQL│ │ • Outbox SMS/WA delivery  │ │ • Safaricom Daraja  │
│ • DECIMAL money/area │ │ • Daily Nairobi accruals  │ │ • Africa's Talking  │
│ • Alembic migrations │ │ • Overdue reminders       │ │ • WhatsApp Cloud    │
│ • Append-only audit  │ │ • M-Pesa reconciliation   │ │ • Private S3 Bucket │
└──────────────────────┘ └───────────────────────────┘ └─────────────────────┘
```

### Authoritative Data Flow & Source-of-Truth Rule
- **Online (Primary Mode):** Android UI submits typed commands with an `Idempotency-Key` to FastAPI `/api/v1`. MySQL commits the authoritative transaction (status change + immutable snapshot + audit event + outbox row). Android updates its Room cache from the confirmed server response.
- **Offline (Safe Draft Mode):** Only explicitly permitted field actions (intake drafts, measurement drafts, condition photo staging inside app-private storage, read-only queue viewing) save to Room with `SYNC_PENDING_DRAFT` badges. **Payments, M-Pesa initiation, invoice finalization, refunds, and unpaid/final release overrides require live server confirmation** unless offline cash-voucher mode is explicitly approved by the owner.
- **Installation Isolation:** One codebase, separate deployment, separate MySQL database, separate secrets, separate S3 prefix, and separate backup schedule per client business (no shared multi-tenant `tenant_id` columns).

### Visual & UX Consistency Baseline (Preserve Existing Design System)
- **Theme:** Retain the established Swiss-precision POS palette (`#0F4C5C` Deep Slate Teal primary, `#B45309` Warm Amber warnings/pending, `#047857` Emerald paid/passed, `#B91C1C` Crimson blocked/error), light/dark Material 3 tokens, and bundled **`Plus Jakarta Sans`** + **`JetBrains Mono`** fonts.
- **Adaptive Layouts:** Phones use `NavigationBar` with stacked cards; tablets/foldables (`>= 600.dp`) use `NavigationRail` and master-detail split panes for Carpet Orders / Car-Wash Queue / Finance Invoices.
- **Touch & Accessibility:** All interactive controls maintain `48.dp` minimum touch targets, `testTag` hooks, content descriptions, edge-to-edge `WindowInsets`, loading skeletons, recoverable error banners, and clear **Online / Offline / Sync Pending / Config Required** badges.

---

## 3. Data Strategy & Schema Alignment

To align Room with the authoritative MySQL 8.x schema (spec §10), standardize **public non-guessable references** (`CUS-`, `PKP-`, `CRP-`, `ITM-`, `QT-`, `BKG-`, `CWJ-`, `INV-`, `RCP-`, `PAY-`, `RFD-`) as cross-system correlation keys and add explicit foreign keys, decimal precision, UTC timestamps, and Nairobi local calendar dates:

- **Sync Metadata Columns (Room cache tables):** `remoteId`, `syncVersion`, `syncStatus` (`SYNCED`, `DRAFT_LOCAL`, `UPLOAD_PENDING`, `CONFLICT`, `FAILED`), `lastSyncedAtUtc`, `idempotencyKey`.
- **Missing Entities to Add (MySQL + Room mirror where cached):**
  - Identity & Config: `business_settings`, `users`, `roles`, `permissions`, `user_roles`, `role_permissions`, `refresh_sessions`, `customer_contact_preferences`.
  - Carpet Operations: `pickup_request_events`, `pickup_dispatches`, `collections`, `collection_items` (linking individual `carpet_items`), `deliveries`, `delivery_items`, `condition_record_files`, `quotation_lines`.
  - Car Wash Operations: `booking_services`, `job_assignments`.
  - Finance Integrity: `invoice_storage_links` (replacing fragile `unitSnapshot == "DAY"` check), `customer_credit_ledger` (overpayments/deposits), explicit `payment_allocation_id` on `refunds`, and `unique_active_invoice_scope` guard against duplicate invoicing.
  - Files & Comms: `file_assets` (MIME, size, SHA-256 checksum, S3 key, upload state), `notification_templates`, `notification_attempts`, hashed OTP digests in `public_verification_tokens`.
- **Nullable-Safe MySQL Uniqueness:** Avoid assuming MySQL `UNIQUE` restricts duplicate `NULL`s; enforce partial/scoped uniqueness using non-null composite keys or generated virtual columns.

---

## 4. Phased Implementation Roadmap

### Phase 1 — Remediation, Architecture Foundation & Hygiene
- **Objectives:** Stabilize the existing Android codebase, fix verified local bugs without losing working functionality, establish safe Room schema versioning, and lock the canonical API contract between Android and FastAPI.
- **Features & Components to Implement:**
  - Replace `mutableStateOf("home")` route switching with **Navigation Compose** proper backstack, saved-state restoration, and role/entitlement route guards.
  - Enable Room `exportSchema = true`, define explicit versioned `Migration` objects, and disable uncontrolled cloud backup of sensitive POS tables (`backup_rules.xml` / `data_extraction_rules.xml`).
  - Fix existing local logic defects:
    - Copy Photo Picker selections into app-private durable storage (`filesDir/evidence/`) with SHA-256 checksum and MIME/size validation so images survive restarts.
    - Fix `storage` rounding rule (`PARTIAL_DAY_ROUND_UP`) and `PER_ORDER` ready-date calculation inside the storage accrual engine.
    - Block duplicate invoicing of the same order/job lines and replace `"DAY"` string matching with explicit storage-accrual links.
    - Fix `verifyPublicTrackingOtp` to resolve `CARPET_ORDER` (`CRP-...`) references cleanly.
    - Fix Car Wash booking/walk-in dialogs to show selectable catalogue services and fix refund modal to pick the exact allocated payment/invoice link.
  - Remove or comment out unused template dependencies (`firebase-ai`, `firebase-appcheck-*`) after validating dependency list, keeping signing configs untouched.
  - Author OpenAPI v1 contract specification and repository `README.md` / `BUILD.md` baseline describing the dual-client architecture.
- **Source Modules Affected:** App entry/navigation shell, Room DB entities/DAO/migrations, Domain math & state machine, Carpet/Car Wash/Finance/Portal UI screens, Gradle config, backup XML rules, project docs.
- **Dependencies:** User confirmation of dual-client architecture (Android + FastAPI/MySQL backend) and key storage policy rules.
- **Expected Deliverables:** Cleanly migrated Room v2 schema, working Navigation Compose backstack, durable photo staging, bug-fixed local workflows, unit/Robolectric baseline tests covering `DecimalMath`, `StateMachine` gates, and storage accruals, plus draft OpenAPI v1 contract.
- **Acceptance Criteria:**
  - App survives process death and screen rotation preserving active navigation state and picked photo previews.
  - Duplicate invoicing attempt is rejected with a clear domain message.
  - `PARTIAL_DAY_ROUND_UP` vs. `FULL_CALENDAR_DAY` produces distinct, verified accrual counts.
  - All existing workflows pass automated JVM unit/Robolectric tests with zero regressions.
- **Outstanding Business Decisions:** Confirm storage `PER_ITEM` vs. `PER_ORDER` default and partial-day rounding behavior; confirm whether Firebase libraries are needed for anything future or should be removed.

---

### Phase 2 — FastAPI Backend, MySQL 8.x Database & Authentication Core
- **Objectives:** Create the authoritative modular-monolith backend service (separate deployable service/repository), MySQL 8.x schema, Alembic migrations, secure staff authentication, RBAC, and module entitlement enforcement.
- **Features & Components to Implement:**
  - FastAPI application skeleton with `/api/v1` domain routers, Pydantic v2 strict schemas, centralized exception envelope, structured redacted logging, CORS allowlist, security headers, health/readiness endpoints, and public-endpoint rate limiting.
  - SQLAlchemy 2.x models & Alembic initial migration matching all PDF §10 entities (InnoDB, `utf8mb4`, `DECIMAL` money/dimensions, UTC instants, `FK RESTRICT` on financial/historical records, append-only audit/history tables, nullable-safe uniqueness indexes).
  - Seed CLI command (idempotent): creates default roles, granular permissions, module entitlements, installation profile shell, and initial Owner account with forced password change (no fake orders/payments).
  - Authentication: Argon2id password hashing, short-lived JWT access tokens, rotating/revocable refresh sessions stored hashed in `refresh_sessions`, login throttling/lockout, password reset flow, and `/installation/capabilities`.
  - Server-side FastAPI dependencies enforcing RBAC permissions and module entitlements on **every** protected route.
- **Source Modules Affected:** New backend service (`core`, `database`, `models`, `schemas`, `repositories`, `services`, `api/v1`, `migrations`, `cli`, `.env.example`, deployment templates).
- **Dependencies:** Phase 1 OpenAPI v1 contract alignment.
- **Expected Deliverables:** Complete FastAPI + MySQL + Alembic codebase, OpenAPI spec served at `/openapi.json`, RBAC permission matrix doc, and isolated per-client `.env.example`.
- **Acceptance Criteria:**
  - Migrations apply cleanly on a fresh MySQL 8.x database with strict SQL mode enabled.
  - Every protected endpoint returns `401` without valid JWT, `403` without required permission, and `403/404` when its owning module is disabled.
  - Disabling a module preserves historical records in read-only endpoints.
  - Passwords, tokens, OTPs, and payment credentials never appear in API responses or logs.
- **Outstanding Business Decisions:** Final hosting choice (Linux VPS vs. managed cloud container/DB), domain/TLS strategy, password complexity & session TTL defaults, and whether initial staff accounts require mandatory MFA.

---

### Phase 3 — Android Live Backend Integration, Auth & Session Layer
- **Objectives:** Connect the existing Android app to the live FastAPI `/api/v1` backend with real staff authentication, strongly typed networking, dynamic server configuration, and centralized error handling.
- **Features & Components to Implement:**
  - Build a real `NetworkClientFactory` (OkHttp + Retrofit + Moshi codegen adapters) reading `serverBaseUrl` from encrypted DataStore/settings (HTTPS required in production builds; localhost cleartext strictly scoped to debug).
  - Replace `PosApiService`'s untyped `Map<String, Any?>` signatures with strict `@JsonClass` request/response DTOs matching OpenAPI v1 (including pagination cursors/pages, validation error maps, and `Idempotency-Key` headers).
  - Implement real **Login, Logout, Forced Password Change & Session Expiry** screens on Android, storing JWT access/refresh tokens securely using Android Keystore-backed encryption (replacing the unauthenticated in-memory role switcher in production mode).
  - Implement `OkHttp` Auth `Interceptor` + `Authenticator` for seamless refresh-token rotation and graceful revocation sign-out.
  - Hydrate enabled modules, permissions, business profile, and active currency/timezone from `/api/v1/installation/capabilities` immediately after login.
  - Implement dual-source repository routing (`RemoteFirstWithRoomCache` when connected to a backend vs. clearly labeled `Demo/Local Standalone Mode` only in debug/unprovisioned setups).
  - Centralize HTTP/network/validation/conflict error mapping (`401`, `403`, `409 Conflict`, `422 Validation`, `429 Rate Limited`, `5xx`, timeout) into actionable UI feedback without losing entered form drafts.
- **Source Modules Affected:** Remote API layer, new Auth/Session manager & encrypted preferences, Login/Session screens, `PosViewModel`, Repositories, Navigation shell (auth gate before staff tabs).
- **Dependencies:** Phase 2 live/staging FastAPI endpoints & OpenAPI schema.
- **Expected Deliverables:** Working Android login + token refresh flow, strongly typed Retrofit DTO layer, live capability-driven navigation & permission rendering, and structured error banners.
- **Acceptance Criteria:**
  - Unauthenticated launch presents Login (never defaults to `OWNER`).
  - Expired access token silently rotates once; revoked refresh token forces clean logout without crashing.
  - Server-side `403` / `409` / `422` errors surface exact user-readable messages without fabricating success.
  - Changing `mpesaConfigured` / `smsConfigured` reflects real server capability state — manual client toggle switches are removed.
- **Outstanding Business Decisions:** Whether field devices should be pre-provisioned with client `serverBaseUrl` (MDM/QR enrollment) or typed once during setup; PIN/biometric quick-unlock timeout for shared counter tablets.

---

### Phase 4 — Offline Architecture, Background Sync & Conflict Recovery
- **Objectives:** Make Android field and floor workflows resilient to intermittent connectivity while upholding strict financial and state-transition integrity.
- **Features & Components to Implement:**
  - Upgrade Room entities with `remoteId`, `syncVersion`, `syncStatus`, and `lastSyncedAtUtc`, plus a dedicated `pending_sync_operations` outbound queue table carrying `idempotencyKey`, entity target, payload JSON, attempt count, and last error.
  - Define explicit **Offline Policy Matrix** enforced in UI & repository:
    - *Allowed offline (saved as local draft / queued):* Reading cached queues, drafting pickup/intake notes, capturing measurement drafts, staging condition photos in app-private storage, logging draft notes.
    - *Blocked offline (server confirmation mandatory):* M-Pesa initiation, cash settlement & global receipt issuance, refunds, invoice finalization, unpaid/override carpet release, entitlement/pricing/permission changes, OTP verification.
  - Implement **WorkManager** constrained workers for: (1) uploading staged evidence photos to presigned private S3 URLs, (2) draining `pending_sync_operations` sequentially with exponential backoff, and (3) incremental pull sync using `updated_since` cursors.
  - Build a **Sync Status & Conflict Resolution Drawer** showing online/offline state, pending draft count, failed uploads, and manual retry/discard controls. Handle optimistic locking `409 Conflict` responses (e.g., two staff updating the same carpet status/measurement) with a side-by-side "Server Version vs. Local Draft" review dialog — never silently overwriting history.
- **Source Modules Affected:** Room DB schema + migrations, new Sync Engine & WorkManager workers, Connectivity observer, File upload manager, Global App Bar sync indicator + Conflict Drawer.
- **Dependencies:** Phase 3 authenticated Retrofit client & Phase 2 idempotency/optimistic-locking headers (`If-Match` / `version`).
- **Expected Deliverables:** Working offline-safe draft queue, background photo uploader, `WorkManager` sync scheduler, connectivity banner, and conflict resolution dialog.
- **Acceptance Criteria:**
  - Airplane-mode draft measurement and photo survive app restart and upload idempotently once reconnected (zero duplicate records on retry).
  - Attempting M-Pesa initiation or release override while offline displays a clear "Connection required — action not performed" error.
  - Concurrent measurement revision from two clients creates clean revision conflict review rather than silently dropping a revision.
- **Outstanding Business Decisions:** Decide whether offline cash receipt vouchers are strictly prohibited or permitted via pre-allocated per-device receipt ranges when internet is down in the field.

---

### Phase 5 — Complete Carpet Care, Storage & Private File Pipeline
- **Objectives:** Deliver the full, spec-compliant Carpet Care lifecycle end-to-end across Android, FastAPI/MySQL, Celery, and private S3 storage.
- **Features & Components to Implement:**
  - **Pickup Lifecycle:** Add `pickup_request_events` history, **Reschedule Proposal** dialog, **Dispatch Assignment** (`pickup_dispatches` with driver + scheduled window), and **Collection Event** (`collections` + `collection_items` explicitly mapping each physical carpet item, count discrepancies, customer confirmation, and proof photo).
  - **Order & Item Operations:** Search, filter (by status, date, overdue, re-clean exception), and pagination; selectable catalogue services per item; **QR code label generation & in-app scanning** (with manual reference fallback and zero extra sensitive data in QR payload); staff assignment per cleaning stage.
  - **Measurements & Evidence:** Full append-only revision history backed by MySQL; multi-photo **pre-cleaning damage evidence** uploaded via presigned S3 PUT URLs (`file_assets` + `condition_record_files`, checksum/MIME/size validation, short-lived signed GET URLs for viewing).
  - **Quotations:** Multi-line `quotation_lines` (cleaning + stain treatment + fringe repair + minimum charge + discount + tax), expiry timestamp, customer acceptance/decline/revision flow.
  - **Quality Control & Handover:** Failed QC routes back to `RECLEAN_REQUIRED` with defect photos & notes; `READY_FOR_COLLECTION` / `AWAITING_DELIVERY` triggers Ready notification + immutable `storage_policy_snapshots`. Implement full **Delivery Runs** (`deliveries` + `delivery_items`) and **Release Proof** (recipient name, signature/photo, delivery confirmation) gated by live balance check.
  - **Storage Engine (Backend Celery Beat):** Idempotent daily accrual worker running on `Africa/Nairobi` local calendar dates, respecting configured `scope`, `grace_days`, `boundary`, and `rounding_rule`, generating linked `storage_accruals` rows, stopping strictly at actual release timestamp, and enqueueing grace-ending & overdue reminders.
- **Source Modules Affected:** Backend Carpet/Storage/File routers, services & Celery tasks; Android Carpet Care screens, Item Detail screen, Photo uploader, QR utility, Search/Filter bar.
- **Dependencies:** Phases 2–4 (MySQL, Auth, S3 adapter, Sync/Upload pipeline).
- **Expected Deliverables:** Complete Carpet Care workflow with S3-backed photos, QR lookup, dispatch/collection/delivery entities, multi-line quotes, and automated Celery daily storage accruals.
- **Acceptance Criteria:**
  - Cannot enter `CLEANING` without measurement + required condition evidence + approved quote unless privileged role supplies audited override reason.
  - Re-running the daily storage accrual job multiple times for the same date creates zero duplicate rows.
  - Storage accrual stops on the exact local release date.
  - Failed QC never appears ready and visibly flags the parent order summary.
  - Deleting or disabling `CARPET_CARE` or `STORAGE` retains all historical orders, photos, and accruals read-only.
- **Outstanding Business Decisions:** Carpet pricing table & minimum charge, stain/specialty add-on catalogue, quote expiry days, storage scope (`PER_ITEM` vs `PER_ORDER`), grace-day cutoff, partial-day rounding, and pickup/delivery fee zones.

---

### Phase 6 — Complete Car Wash Module
- **Objectives:** Close all Car Wash workflow gaps with configurable catalogue tiers, operating hours, bay capacity checks, staff assignments, real quality inspections, and vehicle service history.
- **Features & Components to Implement:**
  - **Catalogue & Capacity:** Multi-service selector (`booking_services`) covering vehicle body-type tiers (Saloon, SUV, Van, Motorbike), configurable expected durations, operating hours, bay definitions, and per-slot concurrent capacity validation on the backend.
  - **Booking Decisions:** Staff **Approve / Reschedule Proposal / Reject (reason required)** with automatic outbox notifications and check-in conversion into service jobs.
  - **Job Execution:** Dedicated **Bay Assignment** (`job_assignments`), multi-operator tracking, stage timers (start/completed/handed-over timestamps for turnaround reporting), optional pre/post-wash photo evidence, and **pass/fail Quality Inspection** (failing returns the job to `IN_PROGRESS` for re-wash instead of auto-passing).
  - **Vehicle Profile & History:** Searchable vehicle directory (`registrationNumber`) displaying linked owner, all past bookings, completed service jobs, invoices, and inspection notes.
- **Source Modules Affected:** Backend Car Wash routers/services/models; Android Car Wash screens (new Vehicle History view, Service picker, Reschedule dialog, QC Fail/Pass dialog, Bay filter).
- **Dependencies:** Phases 2–3 (MySQL, Auth, Catalogue).
- **Expected Deliverables:** Complete configurable Car Wash module with real slot-capacity validation, multi-service jobs, operator assignments, QC rework loop, and vehicle service history.
- **Acceptance Criteria:**
  - Overbooking a fully occupied date/time slot returns a clear `409 Conflict` from the backend.
  - A failed car-wash QC returns the job to `IN_PROGRESS` and prevents handover until passed.
  - Multi-service walk-ins snapshot exact line prices unaffected by later catalogue price changes.
- **Outstanding Business Decisions:** Final wash service list, body-type pricing tiers, expected minutes per service, operating hours, bay count, and max simultaneous bookings per slot.

---

### Phase 7 — Finance, Daraja M-Pesa Integration & Reconciliation
- **Objectives:** Turn local financial tracking into a hardened, ledger-safe payment system supporting Cash, live Safaricom Daraja M-Pesa, unapplied credits/deposits, refunds, reconciliation, and compliant receipts.
- **Features & Components to Implement:**
  - **Ledger-Safe Invoicing:** Support deposits, partial payments, advance payments, optional combined Carpet/Car Wash invoices (configurable), strict idempotency preventing duplicate invoicing of the same billable lines, and explicit `invoice_storage_links` tying each accrued storage day to an invoice line.
  - **Unapplied Credit & Allocations:** Multi-invoice payment allocation UI, **customer credit ledger** for overpayments/advance deposits, and explicit allocation history.
  - **Safaricom Daraja M-Pesa Adapter (Backend):**
    - Server-side OAuth token caching, STK Push initiation (reading credentials strictly from server secrets), dynamic password/timestamp signing.
    - Public **Callback/Webhook endpoint** protected by signature/source verification, replay protection, strict `idempotencyKey` (`CheckoutRequestID`), and payload logging with redacted PII.
    - Celery **STK Query / Reconciliation Worker** polling stuck `INITIATED_PENDING` transactions and routing unmatched/duplicate callbacks to an **Exception Reconciliation Queue** for Cashier/Manager review.
  - **Refunds & Receipts:** Refund linked to specific `payment_allocation_id` (supporting partial refunds and cash/M-Pesa refund reference), sequential gap-free receipt generation inside DB transactions, downloadable/printable PDF receipt & share sheet via Android `Intent` (zero broad storage permissions).
- **Source Modules Affected:** Backend Finance/M-Pesa routers, Daraja adapter, webhook handler, reconciliation worker; Android Finance screen (Invoice detail sheet, Allocation/Credit view, M-Pesa Reconciliation Queue tab, Receipt preview/share).
- **Dependencies:** Phases 2–3, Safaricom Daraja sandbox/production credentials, public HTTPS callback URL.
- **Expected Deliverables:** Ledger-safe invoicing, live Daraja STK Push adapter + webhook handler, reconciliation queue UI, unapplied credit management, partial refund linking, and shareable PDF receipts.
- **Acceptance Criteria:**
  - Initiating STK Push never marks an invoice paid; only a validated callback or reconciled Daraja query creates a confirmed payment and allocation.
  - Replaying the exact same Daraja callback JSON multiple times creates exactly **one** payment record and allocation.
  - Partial payment always derives `PARTIALLY_PAID` and continues blocking unpaid carpet release unless overridden.
  - Refunding part of a payment immediately recalculates invoice balance due and audit trail.
- **Outstanding Business Decisions:** Paybill vs. Till shortcode, combined vs. separate Carpet/Car Wash invoices, tax/VAT inclusive vs. exclusive rules, fiscal/eTIMS integration requirement, and refund approval limits by role.

---

### Phase 8 — Notifications Engine (SMS & WhatsApp Adapters)
- **Objectives:** Deliver a reliable, provider-neutral transactional outbox pipeline with configurable templates, retry/backoff, dead-letter recovery, and delivery status tracking.
- **Features & Components to Implement:**
  - Provider-neutral `NotificationProvider` interface in FastAPI with replaceable **Africa's Talking SMS adapter** and optional **WhatsApp Business Cloud API adapter** (disabled until configured).
  - Manageable `notification_templates` (pickup received/confirmed/rescheduled/rejected, quote ready/decided, payment received, carpet ready, storage grace warning, storage daily charge, released/delivered, booking decision, OTP code) with variable substitution preview.
  - **Transactional Outbox Worker (Celery):** Claims committed `QUEUED` rows using row locking (`FOR UPDATE SKIP LOCKED`), writes every gateway attempt to `notification_attempts`, applies exponential backoff retries, moves exhausted items to `DEAD_LETTER`, and handles delivery-report webhooks.
  - Android Outbox screen enhancements: status filters (`CONFIG_REQUIRED`, `QUEUED`, `SENT`, `RETRY_SCHEDULED`, `DEAD_LETTER`), attempt log inspection, dead-letter manual replay, and real server-reported provider health banner.
- **Source Modules Affected:** Backend Notification models, template service, SMS/WhatsApp adapters, Celery outbox worker, DLR webhook; Android Outbox screen & Template preview under Manage.
- **Dependencies:** Phase 2 (Celery/Redis + outbox schema) and provider credentials when activating live delivery.
- **Expected Deliverables:** Working SMS adapter, optional WhatsApp adapter, template editor, retry/dead-letter worker, and delivery tracking UI.
- **Acceptance Criteria:**
  - Provider outage never rolls back a pickup confirmation, payment, quote, or status transition.
  - Duplicate event triggers with the same `idempotencyKey` never send duplicate SMS messages.
  - Missing credentials display honest `CONFIG_REQUIRED` status and never pretend messages were delivered.
- **Outstanding Business Decisions:** Confirm live SMS provider account, Sender ID approval, WhatsApp Business API adoption timeline, and customer reminder frequency (e.g., Day 5 grace warning, Day 8 overdue).

---

### Phase 9 — Customer Portal (Web PWA & Verification Hardening)
- **Objectives:** Deliver the public-facing customer website and secure self-service portal as a separate responsive React + TypeScript + Vite PWA connected to the same FastAPI `/api/v1` backend, plus hardened OTP verification.
- **Features & Components to Implement:**
  - Public routes (per spec §12): `/`, `/services` (published catalogue/prices), `/carpet-pickup`, `/car-wash-booking`, `/track-order`, `/track-booking`, `/contact`.
  - **Hardened OTP Verification:** Salted hash storage in `public_verification_tokens`, expiry (`10 min`), max attempt lockout, per-IP and per-phone rate limiting, CAPTCHA/bot protection on public forms, and generic non-enumerating responses.
  - Safe customer-facing projection DTOs covering **all** public reference types (`PKP-...`, `CRP-...`, `ITM-...`, `BKG-...`) with zero internal IDs, staff notes, or cost internals exposed.
  - Android Customer Portal preview updated to call the live `/api/v1/public/*` endpoints (clearly marked as "Preview / Kiosk Mode") with `CRP-...` order lookup fixed.
- **Source Modules Affected:** New React/TypeScript/Vite PWA repository (`public`, `auth`, `portal`, `management` routes, service worker shell cache); Backend public router & rate limiter; Android `CustomerPortalScreen`.
- **Dependencies:** Phase 2 public endpoints, Phase 8 SMS OTP delivery.
- **Expected Deliverables:** Separate installable public + staff React PWA, hardened OTP tracking across all reference types, and consistent public form validation.
- **Acceptance Criteria:**
  - Invalid/non-existent references produce the exact same generic OTP response message as existing ones (prevents phone/order enumeration).
  - Expired or brute-forced OTPs lock out cleanly.
  - PWA offline shell never caches customer PII on shared devices or pretends bookings succeeded offline.
- **Outstanding Business Decisions:** Public branding/content/legal policies, custom domain, whether online customers can accept/decline carpet quotes directly via portal link, and whether M-Pesa deposit payments are exposed publicly in the portal.

---

### Phase 10 — Management, Reporting, Staff Admin & Audit Views
- **Objectives:** Complete the executive and operations management workspace with permission-restricted financial/operational reports, user/role administration, and searchable audit trails.
- **Features & Components to Implement:**
  - **Staff & RBAC Management:** Create/deactivate employee accounts, reset passwords, assign multiple roles, create **custom roles** with granular permission toggles (per spec §2), and view active refresh sessions with remote revoke.
  - **Reporting Module (Backend SQL aggregations + Android & Web Charts):**
    - Date-range filterable reports with explicit calculation basis labels (*invoice date vs. payment date vs. completion date* — never mixing cash collected with invoiced revenue).
    - Reports: Revenue by module, daily/weekly/monthly sales, payment method split (Cash vs. M-Pesa), outstanding/aging receivables, unapplied deposits/credits, refunds, carpet items by status, ready/overdue storage aging, daily storage accruals, delivery vs. collection split, car-wash bookings & bay utilization, staff workload, and intake-to-release turnaround time.
    - CSV / PDF export generated server-side with `VIEW_FINANCIAL_REPORTS` permission check.
  - **Searchable Audit Explorer:** Filter by actor, action (`OVERRIDE_*`, `UPDATE_SERVICE_PRICE`, `ISSUE_REFUND`, role/module changes), target reference, outcome, and date range with pagination.
  - **Installation Configuration Center:** Full editors for business profile, tax settings, operating hours, bay capacity, storage policy approval history, and read-only provider connectivity health checks (never exposing raw secret values).
- **Source Modules Affected:** Backend Reports, Users/Roles, Audit, Settings routers/services; Android new `ReportsScreen`, `StaffRolesScreen`, enhanced `ManageScreen`, and charting component (using a verified Android charting library validated via `dependency-advisor`).
- **Dependencies:** Phases 2–8 data models and permissions.
- **Expected Deliverables:** Complete reporting suite (Android + Web), custom role builder, employee management, remote session revocation, and filterable paginated audit explorer.
- **Acceptance Criteria:**
  - Users without `VIEW_FINANCIAL_REPORTS` receive `403` from financial report endpoints and cannot view revenue exports.
  - Financial reports reconcile exactly against raw invoice, allocation, storage accrual, and refund ledgers.
  - Every price edit, permission change, refund, and cleaning/release override appears accurately in the filterable audit trail.
- **Outstanding Business Decisions:** Default report export format/retention, approval limits per role, and whether managers can view cross-module financial totals.

---

### Phase 11 — Security Hardening, Automated QA & Compliance
- **Objectives:** Verify cryptographic, authorization, privacy, and Google Play compliance requirements across Android and backend before any live traffic.
- **Features & Components to Implement:**
  - **Backend Security:** Automated security tests covering IDOR/reference enumeration, RBAC denials across every role × endpoint, module-disabled bypass attempts, Daraja webhook spoofing/replay, SQL injection/mass-assignment, oversized/disguised file upload rejection, and PII/token log-redaction tests.
  - **Android Security & Play Compliance:** Keystore-encrypted token storage, `network_security_config.xml` enforcing HTTPS in release builds, `allowBackup="false"` (or excluded DB/prefs), ProGuard/R8 release rules (with verification of Moshi/Retrofit models), `dependency-advisor` audit of all libraries, and manifest audit confirming zero prohibited Creator Program permissions.
  - **Comprehensive Automated Test Suites:**
    - *Android JVM + Robolectric:* `DecimalMath` rounding, `StateMachine` cleaning/release gates, storage accrual idempotency & `PARTIAL_DAY_ROUND_UP`, invoice duplication guard, offline draft persistence & conflict UI, Room migration tests.
    - *Backend pytest (against isolated MySQL test DB):* Transactional integrity, concurrency tests on receipt sequences & storage accruals, M-Pesa callback idempotency, OTP expiry/lockout, RBAC matrix.
  - **Zero-Secret Hygiene:** Confirm `.env.example` holds blanks/placeholders only, git history contains zero credentials, and AI Studio Secrets / server secret manager inject runtime values.
- **Source Modules Affected:** Backend test suite & security middleware; Android unit/Robolectric tests, `network_security_config.xml`, backup rules, ProGuard rules, Gradle build config.
- **Dependencies:** Phases 2–10 feature-complete.
- **Expected Deliverables:** Passing automated test suites, dependency/manifest compliance report, and security verification checklist.
- **Acceptance Criteria:**
  - All critical business invariants (cleaning gate, release gate, partial payment, idempotent accruals, idempotent callbacks, RBAC) have automated passing tests.
  - Release APK builds cleanly with zero prohibited permissions and HTTPS-only traffic.
- **Outstanding Business Decisions:** External penetration test requirement before production launch and formal privacy/Kenya Data Protection Act (ODPC) compliance review.

---

### Phase 12 — Production Readiness, Deployment, Backups & Documentation
- **Objectives:** Package deployable artifacts, operational runbooks, backups, monitoring, and full handover documentation for client-isolated installations.
- **Features & Components to Implement:**
  - **Deployment Packaging:** Containerized/systemd deployment guides for FastAPI, Celery worker, Celery beat, Redis, MySQL 8.x, Nginx/Caddy HTTPS reverse proxy, and React PWA static hosting per client installation.
  - **Backup & Restore Automation:** Daily encrypted MySQL dump + binlog/PITR strategy, S3 object-versioning/backup policy, documented restore drill procedure, and verified RTO/RPO targets.
  - **Observability & Alerting:** Structured JSON logs (with secret/PII redaction), uptime/readiness monitors, Celery queue depth & dead-letter alerts, storage accrual failure alerts, M-Pesa stuck-pending transaction alerts, and crash/ANR monitoring for Android.
  - **Complete Handover Documentation Suite:** Repository root `README.md`, `BUILD.md`, `.env.example`, Database schema & Alembic migration guide, API/OpenAPI guide, RBAC matrix, Workflow/state diagrams, Daraja/SMS/WhatsApp/S3 setup guides, Upgrade/rollback runbook, Manual QA checklist, and Known Limitations register.
  - **Release Readiness:** Android release signing workflow (via CI secrets / Play App Signing without modifying template debug signing), versioned release notes, and pilot installation walkthrough.
- **Source Modules Affected:** Root documentation, deployment/backup scripts & templates, monitoring config, Android release metadata.
- **Dependencies:** Phase 11 verified build & test sign-off.
- **Expected Deliverables:** Complete production runbook, backup/restore automation, monitoring dashboards/alert rules, and complete root documentation suite.
- **Acceptance Criteria:**
  - A fresh client installation can be provisioned from docs alone with isolated DB, secrets, S3 prefix, and backup policy without editing source code.
  - Backup restore test recovers both MySQL relational records and private S3 condition photos cleanly.
  - Handover checklist clearly distinguishes automated-tested, manually verified, and pending owner-configuration items.
- **Outstanding Business Decisions:** Target backup retention window, hosting region (latency to Kenya/East Africa & data residency), support SLA/alert routing channel, and pilot launch date.

---

## 5. Summary Phase Dependency Graph

```text
Phase 1 (Stabilize Room, Fix Local Bugs, OpenAPI v1 Contract)
   │
   ▼
Phase 2 (FastAPI + MySQL 8.x + Alembic + Auth/RBAC Core)
   │
   ▼
Phase 3 (Android Live Retrofit + JWT Auth + Capabilities)
   │
   ├──────────────────────────┐
   ▼                          ▼
Phase 4 (Offline Drafts   Phase 8 (SMS/WhatsApp Outbox
  & WorkManager Sync)        & Celery Delivery Workers)
   │                          │
   ├──────────────┬───────────┼──────────────┐
   ▼              ▼           ▼              ▼
Phase 5        Phase 6     Phase 7        Phase 9
(Carpet Care,  (Car Wash   (Finance,      (React PWA &
 Storage & S3)  Complete)   Daraja M-Pesa) Hardened OTP)
   │              │           │              │
   └──────────────┴─────┬─────┴──────────────┘
                        ▼
             Phase 10 (Reports, Staff Admin, Audit)
                        │
                        ▼
             Phase 11 (Security, Tests, Compliance)
                        │
                        ▼
             Phase 12 (Deploy, Backups, Docs, Go-Live)
```

---

## 6. Immediate Recommended Next Step

Upon approving this plan, confirm the **target architecture posture** (stand up the separate **FastAPI + MySQL 8.x** backend vs. refining the **Android-only** client first) and review the **10 open business policy decisions** above. Execution will begin cleanly with **Phase 1** without discarding working OpsGrid POS code.
