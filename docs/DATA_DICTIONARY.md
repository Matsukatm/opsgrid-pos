# Data dictionary

Generated from the same definition as the models and migrations. `?` marks a nullable column.

## foundation

### users

Staff and administrator accounts.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| full_name | s150 |  |
| username | s80 | unique |
| email? | s254 | unique |
| phone? | s20 |  |
| password_hash | s255 |  |
| is_active | bool | default 1 |
| must_change_password | bool | default 1 |
| last_login_at? | dt |  |
| created_at | created |  |
| updated_at | updated |  |

### roles

Named roles.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| role_code | s50 | unique |
| role_name | s100 |  |
| description? | s255 |  |
| is_system_role | bool | default 0 |
| created_at | created |  |

### permissions

Atomic permissions.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| permission_code | s80 | unique |
| description | s255 |  |

### user_roles

Role assignments.

| Column | Type | Key / default |
|---|---|---|
| user_id | big | PK, FK users.id |
| role_id | big | PK, FK roles.id |
| assigned_by | big | FK users.id |
| assigned_at | created |  |

### role_permissions

Permissions granted to roles.

| Column | Type | Key / default |
|---|---|---|
| role_id | big | PK, FK roles.id |
| permission_id | big | PK, FK permissions.id |

### refresh_sessions

Revocable refresh sessions.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| user_id | big | FK users.id |
| token_hash | sha | unique |
| expires_at | dt |  |
| revoked_at? | dt |  |
| device_label? | s100 |  |
| ip_address? | s45 |  |
| created_at | created |  |

### file_assets

Private object-storage metadata (no file bytes).

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| storage_provider | s40 |  |
| bucket_name | s100 |  |
| object_key | s512 | unique |
| original_filename | s255 |  |
| mime_type | s100 |  |
| size_bytes | big |  |
| checksum_sha256 | sha |  |
| uploaded_by | big | FK users.id |
| uploaded_at | created |  |
| retention_state | s30 | default 'ACTIVE' |

- Check `size`: `size_bytes >= 0`

### business_profile

Single row describing the installed business.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| singleton_key | int | unique, default 1 |
| business_name | s150 |  |
| legal_name? | s200 |  |
| phone | s20 |  |
| email? | s254 |  |
| address_text? | text |  |
| logo_asset_id? | big | FK file_assets.id |
| currency_code | ccy | default 'KES' |
| timezone | s64 | default 'Africa/Nairobi' |
| tax_registration_no? | s50 |  |
| receipt_footer? | text |  |
| created_at | created |  |
| updated_at | updated |  |

- Check `singleton`: `singleton_key = 1`

### module_entitlements

Enabled modules and features. feature_code '' means the module itself.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| module_code | s50 |  |
| feature_code | s80 | default '' |
| is_enabled | bool | default 0 |
| package_code? | s50 |  |
| activated_at? | dt |  |
| expires_at? | dt |  |
| settings_json? | json |  |

- Unique: (module_code, feature_code)

### business_settings

Typed settings. JSON null means not yet decided.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| setting_key | s120 | unique |
| setting_value | json |  |
| value_type | s20 |  |
| is_public | bool | default 0 |
| updated_by? | big | FK users.id |
| updated_at | updated |  |

### document_sequences

Gap-controlled document counters (replaces receipt_sequences).

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| document_type | s40 |  |
| period_key | s16 | default 'NEVER' |
| prefix | s16 |  |
| current_value | big | default 0 |

- Unique: (document_type, period_key)

- Check `value`: `current_value >= 0`

### audit_events

Append-only record of sensitive actions.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| actor_user_id? | big | FK users.id |
| action_code | s80 |  |
| entity_type | s80 |  |
| entity_id | big |  |
| before_json? | json |  |
| after_json? | json |  |
| reason? | s500 |  |
| request_id? | s64 |  |
| ip_address? | s45 |  |
| occurred_at | created |  |

## customers

### customers

Customer profile shared by modules.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| customer_ref | s40 | unique |
| full_name | s150 |  |
| email? | s254 |  |
| notes? | text |  |
| is_active | bool | default 1 |
| created_at | created |  |
| updated_at | updated |  |

### customer_phones

Customer phone numbers.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| customer_id | big | FK customers.id |
| phone_e164 | s20 |  |
| label? | s40 |  |
| is_primary | bool | default 0 |
| verified_at? | dt |  |
| primary_key_guard | generated | `CASE WHEN is_primary = 1 THEN customer_id END` |

