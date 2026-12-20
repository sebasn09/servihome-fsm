"""Customer registration and lookup."""

from collections.abc import Sequence

from sqlalchemy.orm import Session

from app.models import Customer
from app.repositories import customers
from app.schemas.customer import CustomerCreate


def register_customer(session: Session, data: CustomerCreate) -> Customer:
    """Save a new customer. Names and phone numbers can be repeated, and nothing is merged."""
    # Commits at the end of the block, or undoes everything if it fails.
    with session.begin():
        customer = Customer(name=data.name, phone=data.phone, email=data.email)
        customers.add(session, customer)
    return customer


def find_customers(session: Session, search: str | None = None) -> Sequence[Customer]:
    """List the customers. A search with only spaces is the same as no search."""
    return customers.find(session, search.strip() if search else None)


def get_customer(session: Session, customer_id: int) -> Customer | None:
    return customers.get(session, customer_id)
