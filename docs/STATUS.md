# Completion status

Nothing has been run. Only a static syntax and local-import check was done.

## Written
Sessions, roles and permissions; configuration, catalogue and entitlements; customers
and private files; pickup and dispatch; carpet orders, evidence, quotes, workflow and
quality; invoices, ledger, refunds and receipt data; storage; collection, delivery and
release; vehicles, bookings and jobs; SMS outbox and delivery reports; M-Pesa STK, C2B
capture and reconciliation; public pickup, booking and tracking; reports, CSV, audit.

## Changes to database-layer services (no schema or migration change)
- `releases.py`: configurable payment rule; RELEASED status history.
- `storage.py`: FIRST_ITEM anchor now considers only items that reached the clock event.
- `workflow.py`: audited waiver of photo evidence.

## Limits of the approved schema (decide before adding migrations)
- No receipts table: `payment_ref` is the receipt number; no PDF is generated.
- No vehicle-type pricing: create one service per vehicle type.
- No item-level payment allocation: see `ITEM_COVERAGE`.
- No add-on approval or delivery-OTP columns: kept in the audit log and token table.
- Walk-ins need a customer record.

## Other limits
- No frontend specification was supplied. Endpoint names follow section 6 of the backend
  specification where given; response shapes must be checked against the frontend.
- A carpet cannot return to re-cleaning once its storage snapshot exists.
- Voiding a release lets gap days accrue; waive with a credit note.
- No self-service staff password reset: an administrator sets a temporary password.
- WhatsApp is not implemented (optional in the specification). SMS templates are English.
- C2B money is never auto-matched, and C2B URL registration with Safaricom is manual.
- Retention settings are stored but no deletion job exists.
- Public online booking records vehicle registration under the first owner account.
- Some list and report queries compute balances row by row; review at higher volume.
- No automated tests were written.

## Verify manually
- Install, migrate from empty, seed, bootstrap, start API, worker and beat.
- The database checklist in `BUILD.md`.
- Release under both payment rules, including partial payment and storage days.
- Storage dates around local midnight; failed, retried and delivered SMS.
- Daraja sandbox: success, cancel, timeout, repeated and early callbacks.
- Africa's Talking endpoint, sender ID and delivery-report fields against current docs.
- Permissions for every non-owner role after you map them.