- Unique: (customer_id, phone_e164)

### customer_addresses

Pickup and delivery addresses.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| customer_id | big | FK customers.id |
| label? | s40 |  |
| address_text | text |  |
| landmark? | s255 |  |
| latitude? | coord |  |
| longitude? | coord |  |
| is_default | bool | default 0 |
| created_at | created |  |

### customer_contact_preferences

Consent and opt-out.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| customer_id | big | FK customers.id |
| channel_code | s20 |  |
| operational_allowed | bool | default 1 |
| marketing_allowed | bool | default 0 |
| updated_at | updated |  |

- Unique: (customer_id, channel_code)

### public_verification_tokens

Hashed short-lived verification tokens.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| subject_type | s40 |  |
| subject_id | big |  |
| phone_e164 | s20 |  |
| token_hash | sha |  |
| purpose | s40 |  |
| expires_at | dt |  |
| consumed_at? | dt |  |
| attempt_count | int | default 0 |
| created_at | created |  |

- Check `attempts`: `attempt_count >= 0`

## catalogue

### service_categories

Service groups.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| category_code | s50 | unique |
| name | s120 |  |
| module_code | s50 |  |
| is_active | bool | default 1 |

### services

Service catalogue.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| service_category_id? | big | FK service_categories.id |
| service_code | s50 | unique |
| module_code | s50 |  |
| name | s150 |  |
| description? | text |  |
| pricing_model | s30 |  |
| default_duration_minutes? | int |  |
| is_active | bool | default 1 |

- Check `duration`: `default_duration_minutes IS NULL OR default_duration_minutes > 0`

### service_prices

Effective-dated prices.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| service_id | big | FK services.id |
| amount? | money |  |
| rate_per_sqm? | money |  |
| currency_code | ccy |  |
| effective_from | dt |  |
| effective_to? | dt |  |
| tax_rate? | rate |  |
| is_public | bool | default 0 |
| created_at | created |  |

- Check `has_price`: `amount IS NOT NULL OR rate_per_sqm IS NOT NULL`

- Check `nonneg`: `COALESCE(amount,0) >= 0 AND COALESCE(rate_per_sqm,0) >= 0`

- Check `period`: `effective_to IS NULL OR effective_to > effective_from`

## pickup

### pickup_requests

Collection requests.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| request_ref | s40 | unique |
| customer_id? | big | FK customers.id |
| customer_name_snapshot | s150 |  |
| phone_snapshot | s20 |  |
| pickup_address_text | text |  |
| preferred_date | date |  |
| estimated_item_count? | int |  |
| instructions? | text |  |
| status | s30 |  |
| availability_confirmed_at? | dt |  |
| confirmed_by? | big | FK users.id |
| confirmation_channel? | s20 |  |
| created_at | created |  |

### pickup_request_events

Append-only request history.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| pickup_request_id | big | FK pickup_requests.id |
| event_type | s40 |  |
| event_at | created |  |
| actor_user_id? | big | FK users.id |
| customer_confirmation_ref? | s100 |  |
| notes? | text |  |

### pickup_dispatches

Collection dispatch.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| dispatch_ref | s40 | unique |
| pickup_request_id | big | FK pickup_requests.id |
| assigned_user_id? | big | FK users.id |
| scheduled_start? | dt |  |
| scheduled_end? | dt |  |
| dispatch_status | s30 |  |
| dispatched_at? | dt |  |
| completed_at? | dt |  |
| failure_reason? | s500 |  |
| created_by | big | FK users.id |

## carpet

### carpet_orders

Order containing carpet items.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| order_ref | s40 | unique |
| customer_id | big | FK customers.id |
| source_code | s30 |  |
| pickup_request_id? | big | FK pickup_requests.id |
| fulfillment_method | s30 |  |
| order_status | s30 |  |
| received_at? | dt |  |
| notes? | text |  |
| created_by | big | FK users.id |
| version_no | version |  |
| created_at | created |  |
| updated_at | updated |  |

### carpet_items

Individually tracked carpet.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| item_ref | s40 | unique |
| carpet_order_id | big | FK carpet_orders.id |
| description? | s500 |  |
| item_status | s30 |  |
| measured_at? | dt |  |
| ready_at? | dt |  |
| ready_notified_at? | dt |  |
| released_at? | dt |  |
| assigned_user_id? | big | FK users.id |
| version_no | version |  |
| created_at | created |  |
| updated_at | updated |  |

