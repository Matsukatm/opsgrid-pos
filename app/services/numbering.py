"""Document numbers. The counter row stays locked until the caller commits."""
from sqlalchemy import select
from sqlalchemy.dialects.mysql import insert
from sqlalchemy.orm import Session

from app.models import DocumentSequence
from app.services.common import ConfigurationError


def next_number(session: Session, document_type: str, period_key: str = "NEVER") -> str:
    template = session.scalar(select(DocumentSequence).where(
        DocumentSequence.document_type == document_type,
        DocumentSequence.period_key == "NEVER"))
    if template is None:
        raise ConfigurationError(f"No sequence seeded for {document_type}")
    statement = insert(DocumentSequence).values(
        document_type=document_type, period_key=period_key,
        prefix=template.prefix, current_value=0)
    session.execute(statement.on_duplicate_key_update(document_type=document_type))
    row = session.scalars(select(DocumentSequence).where(
        DocumentSequence.document_type == document_type,
        DocumentSequence.period_key == period_key
    ).with_for_update().execution_options(populate_existing=True)).one()
    row.current_value += 1
    session.flush()
    middle = "" if period_key == "NEVER" else f"-{period_key}"
    return f"{row.prefix}{middle}-{row.current_value:06d}"
