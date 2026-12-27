# Database design v1.1

Supersedes v1.0 where they differ. Columns and constraints: `DATA_DICTIONARY.md`.

## Changes from v1.0

| Area | Change |
|---|---|
| Storage | Unique non-null `scope_key` per snapshot; one accrual per snapshot and date; no mixed scopes per order; billing recorded in `storage_accrual_invoicings` |
| Numbering / modules | `document_sequences.period_key` and `feature_code` are NOT NULL (`receipt_sequences` renamed) |
| Money corrections | Signed allocation ledger, `adjustment_notes`, refunds linked to reversals, payment status history |
| M-Pesa | `mpesa_callbacks` and `mpesa_callback_processing`; payload removed from `mpesa_transactions` |
| Car wash | Business hours, exceptions, bays, slot claims, booking history |
| Carpet services | `carpet_item_services`; `service_id` on quotation and invoice lines |
| Logistics | `collection_items`, `carpet_releases` (void, never delete) |
| Discounts | Gross, discount, reason, tax and total on each line |
| Vehicles | `vehicle_ownerships`; no owner column on `vehicles` |
| Invoices | `invoice_sources` replaces the two source columns |
| Naming | Quotation business revision is `revision_no`; `version_no` means optimistic locking only |

## Relationships

```
customers ─┬─ carpet_orders ─ carpet_items ─┬─ measurements / conditions / services
           │        │                       └─ delivery_items ─ carpet_releases
           │        ├─ collections ─ collection_items
           │        ├─ quotations ─ quotation_lines
           │        └─ storage_policy_snapshots ─ accruals ─ invoicings ─ invoice_lines
           ├─ vehicle_ownerships ─ vehicles
           └─ bookings ─ service_jobs ─ lines / assignments / history
wash_bays ─ bay_slot_claims ─ (booking | job)
invoices ─┬─ invoice_sources ─ (order | job)
          ├─ invoice_lines
          ├─ adjustment_notes ─ lines
          └─ payment_allocations ─ payments ─ refunds / mpesa_transactions
```

## Financial rules

- balance = total + issued debit notes - issued credit notes - net allocations
- unallocated = payment - net allocations - refunds not rejected or failed
- Refunds are **not** subtracted again from invoice balances: refunding allocated
  money creates reversal entries, which already raise the balance. This corrects
  section 7 of v1.0.
- Paid / partly paid / refunded are derived, not stored on the invoice.
- `tax_rate` is a fraction (0.16 = 16%). Amounts round half-up to 2 places.

## Where rules are enforced

| Database | Services |
|---|---|
| FKs, uniqueness, CHECKs | Over-allocation, over-refund, balance limits |
| Append-only tables and issued-document immutability (triggers) | Workflow prerequisites, release gate |
| One active release, owner, primary phone, slot claim | Opening hours, bay overlap |

Direct SQL bypasses service rules, so only the application should write.
Triggers do not stop TRUNCATE or DDL; `pos_app` has neither privilege.

## Concurrency

READ COMMITTED with row locks. Lock order: payment → invoice; carpet order → item.
Callers should retry the whole transaction on MySQL error 1213 (deadlock) or 1205.
Document numbers roll back with their transaction.

## Audit

Services write `audit_events` for invoice and note issue, reversals, refunds,
releases and ownership transfers. The API layer must audit user, role, settings,
price and customer changes and set request ID and IP where needed.