- Unique: (id, carpet_order_id)

### carpet_item_services

Services ordered for a carpet item.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| carpet_item_id | big | FK carpet_items.id |
| service_id | big | FK services.id |
| service_name_snapshot | s150 |  |
| status | s20 | default 'ACTIVE' |
| added_by | big | FK users.id |
| added_at | created |  |

- Unique: (carpet_item_id, service_id)

- Check `status`: `status IN ('ACTIVE','CANCELLED')`

### carpet_measurements

Immutable measurement revisions.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| carpet_item_id | big | FK carpet_items.id |
| revision_no | int |  |
| length_m | dim |  |
| width_m | dim |  |
| area_sqm | area |  |
| rounding_rule_code | s40 |  |
| measured_by | big | FK users.id |
| measured_at | created |  |
| correction_reason? | s500 |  |

- Unique: (carpet_item_id, revision_no)

- Check `positive`: `length_m > 0 AND width_m > 0 AND area_sqm > 0`

- Check `revision`: `revision_no = 1 OR correction_reason IS NOT NULL`

### condition_records

Condition assessments.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| carpet_item_id | big | FK carpet_items.id |
| record_type | s30 |  |
| notes? | text |  |
| recorded_by | big | FK users.id |
| recorded_at | created |  |
| is_required_for_cleaning | bool | default 0 |

### condition_record_files

Evidence files.

| Column | Type | Key / default |
|---|---|---|
| condition_record_id | big | PK, FK condition_records.id |
| file_asset_id | big | PK, FK file_assets.id |
| sort_order | int | default 0 |

### carpet_status_history

Append-only item workflow.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| carpet_item_id | big | FK carpet_items.id |
| from_status? | s30 |  |
| to_status | s30 |  |
| changed_by | big | FK users.id |
| reason? | s500 |  |
| changed_at | created |  |

## logistics

### collections

Physical receipt of carpets.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| carpet_order_id | big | FK carpet_orders.id |
| dispatch_id? | big | FK pickup_dispatches.id |
| collected_by | big | FK users.id |
| collected_at | dt |  |
| collection_notes? | text |  |

- Unique: (id, carpet_order_id)

### collection_items

Carpets received in a collection; each carpet once.

| Column | Type | Key / default |
|---|---|---|
| collection_id | big | PK |
| carpet_item_id | big | PK |
| carpet_order_id | big |  |

- Unique: (carpet_item_id)

- FK (collection_id, carpet_order_id) → collections(id, carpet_order_id)

- FK (carpet_item_id, carpet_order_id) → carpet_items(id, carpet_order_id)

### deliveries

Delivery or customer collection.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| delivery_ref | s40 | unique |
| carpet_order_id | big | FK carpet_orders.id |
| fulfillment_method | s30 |  |
| assigned_user_id? | big | FK users.id |
| recipient_name? | s150 |  |
| recipient_phone? | s20 |  |
| destination_snapshot? | text |  |
| dispatched_at? | dt |  |
| completed_at? | dt |  |
| delivery_status | s30 |  |
| proof_reference? | s255 |  |
| notes? | text |  |

- Unique: (id, carpet_order_id)

### delivery_items

Planned items per delivery attempt.

| Column | Type | Key / default |
|---|---|---|
| delivery_id | big | PK |
| carpet_item_id | big | PK |
| carpet_order_id | big |  |

- FK (delivery_id, carpet_order_id) → deliveries(id, carpet_order_id)

- FK (carpet_item_id, carpet_order_id) → carpet_items(id, carpet_order_id)

### carpet_releases

Actual releases; one active release per carpet.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| delivery_id | big |  |
| carpet_item_id | big |  |
| released_by | big | FK users.id |
| released_at | created |  |
| override_reason? | s500 |  |
| voided_at? | dt |  |
| voided_by? | big | FK users.id |
| void_reason? | s500 |  |
| active_item_id | generated | `CASE WHEN voided_at IS NULL THEN carpet_item_id END` |

- FK (delivery_id, carpet_item_id) → delivery_items(delivery_id, carpet_item_id)

- Check `void`: `(voided_at IS NULL) = (void_reason IS NULL)`

## carwash

### vehicles

