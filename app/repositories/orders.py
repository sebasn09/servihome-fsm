"""Service order database operations. The caller manages the transaction."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ServiceOrder


def add(session: Session, order: ServiceOrder) -> None:
    """Write the order without committing it, so that the database assigns its ID."""
    session.add(order)
    session.flush()


def get(session: Session, order_id: int) -> ServiceOrder | None:
    return session.get(ServiceOrder, order_id)


def list_all(session: Session) -> Sequence[ServiceOrder]:
    return session.scalars(select(ServiceOrder).order_by(ServiceOrder.id)).all()
