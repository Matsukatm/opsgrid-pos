"""Create immutability and integrity triggers

Revision ID: 0011
Revises: 0010
"""
from alembic import op

revision = '0011'
down_revision = '0010'
branch_labels = None
depends_on = None

TRIGGERS: dict[str, str] = {
    'trg_audit_events_no_update': (
        "CREATE TRIGGER trg_audit_events_no_update BEFORE UPDATE ON audit_events FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'audit_events is append-only'"
    ),
    'trg_audit_events_no_delete': (
        "CREATE TRIGGER trg_audit_events_no_delete BEFORE DELETE ON audit_events FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'audit_events is append-only'"
    ),
    'trg_pickup_request_events_no_update': (
        "CREATE TRIGGER trg_pickup_request_events_no_update BEFORE UPDATE ON pickup_request_events FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'pickup_request_events is append-only'"
    ),
    'trg_pickup_request_events_no_delete': (
        "CREATE TRIGGER trg_pickup_request_events_no_delete BEFORE DELETE ON pickup_request_events FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'pickup_request_events is append-only'"
    ),
    'trg_carpet_measurements_no_update': (
        "CREATE TRIGGER trg_carpet_measurements_no_update BEFORE UPDATE ON carpet_measurements FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'carpet_measurements is append-only'"
    ),
    'trg_carpet_measurements_no_delete': (
        "CREATE TRIGGER trg_carpet_measurements_no_delete BEFORE DELETE ON carpet_measurements FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'carpet_measurements is append-only'"
    ),
    'trg_carpet_status_history_no_update': (
        "CREATE TRIGGER trg_carpet_status_history_no_update BEFORE UPDATE ON carpet_status_history FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'carpet_status_history is append-only'"
    ),
    'trg_carpet_status_history_no_delete': (
        "CREATE TRIGGER trg_carpet_status_history_no_delete BEFORE DELETE ON carpet_status_history FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'carpet_status_history is append-only'"
    ),
    'trg_collection_items_no_update': (
        "CREATE TRIGGER trg_collection_items_no_update BEFORE UPDATE ON collection_items FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'collection_items is append-only'"
    ),
    'trg_collection_items_no_delete': (
        "CREATE TRIGGER trg_collection_items_no_delete BEFORE DELETE ON collection_items FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'collection_items is append-only'"
    ),
    'trg_booking_status_history_no_update': (
        "CREATE TRIGGER trg_booking_status_history_no_update BEFORE UPDATE ON booking_status_history FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'booking_status_history is append-only'"
    ),
    'trg_booking_status_history_no_delete': (
        "CREATE TRIGGER trg_booking_status_history_no_delete BEFORE DELETE ON booking_status_history FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'booking_status_history is append-only'"
    ),
    'trg_job_stage_history_no_update': (
        "CREATE TRIGGER trg_job_stage_history_no_update BEFORE UPDATE ON job_stage_history FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'job_stage_history is append-only'"
    ),
    'trg_job_stage_history_no_delete': (
        "CREATE TRIGGER trg_job_stage_history_no_delete BEFORE DELETE ON job_stage_history FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'job_stage_history is append-only'"
    ),
    'trg_payment_status_history_no_update': (
        "CREATE TRIGGER trg_payment_status_history_no_update BEFORE UPDATE ON payment_status_history FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'payment_status_history is append-only'"
    ),
    'trg_payment_status_history_no_delete': (
        "CREATE TRIGGER trg_payment_status_history_no_delete BEFORE DELETE ON payment_status_history FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'payment_status_history is append-only'"
    ),
    'trg_payment_allocations_no_update': (
        "CREATE TRIGGER trg_payment_allocations_no_update BEFORE UPDATE ON payment_allocations FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'payment_allocations is append-only'"
    ),
    'trg_payment_allocations_no_delete': (
        "CREATE TRIGGER trg_payment_allocations_no_delete BEFORE DELETE ON payment_allocations FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'payment_allocations is append-only'"
    ),
    'trg_mpesa_callbacks_no_update': (
        "CREATE TRIGGER trg_mpesa_callbacks_no_update BEFORE UPDATE ON mpesa_callbacks FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'mpesa_callbacks is append-only'"
    ),
    'trg_mpesa_callbacks_no_delete': (
        "CREATE TRIGGER trg_mpesa_callbacks_no_delete BEFORE DELETE ON mpesa_callbacks FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'mpesa_callbacks is append-only'"
    ),
    'trg_mpesa_callback_processing_no_update': (
        "CREATE TRIGGER trg_mpesa_callback_processing_no_update BEFORE UPDATE ON mpesa_callback_processing FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'mpesa_callback_processing is append-only'"
    ),
    'trg_mpesa_callback_processing_no_delete': (
        "CREATE TRIGGER trg_mpesa_callback_processing_no_delete BEFORE DELETE ON mpesa_callback_processing FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'mpesa_callback_processing is append-only'"
    ),
    'trg_storage_policy_snapshots_no_update': (
        "CREATE TRIGGER trg_storage_policy_snapshots_no_update BEFORE UPDATE ON storage_policy_snapshots FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'storage_policy_snapshots is append-only'"
    ),
    'trg_storage_policy_snapshots_no_delete': (
        "CREATE TRIGGER trg_storage_policy_snapshots_no_delete BEFORE DELETE ON storage_policy_snapshots FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'storage_policy_snapshots is append-only'"
    ),
    'trg_storage_accruals_no_update': (
        "CREATE TRIGGER trg_storage_accruals_no_update BEFORE UPDATE ON storage_accruals FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'storage_accruals is append-only'"
    ),
    'trg_storage_accruals_no_delete': (
        "CREATE TRIGGER trg_storage_accruals_no_delete BEFORE DELETE ON storage_accruals FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'storage_accruals is append-only'"
    ),
    'trg_storage_accrual_invoicings_no_update': (
        "CREATE TRIGGER trg_storage_accrual_invoicings_no_update BEFORE UPDATE ON storage_accrual_invoicings FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'storage_accrual_invoicings is append-only'"
    ),
    'trg_storage_accrual_invoicings_no_delete': (
        "CREATE TRIGGER trg_storage_accrual_invoicings_no_delete BEFORE DELETE ON storage_accrual_invoicings FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'storage_accrual_invoicings is append-only'"
    ),
    'trg_quotation_lines_draft_ins': (
        "CREATE TRIGGER trg_quotation_lines_draft_ins BEFORE INSERT ON quotation_lines FOR EACH ROW IF (SELECT status FROM quotations WHERE id = NEW.quotation_id) <> 'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'parent document is not a draft'; END IF"
    ),
    'trg_quotation_lines_draft_upd': (
        "CREATE TRIGGER trg_quotation_lines_draft_upd BEFORE UPDATE ON quotation_lines FOR EACH ROW IF (SELECT status FROM quotations WHERE id = OLD.quotation_id) <> 'DRAFT' OR (SELECT status FROM quotations WHERE id = NEW.quotation_id) <> 'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'parent document is not a draft'; END IF"
    ),
    'trg_quotation_lines_draft_del': (
        "CREATE TRIGGER trg_quotation_lines_draft_del BEFORE DELETE ON quotation_lines FOR EACH ROW IF (SELECT status FROM quotations WHERE id = OLD.quotation_id) <> 'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'parent document is not a draft'; END IF"
    ),
    'trg_invoice_lines_draft_ins': (
        "CREATE TRIGGER trg_invoice_lines_draft_ins BEFORE INSERT ON invoice_lines FOR EACH ROW IF (SELECT status FROM invoices WHERE id = NEW.invoice_id) <> 'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'parent document is not a draft'; END IF"
    ),
    'trg_invoice_lines_draft_upd': (
        "CREATE TRIGGER trg_invoice_lines_draft_upd BEFORE UPDATE ON invoice_lines FOR EACH ROW IF (SELECT status FROM invoices WHERE id = OLD.invoice_id) <> 'DRAFT' OR (SELECT status FROM invoices WHERE id = NEW.invoice_id) <> 'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'parent document is not a draft'; END IF"
    ),
    'trg_invoice_lines_draft_del': (
        "CREATE TRIGGER trg_invoice_lines_draft_del BEFORE DELETE ON invoice_lines FOR EACH ROW IF (SELECT status FROM invoices WHERE id = OLD.invoice_id) <> 'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'parent document is not a draft'; END IF"
    ),
    'trg_invoice_sources_draft_ins': (
        "CREATE TRIGGER trg_invoice_sources_draft_ins BEFORE INSERT ON invoice_sources FOR EACH ROW IF (SELECT status FROM invoices WHERE id = NEW.invoice_id) <> 'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'parent document is not a draft'; END IF"
    ),
    'trg_invoice_sources_draft_upd': (
        "CREATE TRIGGER trg_invoice_sources_draft_upd BEFORE UPDATE ON invoice_sources FOR EACH ROW IF (SELECT status FROM invoices WHERE id = OLD.invoice_id) <> 'DRAFT' OR (SELECT status FROM invoices WHERE id = NEW.invoice_id) <> 'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'parent document is not a draft'; END IF"
    ),
    'trg_invoice_sources_draft_del': (
        "CREATE TRIGGER trg_invoice_sources_draft_del BEFORE DELETE ON invoice_sources FOR EACH ROW IF (SELECT status FROM invoices WHERE id = OLD.invoice_id) <> 'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'parent document is not a draft'; END IF"
    ),
    'trg_adjustment_note_lines_draft_ins': (
        "CREATE TRIGGER trg_adjustment_note_lines_draft_ins BEFORE INSERT ON adjustment_note_lines FOR EACH ROW IF (SELECT status FROM adjustment_notes WHERE id = NEW.adjustment_note_id) <> 'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'parent document is not a draft'; END IF"
    ),
    'trg_adjustment_note_lines_draft_upd': (
        "CREATE TRIGGER trg_adjustment_note_lines_draft_upd BEFORE UPDATE ON adjustment_note_lines FOR EACH ROW IF (SELECT status FROM adjustment_notes WHERE id = OLD.adjustment_note_id) <> 'DRAFT' OR (SELECT status FROM adjustment_notes WHERE id = NEW.adjustment_note_id) <> 'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'parent document is not a draft'; END IF"
    ),
    'trg_adjustment_note_lines_draft_del': (
        "CREATE TRIGGER trg_adjustment_note_lines_draft_del BEFORE DELETE ON adjustment_note_lines FOR EACH ROW IF (SELECT status FROM adjustment_notes WHERE id = OLD.adjustment_note_id) <> 'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'parent document is not a draft'; END IF"
    ),
    'trg_invoices_frozen': (
        "CREATE TRIGGER trg_invoices_frozen BEFORE UPDATE ON invoices FOR EACH ROW IF OLD.status <> 'DRAFT' AND (NOT (OLD.id <=> NEW.id) OR NOT (OLD.invoice_ref <=> NEW.invoice_ref) OR NOT (OLD.customer_id <=> NEW.customer_id) OR NOT (OLD.currency_code <=> NEW.currency_code) OR NOT (OLD.tax_inclusive <=> NEW.tax_inclusive) OR NOT (OLD.subtotal <=> NEW.subtotal) OR NOT (OLD.discount_total <=> NEW.discount_total) OR NOT (OLD.tax_total <=> NEW.tax_total) OR NOT (OLD.total <=> NEW.total) OR NOT (OLD.status <=> NEW.status) OR NOT (OLD.issued_at <=> NEW.issued_at) OR NOT (OLD.created_by <=> NEW.created_by) OR NOT (OLD.created_at <=> NEW.created_at)) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'issued invoices are immutable'; END IF"
    ),
    'trg_invoices_no_delete': (
        "CREATE TRIGGER trg_invoices_no_delete BEFORE DELETE ON invoices FOR EACH ROW IF OLD.status <> 'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'issued invoices cannot be deleted'; END IF"
    ),
    'trg_adjustment_notes_frozen': (
        "CREATE TRIGGER trg_adjustment_notes_frozen BEFORE UPDATE ON adjustment_notes FOR EACH ROW IF OLD.status <> 'DRAFT' AND (NOT (OLD.id <=> NEW.id) OR NOT (OLD.note_ref <=> NEW.note_ref) OR NOT (OLD.note_type <=> NEW.note_type) OR NOT (OLD.invoice_id <=> NEW.invoice_id) OR NOT (OLD.reason <=> NEW.reason) OR NOT (OLD.total <=> NEW.total) OR NOT (OLD.status <=> NEW.status) OR NOT (OLD.issued_at <=> NEW.issued_at) OR NOT (OLD.created_by <=> NEW.created_by) OR NOT (OLD.approved_by <=> NEW.approved_by) OR NOT (OLD.created_at <=> NEW.created_at)) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'issued adjustment_notes are immutable'; END IF"
    ),
    'trg_adjustment_notes_no_delete': (
        "CREATE TRIGGER trg_adjustment_notes_no_delete BEFORE DELETE ON adjustment_notes FOR EACH ROW IF OLD.status <> 'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'issued adjustment_notes cannot be deleted'; END IF"
    ),
    'trg_quotations_frozen': (
        "CREATE TRIGGER trg_quotations_frozen BEFORE UPDATE ON quotations FOR EACH ROW IF OLD.status <> 'DRAFT' AND (NOT (OLD.id <=> NEW.id) OR NOT (OLD.quotation_ref <=> NEW.quotation_ref) OR NOT (OLD.carpet_order_id <=> NEW.carpet_order_id) OR NOT (OLD.revision_no <=> NEW.revision_no) OR NOT (OLD.currency_code <=> NEW.currency_code) OR NOT (OLD.tax_inclusive <=> NEW.tax_inclusive) OR NOT (OLD.subtotal <=> NEW.subtotal) OR NOT (OLD.discount_total <=> NEW.discount_total) OR NOT (OLD.tax_total <=> NEW.tax_total) OR NOT (OLD.total <=> NEW.total) OR NOT (OLD.issued_at <=> NEW.issued_at) OR NOT (OLD.expires_at <=> NEW.expires_at) OR NOT (OLD.created_by <=> NEW.created_by) OR NEW.status = 'DRAFT') THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'issued quotations are immutable'; END IF"
    ),
    'trg_quotations_no_delete': (
        "CREATE TRIGGER trg_quotations_no_delete BEFORE DELETE ON quotations FOR EACH ROW IF OLD.status <> 'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'issued quotations cannot be deleted'; END IF"
    ),
    'trg_payments_frozen': (
        "CREATE TRIGGER trg_payments_frozen BEFORE UPDATE ON payments FOR EACH ROW IF NOT (OLD.payment_ref <=> NEW.payment_ref) OR NOT (OLD.customer_id <=> NEW.customer_id) OR NOT (OLD.payment_method <=> NEW.payment_method) OR NOT (OLD.amount <=> NEW.amount) OR NOT (OLD.currency_code <=> NEW.currency_code) OR NOT (OLD.idempotency_key <=> NEW.idempotency_key) OR NOT (OLD.created_at <=> NEW.created_at) OR (OLD.payment_status = 'CONFIRMED' AND (NOT (OLD.payment_status <=> NEW.payment_status) OR NOT (OLD.provider_reference <=> NEW.provider_reference) OR NOT (OLD.received_at <=> NEW.received_at))) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'payment financial fields are immutable'; END IF"
    ),
    'trg_refunds_frozen': (
        "CREATE TRIGGER trg_refunds_frozen BEFORE UPDATE ON refunds FOR EACH ROW IF NOT (OLD.refund_ref <=> NEW.refund_ref) OR NOT (OLD.payment_id <=> NEW.payment_id) OR NOT (OLD.refund_type <=> NEW.refund_type) OR NOT (OLD.amount <=> NEW.amount) OR NOT (OLD.idempotency_key <=> NEW.idempotency_key) OR NOT (OLD.requested_by <=> NEW.requested_by) OR NOT (OLD.created_at <=> NEW.created_at) OR (OLD.status IN ('COMPLETED','REJECTED','FAILED') AND (NOT (OLD.status <=> NEW.status) OR NOT (OLD.provider_reference <=> NEW.provider_reference) OR NOT (OLD.processed_at <=> NEW.processed_at) OR NOT (OLD.approved_by <=> NEW.approved_by))) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'refund is immutable'; END IF"
    ),
    'trg_payments_no_delete': (
        "CREATE TRIGGER trg_payments_no_delete BEFORE DELETE ON payments FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'payments cannot be deleted'"
    ),
    'trg_refunds_no_delete': (
        "CREATE TRIGGER trg_refunds_no_delete BEFORE DELETE ON refunds FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'refunds cannot be deleted'"
    ),
    'trg_mpesa_transactions_no_delete': (
        "CREATE TRIGGER trg_mpesa_transactions_no_delete BEFORE DELETE ON mpesa_transactions FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'mpesa_transactions cannot be deleted'"
    ),
    'trg_carpet_releases_no_delete': (
        "CREATE TRIGGER trg_carpet_releases_no_delete BEFORE DELETE ON carpet_releases FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'carpet_releases cannot be deleted'"
    ),
    'trg_carpet_releases_void_only': (
        "CREATE TRIGGER trg_carpet_releases_void_only BEFORE UPDATE ON carpet_releases FOR EACH ROW IF OLD.voided_at IS NOT NULL OR NEW.voided_at IS NULL OR NEW.voided_by IS NULL OR NOT (OLD.delivery_id <=> NEW.delivery_id) OR NOT (OLD.carpet_item_id <=> NEW.carpet_item_id) OR NOT (OLD.released_by <=> NEW.released_by) OR NOT (OLD.released_at <=> NEW.released_at) OR NOT (OLD.override_reason <=> NEW.override_reason) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'release may only be voided once'; END IF"
    ),
    'trg_storage_snapshot_one_scope': (
        "CREATE TRIGGER trg_storage_snapshot_one_scope BEFORE INSERT ON storage_policy_snapshots FOR EACH ROW IF EXISTS (SELECT 1 FROM storage_policy_snapshots s WHERE s.carpet_order_id = NEW.carpet_order_id AND s.charge_scope_snapshot <> NEW.charge_scope_snapshot) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'order already uses another storage scope'; END IF"
    ),
}


def upgrade() -> None:
    for statement in TRIGGERS.values():
        op.execute(statement)


def downgrade() -> None:
    for name in TRIGGERS:
        op.execute(f"DROP TRIGGER IF EXISTS {name}")