Vehicle identity; owners are in vehicle_ownerships.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| registration_no | s20 |  |
| registration_normalized | s20 | unique |
| vehicle_type | s40 |  |
| make? | s60 |  |
| model? | s60 |  |
| color? | s40 |  |
| notes? | text |  |
| created_at | created |  |
| updated_at | updated |  |

### vehicle_ownerships

Ownership history.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| vehicle_id | big | FK vehicles.id |
| customer_id | big | FK customers.id |
| started_at | dt |  |
| ended_at? | dt |  |
| recorded_by | big | FK users.id |
| change_reason? | s500 |  |
| current_vehicle_id | generated | `CASE WHEN ended_at IS NULL THEN vehicle_id END` |

- Check `period`: `ended_at IS NULL OR ended_at >= started_at`

### business_hours

Weekly local hours (ISO day 1=Monday).

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| day_of_week | int |  |
| opens_at | time |  |
| closes_at | time |  |
| effective_from | date |  |
| effective_to? | date |  |

- Unique: (day_of_week, effective_from, opens_at)

- Check `day`: `day_of_week BETWEEN 1 AND 7`

- Check `hours`: `closes_at > opens_at`

- Check `period`: `effective_to IS NULL OR effective_to >= effective_from`

### business_hour_exceptions

Closures and special hours.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| exception_date | date | unique |
| is_closed | bool | default 0 |
| opens_at? | time |  |
| closes_at? | time |  |
| reason? | s255 |  |

- Check `hours`: `is_closed = 1 OR (opens_at IS NOT NULL AND closes_at IS NOT NULL AND closes_at > opens_at)`

### wash_bays

Physical wash bays.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| bay_code | s30 | unique |
| name | s100 |  |
| is_active | bool | default 1 |

### car_wash_bookings

Bookings.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| booking_ref | s40 | unique |
| customer_id | big | FK customers.id |
| vehicle_id | big | FK vehicles.id |
| preferred_start | dt |  |
| preferred_end | dt |  |
| status | s30 |  |
| source_code | s30 |  |
| customer_instructions? | text |  |
| approved_by? | big | FK users.id |
| approved_at? | dt |  |
| version_no | version |  |
| created_at | created |  |

- Check `period`: `preferred_end > preferred_start`

### booking_status_history

Append-only booking history.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| booking_id | big | FK car_wash_bookings.id |
| from_status? | s30 |  |
| to_status | s30 |  |
| changed_by? | big | FK users.id |
| notes? | s500 |  |
| changed_at | created |  |

### booking_services

Requested services with snapshots.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| booking_id | big | FK car_wash_bookings.id |
| service_id | big | FK services.id |
| service_name_snapshot | s150 |  |
| quantity | qty2 |  |
| unit_price_snapshot | money |  |
| duration_minutes_snapshot | int |  |
| line_total | money |  |

- Check `values`: `quantity > 0 AND unit_price_snapshot >= 0 AND duration_minutes_snapshot > 0 AND line_total >= 0`

### service_jobs

Car-wash job (booking or walk-in).

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| job_ref | s40 | unique |
| booking_id? | big | unique, FK car_wash_bookings.id |
| customer_id | big | FK customers.id |
| vehicle_id | big | FK vehicles.id |
| job_status | s30 |  |
| checked_in_at | dt |  |
| started_at? | dt |  |
| completed_at? | dt |  |
| handed_over_at? | dt |  |
| created_by | big | FK users.id |
| version_no | version |  |

### bay_slot_claims

One row per bay per booked time slot.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| bay_id | big | FK wash_bays.id |
| slot_start | dt |  |
| slot_end | dt |  |
| booking_id? | big | FK car_wash_bookings.id |
| service_job_id? | big | FK service_jobs.id |
| claimed_at | created |  |
| released_at? | dt |  |
| active_flag | generated | `CASE WHEN released_at IS NULL THEN 1 END` |

- Check `period`: `slot_end > slot_start`

- Check `subject`: `(booking_id IS NULL) <> (service_job_id IS NULL)`

### service_job_lines

Services performed.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| service_job_id | big | FK service_jobs.id |
| service_id? | big | FK services.id |
| description_snapshot | s255 |  |
| quantity | qty2 |  |
| unit_price_snapshot | money |  |
| line_total | money |  |
| added_at | created |  |

- Check `values`: `quantity > 0 AND unit_price_snapshot >= 0 AND line_total >= 0`

### job_assignments

