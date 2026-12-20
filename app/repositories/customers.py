"""Customer database operations. The caller manages the transaction."""

from collections.abc import Sequence

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Customer


def add(session: Session, customer: Customer) -> None:
    session.add(customer)


def get(session: Session, customer_id: int) -> Customer | None:
    return session.get(Customer, customer_id)


def find(session: Session, search: str | None = None) -> Sequence[Customer]:
    """Return the customers whose name or phone contains the text, or all of them without one."""
    query = select(Customer).order_by(Customer.id)
    if search:
        # autoescape treats % and _ as normal characters.
        query = query.where(
            or_(
                Customer.name.icontains(search, autoescape=True),
                Customer.phone.icontains(search, autoescape=True),
            )
        )
    return session.scalars(query).all()
