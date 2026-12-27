# Decisions for review

## Must be configured (services refuse to guess)

| Setting / data | Meaning |
|---|---|
| `storage_policies` rows | Scope (ITEM/ORDER), daily fee, grace days, timezone |
| `storage.clock_event` | READY or NOTIFIED (v1.0 recommends NOTIFIED) |
| `storage.count_event_day` | Is the event day grace day 1? (v1.0 recommends false) |
| `storage.charge_release_day` | Charge the collection day? If false, days accrue after they end |
| `storage.order_clock_anchor` | ORDER scope: FIRST_ITEM or LAST_ITEM |
| `booking.slot_minutes` | Slot size; change only when no future claims exist |
| `billing.allow_combined_invoices` | Carpet and car wash on one invoice |
| `carpet.rounding_rule_code` | Label of the area rounding rule |
| Prices | `service_prices` |

## Stored but not yet acted on

`billing.tax_inclusive`, `carpet.require_quotation_approval`, retention periods and
`numbering.reset_policy` need application code once decided. So does applying the
rounding rule when pricing a quotation.

## Choices made in this build: please confirm

1. Release is blocked unless the **whole order** is invoiced and settled, even for a
   partial release. Override needs `order.release_override` and a reason.
2. Services do not check that the order's invoices cover every ordered service.
3. Only OWNER receives permissions in the seed.
4. Bays are interchangeable capacity; no service-specific bay restrictions.
5. Opening hours cannot cross midnight.
6. `payments.customer_id` stays required, so walk-ins need a customer record.
7. Unmatched M-Pesa money stays in `mpesa_transactions` until matched to a customer.
8. Voiding a mistaken release lets storage days, including the gap, accrue again.
   Waive with a credit note or discount.

## Known limits

- Overlapping `service_prices` periods and business-hour windows are not blocked.
- Item status names are not a fixed list; services use CANCELLED, CLEANING and READY.
- Issuing quotations, quality checks, and order or booking creation are data-model
  only here; their workflows belong in the API layer.
- Public references are sequential. Never treat them as credentials; use
  `public_verification_tokens`.