Staff assignments.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| service_job_id | big | FK service_jobs.id |
| user_id | big | FK users.id |
| assignment_role | s30 |  |
| assigned_at | created |  |
| ended_at? | dt |  |

### job_stage_history

Append-only job progress.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| service_job_id | big | FK service_jobs.id |
| from_status? | s30 |  |
| to_status | s30 |  |
| changed_by | big | FK users.id |
| notes? | s500 |  |
| changed_at | created |  |

### quality_checks

Inspection of one carpet or one job.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| carpet_item_id? | big | FK carpet_items.id |
| service_job_id? | big | FK service_jobs.id |
| result | s30 |  |
| notes? | text |  |
| inspected_by | big | FK users.id |
| inspected_at | created |  |

- Check `subject`: `(carpet_item_id IS NULL) <> (service_job_id IS NULL)`

## finance

### quotations

Quotation header.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| quotation_ref | s40 | unique |
| carpet_order_id | big | FK carpet_orders.id |
| revision_no | int |  |
| currency_code | ccy |  |
| tax_inclusive | bool |  |
| subtotal | money |  |
| discount_total | money | default 0 |
| tax_total | money | default 0 |
| total | money |  |
| status | s20 | default 'DRAFT' |
| issued_at? | dt |  |
| expires_at? | dt |  |
| approved_at? | dt |  |
| approved_by_customer_at? | dt |  |
| created_by | big | FK users.id |

- Unique: (carpet_order_id, revision_no)

- Check `amounts`: `subtotal >= 0 AND discount_total >= 0 AND discount_total <= subtotal AND tax_total >= 0 AND total >= 0`

- Check `total`: `total = subtotal - discount_total + CASE WHEN tax_inclusive = 1 THEN 0 ELSE tax_total END`

### quotation_lines

Quoted lines.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| quotation_id | big | FK quotations.id |
| carpet_item_id? | big | FK carpet_items.id |
| service_id? | big | FK services.id |
| description_snapshot | s255 |  |
| area_sqm_snapshot? | area |  |
| rate_per_sqm_snapshot? | money |  |
| quantity | qty |  |
| unit_code | s20 |  |
| unit_price | money |  |
| tax_inclusive | bool |  |
| gross_amount | money |  |
| discount_amount | money | default 0 |
| discount_reason? | s255 |  |
| tax_rate | rate |  |
| tax_amount | money |  |
| line_total | money |  |

- Check `amounts`: `quantity > 0 AND unit_price >= 0 AND gross_amount >= 0 AND discount_amount >= 0 AND discount_amount <= gross_amount AND tax_rate >= 0 AND tax_amount >= 0`

- Check `total`: `line_total = gross_amount - discount_amount + CASE WHEN tax_inclusive = 1 THEN 0 ELSE tax_amount END`

### invoices

Invoice header; frozen once issued.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| invoice_ref | s40 | unique |
| customer_id | big | FK customers.id |
| currency_code | ccy |  |
| tax_inclusive | bool |  |
| subtotal | money |  |
| discount_total | money | default 0 |
| tax_total | money | default 0 |
| total | money |  |
| status | s20 | default 'DRAFT' |
| issued_at? | dt |  |
| due_at? | dt |  |
| created_by | big | FK users.id |
| version_no | version |  |
| created_at | created |  |

- Check `amounts`: `subtotal >= 0 AND discount_total >= 0 AND discount_total <= subtotal AND tax_total >= 0 AND total >= 0`

- Check `total`: `total = subtotal - discount_total + CASE WHEN tax_inclusive = 1 THEN 0 ELSE tax_total END`

- Check `status`: `status IN ('DRAFT','ISSUED')`

- Check `issued`: `(status = 'DRAFT') = (issued_at IS NULL)`

### invoice_sources

Orders/jobs billed by an invoice (combined billing is a setting).

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| invoice_id | big | FK invoices.id |
| carpet_order_id? | big | FK carpet_orders.id |
| service_job_id? | big | FK service_jobs.id |

- Unique: (invoice_id, carpet_order_id)

- Unique: (invoice_id, service_job_id)

- Check `subject`: `(carpet_order_id IS NULL) <> (service_job_id IS NULL)`

### invoice_lines

