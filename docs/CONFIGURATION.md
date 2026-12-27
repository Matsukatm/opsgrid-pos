# Business configuration

Set through `PUT /api/v1/configuration/settings/{key}` with `{"value": ...}`.
`GET /api/v1/configuration/settings` lists every key and whether a decision is still needed.

## Decisions with no default (dependent actions return `configuration_required`)

| Key | Choices | Effect while unset |
|---|---|---|
| `carpet.rounding_rule_code` | EXACT, HALF_UP_2DP, UP_2DP, UP_0_1, UP_0_5, UP_1 | No measurements. EXACT fails at quoting if area needs over 3 decimals |
| `billing.tax_inclusive` | true/false | No quotations or invoices |
| `billing.default_tax_rate` | "0.16" style | Needed for prices with no tax rate |
| `billing.storage_tax_rate` | "0" to below "1" | No storage invoices |
| `carpet.require_quotation_approval` | true/false | No quoting or cleaning |
| `storage.clock_event` | READY, NOTIFIED | No storage clock |
| `storage.count_event_day` | true/false | No storage clock |
| `storage.charge_release_day` | true/false | No accrual |
| `storage.order_clock_anchor` | FIRST_ITEM, LAST_ITEM | Needed for ORDER-scope policies |
| `notification.ready_clock_trigger` | ACCEPTED, DELIVERED | SMS never records the ready time |
| `booking.slot_minutes` | integer | No bookings |

## Defaults (change to suit)

| Key | Default |
|---|---|
| `release.payment_rule` | ORDER_SETTLED (strictest) |
| `release.shared_charge_rule` | SETTLE_BEFORE_ANY |
| `billing.invoice_scope` | ORDER |
| `billing.allow_combined_invoices` | false |
| `payments.enabled_methods` | ["CASH"] |
| `delivery.require_otp` | false |
| `carwash.require_payment_before_handover` | true |
| `booking.hold_on_request` | true |
| `notification.max_attempts` | 5 |
| `notification.storage_reminder_days_before` | [2, 0] |
| `carpet.status_transitions` | built-in table in `app/services/carpet.py` |

## Data to create

Carpet and car-wash services and prices (rate per m² lives in the price), a storage
policy (fee, grace days, ITEM or ORDER scope), business hours, wash bays, role
permissions (only OWNER is mapped).

## Partial release

- `ORDER_SETTLED`: the whole order must be paid before any carpet leaves.
- `ITEM_COVERAGE`: on each invoice, paid money must cover this carpet plus those already
  released. Use `billing.invoice_scope=ITEM` for strict per-carpet payment.
- Either way, an override needs `order.release_override` and a reason, and is audited.

## SMS and the storage clock

- With `storage.clock_event=NOTIFIED`, a failed SMS starts nothing. Staff can retry, or
  record another contact with `POST /notifications/ready-confirmations/{item_id}`.
- The ready time is written once. Retries and resends never move it.
- With `storage.clock_event=READY`, storage time runs whether or not the SMS arrives.
- Connection failures retry with backoff. A timeout after sending becomes UNKNOWN and
  waits for staff, so customers are not messaged twice.
- `DELIVERED` needs the provider delivery-report URL:
  `/api/v1/webhooks/sms/<SMS_WEBHOOK_TOKEN>/delivery`.
