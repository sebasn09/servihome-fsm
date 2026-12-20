"""Customer endpoints."""

from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.models import Customer
from app.schemas.customer import CustomerCreate, CustomerRead
from app.services import customers

# SQLite integers have 64 bits. A value outside this range causes an internal error.
MIN_ID = -(2**63)
MAX_ID = 2**63 - 1

router = APIRouter(prefix="/customers", tags=["customers"])
SessionDependency = Annotated[Session, Depends(get_session)]


@router.post("", response_model=CustomerRead, status_code=status.HTTP_201_CREATED)
def create_customer(data: CustomerCreate, session: SessionDependency) -> Customer:
    """Register a customer."""
    return customers.register_customer(session, data)


@router.get("", response_model=list[CustomerRead])
def list_customers(
    session: SessionDependency,
    search: Annotated[str | None, Query(description="Part of a name or phone number")] = None,
) -> Sequence[Customer]:
    """List the customers, optionally filtered by part of their name or phone number."""
    return customers.find_customers(session, search)


@router.get(
    "/{customer_id}",
    response_model=CustomerRead,
    responses={status.HTTP_404_NOT_FOUND: {"description": "Customer not found"}},
)
def get_customer(
    customer_id: Annotated[int, Path(ge=MIN_ID, le=MAX_ID)], session: SessionDependency
) -> Customer:
    """Return one customer."""
    customer = customers.get_customer(session, customer_id)
    if customer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")
    return customer