Charge lines.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| invoice_id | big | FK invoices.id |
| line_type | s30 |  |
| service_id? | big | FK services.id |
| carpet_item_id? | big | FK carpet_items.id |
| service_job_line_id? | big | FK service_job_lines.id |
| description_snapshot | s255 |  |
| quantity | qty |  |
| unit_code | s20 |  |
| unit_price | money |  |
| tax_inclusive | bool |  |
| gross_amount | money |  |
| discount_amount | money | default 0 |
| discount_reason? | s255 |  |
| tax_rate | rate |  |
| tax_amount | money |  |
| line_total | money |  |

- Check `amounts`: `quantity > 0 AND unit_price >= 0 AND gross_amount >= 0 AND discount_amount >= 0 AND discount_amount <= gross_amount AND tax_rate >= 0 AND tax_amount >= 0`

- Check `total`: `line_total = gross_amount - discount_amount + CASE WHEN tax_inclusive = 1 THEN 0 ELSE tax_amount END`

### adjustment_notes

Credit and debit notes against issued invoices.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| note_ref | s40 | unique |
| note_type | s10 |  |
| invoice_id | big | FK invoices.id |
| reason | s500 |  |
| total | money |  |
| status | s20 | default 'DRAFT' |
| issued_at? | dt |  |
| created_by | big | FK users.id |
| approved_by? | big | FK users.id |
| created_at | created |  |

- Check `type`: `note_type IN ('CREDIT','DEBIT')`

- Check `total`: `total > 0`

- Check `status`: `status IN ('DRAFT','ISSUED')`

- Check `issued`: `(status = 'DRAFT') = (issued_at IS NULL)`

### adjustment_note_lines

Note lines.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| adjustment_note_id | big | FK adjustment_notes.id |
| invoice_line_id? | big | FK invoice_lines.id |
| description_snapshot | s255 |  |
| amount | money |  |
| tax_amount | money | default 0 |

- Check `amounts`: `amount > 0 AND tax_amount >= 0 AND tax_amount <= amount`

### payments

Incoming money.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| payment_ref | s40 | unique |
| customer_id | big | FK customers.id |
| payment_method | s30 |  |
| amount | money |  |
| currency_code | ccy |  |
| payment_status | s20 | default 'PENDING' |
| provider_reference? | s100 |  |
| phone_snapshot? | s20 |  |
| received_at? | dt |  |
| recorded_by? | big | FK users.id |
| idempotency_key? | s100 | unique |
| notes? | text |  |
| version_no | version |  |
| created_at | created |  |

- Unique: (payment_method, provider_reference)

- Check `amount`: `amount > 0`

- Check `status`: `payment_status IN ('PENDING','CONFIRMED','FAILED')`

### payment_status_history

Append-only provider status history.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| payment_id | big | FK payments.id |
| from_status? | s20 |  |
| to_status | s20 |  |
| changed_by? | big | FK users.id |
| reason? | s500 |  |
| changed_at | created |  |

### refunds

Refunds, chargebacks and provider reversals.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| refund_ref | s40 | unique |
| payment_id | big | FK payments.id |
| refund_type | s30 |  |
| amount | money |  |
| reason | s500 |  |
| status | s20 | default 'REQUESTED' |
| provider_reference? | s100 | unique |
| idempotency_key | s100 | unique |
| requested_by | big | FK users.id |
| approved_by? | big | FK users.id |
| processed_at? | dt |  |
| created_at | created |  |

- Check `amount`: `amount > 0`

- Check `type`: `refund_type IN ('REFUND','CHARGEBACK','PROVIDER_REVERSAL')`

- Check `status`: `status IN ('REQUESTED','APPROVED','COMPLETED','REJECTED','FAILED')`

### payment_allocations

Signed append-only allocation ledger.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| payment_id | big | FK payments.id |
| invoice_id | big | FK invoices.id |
| entry_type | s10 |  |
| amount | money |  |
| reverses_allocation_id? | big | FK payment_allocations.id |
| refund_id? | big | FK refunds.id |
| reason? | s500 |  |
| idempotency_key | s100 | unique |
| allocated_by? | big | FK users.id |
| allocated_at | created |  |

- Check `entry`: `(entry_type = 'ALLOCATE' AND amount > 0 AND reverses_allocation_id IS NULL AND refund_id IS NULL) OR (entry_type = 'REVERSAL' AND amount < 0 AND reverses_allocation_id IS NOT NULL AND reason IS NOT NULL)`

### mpesa_transactions

