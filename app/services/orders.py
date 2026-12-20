"""Service order creation and lookup."""

from collections.abc import Sequence
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models import ServiceOrder
from app.repositories import customers, orders
from app.schemas.order import OrderCreate
from app.services.addresses import normalize_address

PENDING = "pending"


class CustomerNotFoundError(Exception):
    """The order refers to a customer that does not exist."""


def create_order(session: Session, data: OrderCreate) -> ServiceOrder:
    """Save a new pending order with a copy of the customer's contact information."""
    # Commits at the end of the block, or undoes everything if it fails.
    with session.begin():
        customer = customers.get(session, data.customer_id)
        if customer is None:
            raise CustomerNotFoundError

        order = ServiceOrder(
            **data.model_dump(),
            # Replaced below, in the same transaction, so it is never visible to others.
            order_number=f"unassigned-{uuid4()}",
            customer_name=customer.name,
            contact_phone=customer.phone,
            contact_email=customer.email,
            normalized_address=normalize_address(data.original_address),
            status=PENDING,
        )
        orders.add(session, order)
        # The database never assigns the same ID to two orders, even at the same time.
        order.order_number = f"SRV-{order.id:05d}"
    return order


def list_orders(session: Session) -> Sequence[ServiceOrder]:
    return orders.list_all(session)


def get_order(session: Session, order_id: int) -> ServiceOrder | None:
    return orders.get(session, order_id)
