"""Price lookup, area rounding and line arithmetic. Results are snapshotted by callers."""
from datetime import datetime
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import utcnow
from app.models import Service, ServicePrice
from app.services import settings
from app.services.common import ZERO, DomainError, business_profile, money

_STEPS = {"UP_2DP": "0.01", "UP_0_1": "0.1", "UP_0_5": "0.5", "UP_1": "1"}


def billable_area(area: Decimal, rule: str) -> Decimal:
    if rule == "EXACT":
        return area
    if rule == "HALF_UP_2DP":
        return area.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    step = Decimal(_STEPS[rule])
    return (area / step).to_integral_value(rounding=ROUND_CEILING) * step


def price_for(session: Session, service_id: int, at: datetime | None = None) -> ServicePrice:
    moment = at or utcnow()
    price = session.scalar(
        select(ServicePrice).where(
            ServicePrice.service_id == service_id,
            ServicePrice.currency_code == business_profile(session).currency_code,
            ServicePrice.effective_from <= moment,
            (ServicePrice.effective_to.is_(None)) | (ServicePrice.effective_to > moment))
        .order_by(ServicePrice.effective_from.desc(), ServicePrice.id.desc()).limit(1))
    if price is None:
        name = session.scalar(select(Service.name).where(Service.id == service_id))
        raise DomainError(f"No current price for service {name or service_id}")
    return price


def tax_rate_for(session: Session, price: ServicePrice) -> Decimal:
    if price.tax_rate is not None:
        return price.tax_rate
    return Decimal(settings.get(session, "billing.default_tax_rate"))


def line_amounts(quantity: Decimal, unit_price: Decimal, tax_rate: Decimal,
                 tax_inclusive: bool, discount: Decimal = ZERO) -> dict:
    gross = money(quantity * unit_price)
    discount = money(discount)
    if not ZERO <= discount <= gross:
        raise DomainError("Discount must be between zero and the gross amount")
    net = gross - discount
    divisor = Decimal(1) + tax_rate if tax_inclusive else Decimal(1)
    tax = money(net * tax_rate / divisor)
    return {"quantity": quantity, "unit_price": unit_price, "tax_inclusive": tax_inclusive,
            "gross_amount": gross, "discount_amount": discount, "tax_rate": tax_rate,
            "tax_amount": tax, "line_total": net if tax_inclusive else net + tax}


def header_totals(lines: list) -> dict:
    return {"subtotal": sum((l.gross_amount for l in lines), ZERO),
            "discount_total": sum((l.discount_amount for l in lines), ZERO),
            "tax_total": sum((l.tax_amount for l in lines), ZERO),
            "total": sum((l.line_total for l in lines), ZERO)}