Current reconciliation state of an M-Pesa transaction.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| payment_id? | big | unique, FK payments.id |
| transaction_type | s20 |  |
| merchant_request_id? | s100 |  |
| checkout_request_id? | s100 | unique |
| mpesa_receipt_no? | s30 | unique |
| account_reference? | s100 |  |
| phone_e164 | s64 |  |
| amount | money |  |
| result_code? | int |  |
| result_description? | s500 |  |
| reconciliation_status | s30 | default 'UNMATCHED' |
| created_at | created |  |
| updated_at | updated |  |

- Check `amount`: `amount > 0`

### mpesa_callbacks

Append-only raw callback log.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| callback_type | s40 |  |
| event_key | sha | unique |
| payload_sha256 | sha |  |
| payload_json | json |  |
| source_ip? | s45 |  |
| received_at | created |  |

### mpesa_callback_processing

Append-only processing attempts.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| callback_id | big | FK mpesa_callbacks.id |
| attempt_no | int |  |
| mpesa_transaction_id? | big | FK mpesa_transactions.id |
| outcome | s30 |  |
| error_message? | s500 |  |
| processed_at | created |  |

- Unique: (callback_id, attempt_no)

## storage

### storage_policies

Configurable storage-fee policy.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| policy_name | s100 |  |
| grace_calendar_days | int |  |
| daily_fee | money |  |
| charge_scope | s10 |  |
| timezone_name | s64 |  |
| effective_from | date |  |
| effective_to? | date |  |
| is_active | bool | default 0 |

- Check `values`: `grace_calendar_days >= 0 AND daily_fee >= 0`

- Check `scope`: `charge_scope IN ('ITEM','ORDER')`

### storage_policy_snapshots

Immutable policy applied to one item or order.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| storage_policy_id | big | FK storage_policies.id |
| carpet_order_id | big | FK carpet_orders.id |
| carpet_item_id? | big |  |
| grace_days_snapshot | int |  |
| daily_fee_snapshot | money |  |
| charge_scope_snapshot | s10 |  |
| timezone_snapshot | s64 |  |
| clock_started_at | dt |  |
| grace_end_local_date | date |  |
| accrual_start_local_date | date |  |
| created_at | created |  |
| scope_key | generated | `CASE WHEN charge_scope_snapshot = 'ITEM' THEN CONCAT('ITEM-', carpet_item_id) ELSE CONCAT('ORDER-', carpet_order_id) END` |

- Unique: (scope_key)

- FK (carpet_item_id, carpet_order_id) → carpet_items(id, carpet_order_id)

- Check `scope`: `(charge_scope_snapshot = 'ITEM' AND carpet_item_id IS NOT NULL) OR (charge_scope_snapshot = 'ORDER' AND carpet_item_id IS NULL)`

- Check `dates`: `accrual_start_local_date > grace_end_local_date`

### storage_accruals

One charge per snapshot per day.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| policy_snapshot_id | big | FK storage_policy_snapshots.id |
| billing_date | date |  |
| amount | money |  |
| created_at | created |  |

- Unique: (policy_snapshot_id, billing_date)

- Check `amount`: `amount >= 0`

### storage_accrual_invoicings

Records that an accrual was billed, once.

| Column | Type | Key / default |
|---|---|---|
| accrual_id | big | PK, FK storage_accruals.id |
| invoice_line_id | big | FK invoice_lines.id |
| created_at | created |  |

## messaging

### notification_templates

Message templates.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| template_code | s80 |  |
| channel_code | s20 |  |
| language_code | s10 |  |
| subject? | s200 |  |
| body_template | text |  |
| is_active | bool | default 1 |
| updated_at | updated |  |

- Unique: (template_code, channel_code, language_code)

### notification_outbox

Transactional outbox.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| event_key | s150 | unique |
| customer_id? | big | FK customers.id |
| channel_code | s20 |  |
| recipient | s254 |  |
| template_code | s80 |  |
| payload_json | json |  |
| status | s20 | default 'PENDING' |
| available_at | created |  |
| created_at | created |  |

### notification_attempts

Provider attempts.

| Column | Type | Key / default |
|---|---|---|
| id | pk | PK |
| outbox_id | big | FK notification_outbox.id |
| attempt_no | int |  |
| provider_name | s40 |  |
| provider_message_id? | s150 |  |
| status | s20 |  |
| error_code? | s50 |  |
| error_message? | s500 |  |
| attempted_at | created |  |
| delivered_at? | dt |  |

- Unique: (outbox_id, attempt_no)
